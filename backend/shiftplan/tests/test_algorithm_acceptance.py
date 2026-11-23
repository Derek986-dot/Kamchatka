# -*- coding: utf-8 -*-
"""ALG-12: приёмочные инварианты и бюджет времени алгоритма (без HGS).

KPI и модель задачи зафиксированы в docs/legacy/ANALYTICS.md §1.1.
"""
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.model import Problem, load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.plows import build_tasks  # noqa: E402
from shiftplan.quality import plan_metrics  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "examples",
                                      "input.json"))
EPS = 1e-3


@pytest.fixture(scope="module")
def problem():
    return load_problem(INPUT)


@pytest.fixture(scope="module")
def plan(problem):
    return build_plan(problem, engine="swgi")


def test_every_required_pass_is_planned_once(problem, plan):
    tasks, unreachable = build_tasks(problem)
    expected = {(edge["id"], pass_idx) for edge, pass_idx, _eff in tasks}
    actual = {(e["edge_id"], e["pass"]) for e in plan["road_events"]}
    assert actual == expected
    assert len(actual) == len(plan["road_events"])
    # каждое обязательное ребро покрыто проходами или явно недостижимо
    unreachable_ids = {u["edge_id"] for u in unreachable}
    for edge in problem.edges:
        if edge.get("required", True):
            assert edge["id"] in {eid for eid, _ in expected} | unreachable_ids


def test_work_steps_respect_dimensions(problem, plan):
    plows = {p["id"]: p for p in problem.plows}
    for veh in plan["vehicles"]:
        if veh["class"] != "plow":
            continue
        for leg in veh["timeline"]:
            if leg["kind"] != "work":
                continue
            edge = problem.edge_by_id[leg["edge_id"]]
            assert problem.fits(plows[veh["id"]]["width_m"], edge)
            assert leg["end_s"] > leg["start_s"]

    for load in plan["loads"]:
        truck = next(t for t in problem.trucks if t["id"] == load["truck_id"])
        assert load["volume_m3"] <= truck["capacity_m3"] + EPS


def test_loading_follows_windrow_readiness(problem, plan):
    windrows = {w["id"]: w for w in plan["windrows"]}
    shift_end = float(problem.loaders[0]["shift_end_s"])
    for load in plan["loads"]:
        assert load["start_s"] >= windrows[load["windrow_id"]]["ready_s"] - EPS
        assert load["start_s"] < shift_end + EPS


def test_kpi_conservation_and_report(problem, plan):
    m = plan["metrics"]["total"]
    assert abs(m["windrow_volume_m3"] - m["loaded_m3"] - m["leftover_m3"]) < 0.01
    assert m["windrows"] == len(plan["windrows"])
    assert m["loads"] == len(plan["loads"])
    metrics = plan_metrics(plan)
    assert metrics["work_steps"] == len(plan["windrows"])
    assert metrics["work_s"] > 0
    assert metrics["unreachable"] == len(plan["unreachable"])


def test_plan_build_time_budget(problem):
    start = time.perf_counter()
    plan = build_plan(problem, engine="swgi")
    elapsed = time.perf_counter() - start
    assert plan["road_events"]
    assert elapsed < 30.0, f"SWGI на демо-входе занял {elapsed:.1f} с"


def test_truck_shift_end_is_respected(tmp_path):
    """ALG-02: самосвал с ранним shift_end_s не получает рейсы после смены."""
    import json

    with open(INPUT, encoding="utf-8") as f:
        data = json.load(f)
    truck = dict(data["vehicles"]["trucks"][0])
    truck["shift_end_s"] = 1200.0
    data["vehicles"]["trucks"] = [truck]
    problem = Problem(data)
    plan = build_plan(problem, engine="swgi")
    truck_steps = next(v["timeline"] for v in plan["vehicles"]
                       if v["class"] == "truck")
    assert all(seg["end_s"] <= 1200.0 + EPS for seg in truck_steps)
    assert plan["leftovers"]
