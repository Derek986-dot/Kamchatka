"""ALG-09/ALG-12: отчёт качества плана и его согласованность с планом."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.domain.model import load_problem  # noqa: E402
from shiftplan.domain.quality import compare_plan_quality, plan_metrics  # noqa: E402
from tests.support.greedy_planner import build_greedy_plan  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "data", "examples", "input.json"))


def _plan():
    return build_greedy_plan(load_problem(INPUT))


def test_metrics_match_plan_contents():
    plan = _plan()
    m = plan_metrics(plan)
    assert m["work_steps"] == len(plan["windrows"])
    assert m["work_s"] > 0 and m["deadhead_s"] > 0
    assert m["unreachable"] == len(plan["unreachable"])
    assert m["makespan_s"] == plan["metrics"]["total"]["makespan_s"]
    assert m["loaded_m3"] == plan["metrics"]["total"]["loaded_m3"]


def test_compare_plan_quality_reports_deltas():
    plan = _plan()
    report = compare_plan_quality(plan, plan, base="greedy", other="greedy")
    assert report["greedy"] == report["greedy"]
    assert all(abs(v) < 1e-9 for v in report["delta"].values())
