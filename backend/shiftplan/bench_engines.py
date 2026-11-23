# -*- coding: utf-8 -*-
"""Сравнение движков на одном входе: HGS (несколько seed/лимитов) vs SWGI.

Запуск из backend/shiftplan:
    python bench_engines.py ../../data/examples/input.json --hgs-seeds 1,2,3 \
        --hgs-time-limits 1,10 --json out/bench_engines.json
"""
import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shiftplan.model import load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.quality import plan_metrics  # noqa: E402


def _priority_stats(plan):
    rows = [e for e in plan["road_events"] if int(e.get("priority", 99)) == 1]
    if not rows:
        return {"n": 0, "mean_cleared_s": None, "last_cleared_s": None}
    times = [float(e["cleared_at_s"]) for e in rows]
    return {"n": len(times),
            "mean_cleared_s": round(statistics.mean(times), 3),
            "last_cleared_s": round(max(times), 3)}


def _snapshot(problem, label, **kwargs):
    start = time.perf_counter()
    plan = build_plan(problem, **kwargs)
    wall = time.perf_counter() - start
    metrics = plan_metrics(plan)
    metrics["priority_1"] = _priority_stats(plan)
    metrics["wall_s"] = round(wall, 3)
    return label, metrics, plan


def _delta(base, other):
    keys = ("makespan_s", "loaded_m3", "leftover_m3", "work_s", "deadhead_s",
            "wait_s", "overtime_s")
    out = {}
    for key in keys:
        a, b = base.get(key), other.get(key)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            out[key] = round(float(b) - float(a), 3)
    pa = base.get("priority_1", {}).get("mean_cleared_s")
    pb = other.get("priority_1", {}).get("mean_cleared_s")
    if pa is not None and pb is not None:
        out["priority_1_mean_cleared_s"] = round(pb - pa, 3)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input")
    ap.add_argument("--hgs-seeds", default="1,2,3")
    ap.add_argument("--hgs-time-limits", default="1,10")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    problem = load_problem(args.input)
    seeds = [int(x) for x in args.hgs_seeds.split(",") if x.strip()]
    limits = [float(x) for x in args.hgs_time_limits.split(",") if x.strip()]

    results = {}
    _label, swgi, _plan = _snapshot(problem, "swgi", engine="swgi")
    results["swgi"] = swgi
    for limit in limits:
        for seed in seeds:
            label = f"hgs:t={limit:g},seed={seed}"
            _l, metrics, _p = _snapshot(problem, label, engine="hgs",
                                        hgs_seed=seed,
                                        hgs_time_limit_s=limit)
            results[label] = metrics

    deltas = {label: _delta(swgi, m) for label, m in results.items()
              if label != "swgi"}
    report = {"input": os.path.abspath(args.input),
              "metrics": results, "delta_vs_swgi": deltas}

    print(f"input: {report['input']}")
    header = ["engine", "makespan", "loaded", "leftover", "work_s",
              "deadhead", "wait", "overtime", "prio1_mean"]
    print(" | ".join(header))
    for label, m in results.items():
        print(" | ".join([
            label,
            str(m["makespan_s"]), str(m["loaded_m3"]), str(m["leftover_m3"]),
            str(m["work_s"]), str(m["deadhead_s"]), str(m["wait_s"]),
            str(m["overtime_s"]),
            str(m.get("priority_1", {}).get("mean_cleared_s")),
        ]))
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
