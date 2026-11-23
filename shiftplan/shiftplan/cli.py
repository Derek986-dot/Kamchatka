# -*- coding: utf-8 -*-
"""CLI расчёта смены: входной JSON -> JSON плана для отображения.

Использование:
    python -m shiftplan.cli input.json out/plan.json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shiftplan.model import load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Расчёт смены снегоуборки")
    ap.add_argument("input", help="входной JSON (make_input.py)")
    ap.add_argument("output", help="куда записать план JSON")
    args = ap.parse_args(argv)

    problem = load_problem(args.input)
    plan = build_plan(problem)

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
        f.write("\n")

    m = plan["metrics"]["total"]
    print(f"plan written: {args.output}")
    print(f"windrows={m['windrows']} loads={m['loads']} "
          f"volume={m['windrow_volume_m3']} m3 "
          f"loaded={m['loaded_m3']} leftover={m['leftover_m3']} "
          f"unreachable={m['unreachable']} makespan={m['makespan_s']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
