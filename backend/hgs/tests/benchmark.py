#!/usr/bin/env python3
"""Бенчмарк HGS против точного перебора и greedy на tiny-инстансах.

Запуск (из backend/hgs/tests или с указанием пути):
    python benchmark.py --instances 20 --time-limits 1,5,10 --seeds 1,7

Для каждого инстанса печатает objective (меньше — лучше) и зазор к оптимуму.
Точный перебор использует тот же objective (common.Prob), что и HGS.
"""
import argparse
import copy
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import baselines  # noqa: E402
import exact  # noqa: E402
import gen  # noqa: E402
from common import (Prob, default_solver_path, routes_from_output,  # noqa: E402
                    run_solver)


def _eval_routes(prob, out):
    routes = routes_from_output(out)
    return float(prob.evaluate(routes)["total"])


def _run_hgs(solver, inst, time_limit, seed_value=None):
    inst = copy.deepcopy(inst)
    params = dict(inst.get("params", {}))
    params["time_limit_s"] = time_limit
    if seed_value is not None:
        params["seed"] = seed_value
    inst["params"] = params
    out, wall, err = run_solver(solver, inst,
                                timeout=max(30.0, time_limit * 3 + 30))
    return out, wall, err


def _gap(value, optimum):
    return (value - optimum) / optimum * 100.0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--instances", type=int, default=12)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--time-limits", default="1,5,10")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--exact-time", type=float, default=60.0)
    ap.add_argument("--solver", default=default_solver_path())
    ap.add_argument("--json", default=None)
    ap.add_argument("--mode", default="mixed", choices=["plow", "mixed"])
    ap.add_argument("--graph", default="grid", choices=["grid", "rgg"])
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--deadlines", action="store_true")
    args = ap.parse_args(argv)

    limits = [float(x) for x in args.time_limits.split(",") if x.strip()]
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    rows = []
    for i in range(args.instances):
        inst = gen.make("tiny", seed=args.seed + i, mode=args.mode,
                        ready=args.ready, deadlines=args.deadlines,
                        graph=args.graph, time_limit=max(limits))
        prob = Prob(inst)
        opt, opt_routes = exact.solve_exact(prob, time_limit=args.exact_time)
        if opt is None:
            print(f"instance {i}: exact timeout, skip")
            continue
        greedy_routes, _g_un = baselines.greedy(prob)
        greedy = prob.evaluate(greedy_routes)["total"]
        cell = {
            "instance": i,
            "genes": f"seed={args.seed + i}",
            "tasks": len(inst["tasks"]),
            "vehicles": len(inst["vehicles"]),
            "exact": round(opt, 6),
            "greedy": round(greedy, 6),
            "greedy_gap_pct": round(_gap(greedy, opt), 3),
            "hgs": {},
        }
        for limit in limits:
            for seed in seeds:
                out, wall, err = _run_hgs(args.solver, inst, limit, seed)
                key = f"t={limit:g},seed={seed}"
                if out is None:
                    cell["hgs"][key] = {"error": err, "wall_s": round(wall, 2)}
                    continue
                value = _eval_routes(prob, out)
                cell["hgs"][key] = {
                    "total": round(value, 6),
                    "gap_pct": round(_gap(value, opt), 3),
                    "wall_s": round(wall, 2),
                    "unassigned": len(out.get("unassigned", [])),
                }
        rows.append(cell)
        parts = [f"#{i} tasks={cell['tasks']} veh={cell['vehicles']} "
                 f"exact={opt:.1f} greedy={greedy:.1f} "
                 f"({cell['greedy_gap_pct']:+.1f}%)"]
        for key, value in cell["hgs"].items():
            if "total" in value:
                parts.append(f"{key}: {value['total']:.1f} "
                             f"({value['gap_pct']:+.1f}%)")
            else:
                parts.append(f"{key}: ERR")
        print(" | ".join(parts))

    summary = {}
    if rows:
        for key in rows[0]["hgs"]:
            vals = [r["hgs"][key]["gap_pct"] for r in rows
                    if "gap_pct" in r["hgs"][key]]
            if vals:
                summary[key] = {
                    "n": len(vals),
                    "optimal": sum(1 for v in vals if abs(v) < 1e-9),
                    "mean_gap_pct": round(statistics.mean(vals), 3),
                    "median_gap_pct": round(statistics.median(vals), 3),
                    "max_gap_pct": round(max(vals), 3),
                }
        greedy_gaps = [r["greedy_gap_pct"] for r in rows]
        summary["greedy"] = {
            "n": len(greedy_gaps),
            "optimal": sum(1 for v in greedy_gaps if abs(v) < 1e-9),
            "mean_gap_pct": round(statistics.mean(greedy_gaps), 3),
            "median_gap_pct": round(statistics.median(greedy_gaps), 3),
            "max_gap_pct": round(max(greedy_gaps), 3),
        }
    report = {"config": vars(args), "rows": rows, "summary": summary}
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    print("\nSUMMARY")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
