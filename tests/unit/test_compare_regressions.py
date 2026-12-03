"""Regression scenarios for the plan/fact comparison contract."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.analytics.calibration import approve_profile, rollback_profile
from shiftplan.analytics.compare import compare_plan


def step(step_id, vehicle, edge, start="2026-11-23T01:00:00Z", typ="work"):
    return {
        "step_id": step_id,
        "vehicle_id": vehicle,
        "edge_ids": [edge],
        "type": typ,
        "start_utc": start,
        "end_utc": "2026-11-23T01:10:00Z",
    }


def store(steps, **extra):
    version = {
        "plan_version_id": "pv-1",
        "effective_from_utc": "2026-11-23T00:00:00Z",
        "steps": steps,
    }
    version.update(extra)
    return {"versions": [version]}


def passage(vehicle, edge, when="2026-11-23T01:00:30Z", confidence=0.95):
    return {
        "vehicle_id": vehicle,
        "edge_id": edge,
        "entry_utc": when,
        "exit_utc": when,
        "confidence": confidence,
        "fragment_id": "f",
    }


def test_vehicle_never_cross_matches_assignment():
    result = compare_plan(
        {"observed_passages": [passage("car-b", "e1")], "fragments": [], "gaps": []},
        store([step("s1", "car-a", "e1")]),
    )
    assert result["metrics"]["assigned_passes"] == 0
    assert all("s1" not in e.get("plan_step_ids", []) for e in result["events"])


def test_planned_transit_is_not_deviation():
    result = compare_plan(
        {
            "observed_passages": [passage("car-a", "road")],
            "fragments": [{"point_count": 2}],
            "gaps": [],
        },
        store([step("travel-1", "car-a", "road", typ="travel")]),
    )
    assert not any(e["type"] == "deviation" for e in result["events"])


def test_repeated_pass_consumes_one_assignment():
    passages = [passage("car-a", "e1"), passage("car-a", "e1", "2026-11-23T01:02:00Z")]
    result = compare_plan(
        {"observed_passages": passages, "fragments": [{"point_count": 4}], "gaps": []},
        store([step("s1", "car-a", "e1")]),
    )
    assert result["metrics"]["assigned_passes"] == 1
    assert sum("s1" in e.get("plan_step_ids", []) for e in result["events"]) <= 1


def test_authorized_reissue_uses_effective_version():
    old = {
        "plan_version_id": "pv-1",
        "effective_from_utc": "2026-11-23T00:00:00Z",
        "steps": [step("s1", "car-a", "e1", "2026-11-23T00:30:00Z")],
    }
    new = {
        "plan_version_id": "pv-2",
        "effective_from_utc": "2026-11-23T01:00:00Z",
        "steps": [step("s1", "car-b", "e1", "2026-11-23T01:30:00Z")],
    }
    result = compare_plan(
        {
            "observed_passages": [passage("car-b", "e1", "2026-11-23T01:30:10Z")],
            "fragments": [{"point_count": 2}],
            "gaps": [],
        },
        {"versions": [old, new]},
    )
    assert result["metrics"]["assigned_passes"] == 1
    assert all(e.get("vehicle_id") != "car-a" for e in result["events"])


def test_reissue_reused_ordinal_does_not_hide_new_assignment():
    """Одинаковый ordinal step_id в разных версиях не «закрывает» новую
    задачу: ключ использования — (plan_version_id, step_id)."""
    v1 = {
        "plan_version_id": "pv-1",
        "effective_from_utc": "2026-11-23T00:00:00Z",
        "steps": [step("П-01/S003", "П-01", "e1", "2026-11-23T00:30:00Z")],
    }
    v2 = {
        "plan_version_id": "pv-2",
        "effective_from_utc": "2026-11-23T01:00:00Z",
        "steps": [step("П-01/S003", "П-01", "e2", "2026-11-23T01:30:00Z")],
    }
    passages = [
        passage("П-01", "e1", "2026-11-23T00:30:10Z"),
        passage("П-01", "e2", "2026-11-23T01:30:10Z"),
    ]
    result = compare_plan(
        {"observed_passages": passages, "fragments": [{"point_count": 4}], "gaps": []},
        {"versions": [v1, v2]},
    )
    assert result["metrics"]["assigned_passes"] == 2
    assert not any(e["type"] == "missing_pass" for e in result["events"])
    # оба прохода сопоставлены своим версиям, ни один не стал deviation
    assert not any(e["type"] == "deviation" for e in result["events"])


def test_gap_keeps_missing_pass_unknown():
    result = compare_plan(
        {"observed_passages": [], "fragments": [{"point_count": 2}], "gaps": [{"duration_s": 90}]},
        store([step("s1", "car-a", "e1")]),
    )
    assert any(e["type"] == "insufficient_data" for e in result["events"])
    assert not any(e["type"] == "missing_pass" for e in result["events"])


def test_deviation_carries_planned_edge_and_step():
    """Объезд несёт плановое и фактическое ребро для расчёта весов (§2.6)."""
    result = compare_plan(
        {
            "observed_passages": [passage("car-a", "detour", "2026-11-23T01:00:20Z")],
            "fragments": [{"point_count": 2}],
            "gaps": [],
        },
        store([step("s1", "car-a", "planned-road", "2026-11-23T01:00:00Z")]),
    )
    deviations = [e for e in result["events"] if e["type"] == "deviation"]
    assert len(deviations) == 1
    consequence = deviations[0]["consequence"]
    assert consequence["edge_id"] == "detour"
    assert consequence["planned_edge_id"] == "planned-road"
    assert consequence["planned_step_id"] == "s1"
    assert consequence["reason"] == "route_deviation"


def test_deviation_without_nearby_step_has_null_planned_edge():
    result = compare_plan(
        {
            "observed_passages": [passage("car-a", "detour", "2026-11-23T03:00:00Z")],
            "fragments": [{"point_count": 2}],
            "gaps": [],
        },
        store([step("s1", "car-a", "planned-road", "2026-11-23T01:00:00Z")]),
    )
    deviations = [e for e in result["events"] if e["type"] == "deviation"]
    assert len(deviations) == 1
    consequence = deviations[0]["consequence"]
    assert consequence["edge_id"] == "detour"
    assert consequence["planned_edge_id"] is None
    assert consequence["planned_step_id"] is None


def test_calibration_approve_and_rollback_are_immutable():
    first = approve_profile(
        {"version": "p1", "status": "candidate", "groups": {}},
        approved_by="op",
        approved_at_utc="2026-11-23T00:00:00Z",
    )
    second = approve_profile(
        {"version": "p2", "status": "candidate", "groups": {}},
        approved_by="op",
        approved_at_utc="2026-11-24T00:00:00Z",
    )
    restored = rollback_profile([first, second], version="p2")
    assert restored["version"] == "p1" and restored["status"] == "approved"
    assert second["status"] == "approved"
