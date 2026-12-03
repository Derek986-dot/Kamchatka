"""ALG-18/19/20: edge policy меняет маршрут, вес задачи и скип уборки."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.domain.model import Problem  # noqa: E402
from shiftplan.domain.plows import build_tasks  # noqa: E402
from shiftplan.domain.policy import PolicyError, build_edge_policy, validate_policy  # noqa: E402
from shiftplan.domain.router import Router  # noqa: E402
from tests.support.greedy_planner import build_greedy_plan  # noqa: E402


def _data(policy=None):
    nodes = [{"id": i, "lon": 158.6 + 0.001 * i, "lat": 53.0} for i in range(4)]
    edges = [
        # короткий путь 0-1-2
        {
            "id": "S1",
            "from_node": 0,
            "to_node": 1,
            "length_m": 100.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 1,
        },
        {
            "id": "S2",
            "from_node": 1,
            "to_node": 2,
            "length_m": 100.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 1,
        },
        # длинный объезд 0-3-2
        {
            "id": "L1",
            "from_node": 0,
            "to_node": 3,
            "length_m": 300.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 3,
        },
        {
            "id": "L2",
            "from_node": 3,
            "to_node": 2,
            "length_m": 300.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 3,
        },
        # обратные дуги для возврата
        {
            "id": "S1r",
            "from_node": 1,
            "to_node": 0,
            "length_m": 100.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 1,
        },
        {
            "id": "S2r",
            "from_node": 2,
            "to_node": 1,
            "length_m": 100.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 1,
        },
    ]
    data = {
        "meta": {"name": "policy", "priority_weights": {"1": 10.0, "3": 1.0}, "clearance_m": 0.5},
        "nodes": nodes,
        "edges": edges,
        "dump": {"node": 0, "name": "dump", "unload_s": 60.0, "polygon": []},
        "vehicles": {
            "plows": [
                {
                    "id": "П-01",
                    "blade_width_m": 3.0,
                    "width_m": 2.5,
                    "v_work_kmh": 15.0,
                    "v_empty_kmh": 60.0,
                    "snow_ref_cm": 4.0,
                    "start_node": 0,
                    "end_node": 0,
                    "shift_start_s": 0.0,
                    "shift_end_s": 28800.0,
                }
            ],
            "loaders": [
                {
                    "id": "Погр-1",
                    "bucket_m3": 2.0,
                    "cycle_s": 60.0,
                    "width_m": 2.0,
                    "v_empty_kmh": 40.0,
                    "base_node": 0,
                    "shift_start_s": 0.0,
                    "shift_end_s": 28800.0,
                }
            ],
            "trucks": [
                {
                    "id": "С-01",
                    "capacity_m3": 10.0,
                    "width_m": 2.5,
                    "v_empty_kmh": 40.0,
                    "start_node": 0,
                    "shift_start_s": 0.0,
                    "shift_end_s": 28800.0,
                }
            ],
        },
    }
    if policy is not None:
        data["meta"]["edge_policy"] = policy
    return data


def _policy(edges, *, status="approved", version="EP-test"):
    return {
        "schema_version": "shiftplan-edge-policy/1",
        "version": version,
        "status": status,
        "defaults": {},
        "edges": edges,
    }


def test_travel_multiplier_changes_path_but_not_duration():
    problem = Problem(_data())
    router = Router(problem, 2.0, 10.0)
    t, path, edges = router.travel_path(0, 2)
    assert edges == ["S1", "S2"] and t == pytest.approx(20.0)

    problem = Problem(
        _data(_policy({"S1": {"travel_multiplier": 4.0}, "S2": {"travel_multiplier": 4.0}}))
    )
    router = Router(problem, 2.0, 10.0)
    t, path, edges = router.travel_path(0, 2)
    assert edges == ["L1", "L2"]
    assert t == pytest.approx(60.0)  # фактическое время, не cost
    assert router.travel(0, 2)[0] == pytest.approx(60.0)
    assert router.legs(path) == [(3, 30.0, "L1"), (2, 30.0, "L2")]


def test_priority_multiplier_changes_task_weight():
    base = Problem(_data())
    boosted = Problem(_data(_policy({"S1": {"priority_multiplier": 2.0}})))
    edge = base.edge_by_id["S1"]
    assert boosted.edge_weight(boosted.edge_by_id["S1"]) == pytest.approx(
        2.0 * base.edge_weight(edge)
    )


def test_skip_service_excludes_edge_but_keeps_it_drivable():
    problem = Problem(_data(_policy({"S1": {"skip_service": True}})))
    tasks, unreachable = build_tasks(problem)
    planned = {edge["id"] for edge, _pass, _eff in tasks}
    assert "S1" not in planned
    assert problem.skipped_edges == ["S1"]
    assert "S1" not in {u["edge_id"] for u in unreachable}
    router = Router(problem, 2.0, 10.0)
    assert router.travel_path(0, 1)[0] is not None
    plan = build_greedy_plan(problem)
    assert "S1" in plan["meta"]["skipped_edges"]
    assert "S1" not in {e["edge_id"] for e in plan["road_events"]}


def test_candidate_policy_is_not_applied():
    problem = Problem(_data(_policy({"S1": {"travel_multiplier": 4.0}}, status="candidate")))
    assert problem.policy == {}
    assert Router(problem, 2.0, 10.0).travel_path(0, 2)[2] == ["S1", "S2"]


def test_policy_inside_approved_calibration_profile_is_active():
    profile = {
        "status": "approved",
        "version": "CP-x",
        "edge_policy": _policy(
            {"S1": {"travel_multiplier": 4.0}, "S2": {"travel_multiplier": 4.0}}
        ),
    }
    data = _data()
    data["meta"]["calibration_profile"] = profile
    problem = Problem(data)
    assert problem.travel_multiplier(problem.edge_by_id["S1"]) == 4.0
    assert Router(problem, 2.0, 10.0).travel_path(0, 2)[2] == ["L1", "L2"]


def test_build_edge_policy_from_confirmed_signals():
    signals = [
        {"shift_id": "z/1", "missing": {"A1": 2}},
        {"shift_id": "z/2", "missing": {"A1": 1}},
        {"shift_id": "z/3", "extra": {"B1": 1}, "deviation": {"B1": 1}},
        {"shift_id": "z/4", "extra": {"B1": 1}, "deviation": {"B1": 1}},
    ]
    policy = build_edge_policy(signals, min_support=2)
    validate_policy(policy)
    assert policy["edges"]["A1"]["priority_multiplier"] > 1.0
    assert policy["edges"]["B1"]["priority_multiplier"] < 1.0
    assert policy["edges"]["B1"]["travel_multiplier"] > 1.0
    assert policy["edges"]["A1"]["evidence"]["missing_shifts"] == 2
    # с одной сменой политика не меняется
    assert build_edge_policy(signals[:1], min_support=2)["edges"] == {}


def test_invalid_policy_multiplier_rejected():
    with pytest.raises(PolicyError):
        validate_policy(_policy({"A": {"travel_multiplier": 0.01}}))
    with pytest.raises(PolicyError):
        validate_policy(_policy({"A": {"unknown": 1}}))


def _detail(*, kind="deviation", role="planned", edge="E3", actual=None, reason="unknown"):
    return {
        "kind": kind,
        "role": role,
        "edge_id": edge,
        "actual_edge_id": actual,
        "reason": reason,
        "vehicle_id": "С-01",
    }


def test_deviation_reason_raises_travel_on_planned_edge():
    """Самосвал объехал перекрытие: вес растёт у планового ребра (§2.10)."""
    signals = [
        {
            "shift_id": "demo/2026-12-02",
            "details": [
                _detail(edge="101>102", actual="101>103", reason="wrong_street"),
            ],
        }
    ]
    policy = build_edge_policy(signals, min_support=1)
    validate_policy(policy)
    rule = policy["edges"]["101>102"]
    assert rule["travel_multiplier"] == pytest.approx(1.25)
    assert rule["priority_multiplier"] == pytest.approx(1.05)
    assert rule["skip_service"] is False
    evidence = rule["evidence"]
    assert evidence["reasons"] == {"wrong_street": 1}
    assert evidence["planned_edges"] == ["101>102"]
    assert evidence["actual_edges"] == ["101>103"]
    assert evidence["deviation_shifts"] == 1


def test_closed_street_reason_skips_service():
    signals = [{"shift_id": "z/1", "details": [_detail(reason="closure")]}]
    policy = build_edge_policy(signals, min_support=1)
    assert policy["edges"]["E3"]["skip_service"] is True


def test_actual_role_deviation_is_evidence_only():
    """Без планового ребра объезд не меняет вес (только evidence)."""
    signals = [
        {
            "shift_id": "z/1",
            "details": [_detail(role="actual", edge="E9", reason="traffic")],
        }
    ]
    policy = build_edge_policy(signals, min_support=1)
    assert policy["edges"] == {}


def test_non_weight_reason_does_not_produce_edge():
    signals = [{"shift_id": "z/1", "details": [_detail(reason="equipment_fault")]}]
    assert build_edge_policy(signals, min_support=1)["edges"] == {}


def test_details_match_legacy_aggregates_without_reasons():
    """details без весовой причины дают тот же результат, что старые агрегаты."""
    legacy = [
        {"shift_id": "z/1", "missing": {"A1": 1}},
        {"shift_id": "z/2", "missing": {"A1": 1}},
    ]
    detailed = [
        {"shift_id": "z/1", "details": [_detail(kind="missing", edge="A1")]},
        {"shift_id": "z/2", "details": [_detail(kind="missing", edge="A1")]},
    ]
    a = build_edge_policy(legacy, min_support=2)
    b = build_edge_policy(detailed, min_support=2)
    assert a["edges"].keys() == b["edges"].keys()
    assert a["edges"]["A1"]["travel_multiplier"] == b["edges"]["A1"]["travel_multiplier"]
    assert a["edges"]["A1"]["priority_multiplier"] == b["edges"]["A1"]["priority_multiplier"]
