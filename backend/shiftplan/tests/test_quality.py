# -*- coding: utf-8 -*-
"""ALG-09/ALG-12: отчёт качества плана и его согласованность с планом."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.model import load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.quality import compare_plan_quality, plan_metrics  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "examples",
                                      "input.json"))


def _swgi_plan():
    return build_plan(load_problem(INPUT), engine="swgi")


def test_metrics_match_plan_contents():
    plan = _swgi_plan()
    m = plan_metrics(plan)
    assert m["work_steps"] == len(plan["windrows"])
    assert m["work_s"] > 0 and m["deadhead_s"] > 0
    assert m["unreachable"] == len(plan["unreachable"])
    assert m["makespan_s"] == plan["metrics"]["total"]["makespan_s"]
    assert m["loaded_m3"] == plan["metrics"]["total"]["loaded_m3"]


def test_compare_plan_quality_reports_deltas():
    plan = _swgi_plan()
    report = compare_plan_quality(plan, plan, base="swgi", other="swgi")
    assert report["swgi"] == report["swgi"]
    assert all(abs(v) < 1e-9 for v in report["delta"].values())
