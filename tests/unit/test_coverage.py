"""ALG-15: покрытие смены и повторные/лишние проезды."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.analytics.compare import compare_plan  # noqa: E402

T0 = "2026-11-23T00:00:00Z"


def step(step_id, edge, start, *, pass_idx=0, vehicle="П-01", typ="work", length=100.0):
    return {
        "step_id": step_id,
        "vehicle_id": vehicle,
        "type": typ,
        "edge_ids": [edge],
        "pass": pass_idx,
        "task_id": f"Т-{edge}-{pass_idx}",
        "start_utc": start,
        "end_utc": start,
    }


def store(steps, edges):
    return {
        "graph": {"nodes": [], "edges": edges},
        "versions": [{"plan_version_id": "pv-1", "effective_from_utc": T0, "steps": steps}],
    }


def passage(edge, when, *, vehicle="П-01", confidence=0.9):
    return {
        "vehicle_id": vehicle,
        "edge_id": edge,
        "entry_utc": when,
        "exit_utc": when,
        "confidence": confidence,
        "fragment_id": "F0",
        "ambiguous": False,
    }


def graph_edges(**lengths):
    return [
        {"id": eid, "from_node": 0, "to_node": 1, "length_m": length}
        for eid, length in lengths.items()
    ]


def test_coverage_counts_covered_missing_and_km():
    data = store(
        [
            step("s1", "e1", "2026-11-23T01:00:00Z", length=100),
            step("s2", "e1", "2026-11-23T01:10:00Z", pass_idx=1, length=100),
        ],
        graph_edges(e1=100.0, e2=250.0),
    )
    result = compare_plan(
        {
            "observed_passages": [passage("e1", "2026-11-23T01:00:10Z")],
            "fragments": [{"point_count": 4}],
            "gaps": [],
        },
        data,
    )
    cov = result["coverage"]
    assert cov["planned_passes"] == 2
    assert cov["covered_passes"] == 1
    assert cov["missing_passes"] == 1
    assert cov["planned_km"] == 200.0
    assert cov["covered_km"] == 100.0
    assert cov["missing_km"] == 100.0
    assert cov["missing_task_ids"] == ["Т-e1-1"]
    assert [e["type"] for e in result["events"]].count("missing_pass") == 1


def test_repeat_pass_becomes_extra_pass_not_deviation():
    data = store([step("s1", "e1", "2026-11-23T01:00:00Z", length=100)], graph_edges(e1=100.0))
    result = compare_plan(
        {
            "observed_passages": [
                passage("e1", "2026-11-23T01:00:10Z"),
                passage("e1", "2026-11-23T01:02:10Z"),
            ],
            "fragments": [{"point_count": 4}],
            "gaps": [],
        },
        data,
    )
    types = [e["type"] for e in result["events"]]
    assert types.count("extra_pass") == 1
    assert "deviation" not in types
    assert result["coverage"]["extra_passages"] == 1
    assert result["coverage"]["extra_km"] == 100.0


def test_unplanned_edge_is_deviation():
    data = store(
        [step("s1", "e1", "2026-11-23T01:00:00Z", length=100)], graph_edges(e1=100.0, e9=50.0)
    )
    result = compare_plan(
        {
            "observed_passages": [passage("e9", "2026-11-23T01:00:10Z")],
            "fragments": [{"point_count": 4}],
            "gaps": [],
        },
        data,
    )
    assert [e["type"] for e in result["events"]].count("deviation") == 1
    assert result["coverage"]["extra_passages"] == 0


def test_gap_disables_missing_but_coverage_is_marked_unreliable():
    data = store([step("s1", "e1", "2026-11-23T01:00:00Z", length=100)], graph_edges(e1=100.0))
    result = compare_plan(
        {"observed_passages": [], "fragments": [{"point_count": 4}], "gaps": [{"duration_s": 90}]},
        data,
    )
    assert result["coverage"]["reliable"] is False
    assert result["coverage"]["missing_passes"] == 1
    assert not any(e["type"] == "missing_pass" for e in result["events"])
    assert any(e["type"] == "insufficient_data" for e in result["events"])
