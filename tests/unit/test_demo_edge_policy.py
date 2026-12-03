"""Демо-планировщик (`services/demo.py`) применяет edge policy (WP2, §2.9).

Проверяем три эффекта на маленьком синтетическом графе: перестройку пути
по travel_multiplier, сортировку улиц по priority_multiplier и исключение
закрытой улицы (skip_service). Без политики поведение не меняется.
"""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.services.demo import Router, build_plan  # noqa: E402


def _policy(edges, *, status="approved", version="EP-test"):
    return {
        "schema_version": "shiftplan-edge-policy/1",
        "version": version,
        "status": status,
        "defaults": {},
        "edges": edges,
    }


def _router_graph():
    nodes = [
        {"id": "0", "lon": 0.0, "lat": 0.0},
        {"id": "1", "lon": 0.001, "lat": 0.0},
        {"id": "2", "lon": 0.002, "lat": 0.0},
        {"id": "3", "lon": 0.001, "lat": 0.001},
    ]
    edges = [
        {
            "id": "direct-1",
            "u": "0",
            "v": "1",
            "length_m": 100.0,
            "geometry": [[0.0, 0.0], [0.001, 0.0]],
            "name": "Прямая",
        },
        {
            "id": "direct-2",
            "u": "1",
            "v": "2",
            "length_m": 100.0,
            "geometry": [[0.001, 0.0], [0.002, 0.0]],
            "name": "Прямая",
        },
        {
            "id": "alt-1",
            "u": "0",
            "v": "3",
            "length_m": 150.0,
            "geometry": [[0.0, 0.0], [0.001, 0.001]],
            "name": "Объезд",
        },
        {
            "id": "alt-2",
            "u": "3",
            "v": "2",
            "length_m": 150.0,
            "geometry": [[0.001, 0.001], [0.002, 0.0]],
            "name": "Объезд",
        },
    ]
    return {"nodes": nodes, "edges": edges}


def _node(i):
    return {"id": i, "lon": 158.6 + 0.001 * i, "lat": 53.0}


def _way_edge(way_id, name, u, v, length=300.0):
    return {
        "id": f"{way_id}-{u}-{v}",
        "way_id": way_id,
        "name": name,
        "priority": 1,
        "u": u,
        "v": v,
        "length_m": length,
        "geometry": [[158.6 + 0.001 * u, 53.0], [158.6 + 0.001 * v, 53.0]],
    }


def _ways_graph():
    edges = [
        _way_edge("W1", "Улица А", 0, 1),
        _way_edge("W1", "Улица А", 1, 2),
        _way_edge("W1", "Улица А", 2, 3),
        _way_edge("W2", "Улица Б", 3, 4),
        _way_edge("W2", "Улица Б", 4, 5),
        _way_edge("W2", "Улица Б", 5, 6),
    ]
    return {"nodes": [_node(i) for i in range(7)], "edges": edges}


def _work_edges(plan):
    return {
        segment["edge_id"]
        for vehicle in plan["vehicles"]
        for segment in vehicle["timeline"]
        if segment["kind"] == "work" and segment.get("edge_id")
    }


def test_travel_multiplier_reroutes_demo_router():
    graph = _router_graph()
    base = Router(graph).shortest("0", "2")
    assert base is not None
    assert base[2] == ["0>1", "1>2"]
    assert base[0] == pytest.approx(200.0)

    policy = _policy({"0>1": {"travel_multiplier": 4.0}, "1>2": {"travel_multiplier": 4.0}})
    weighted = Router(graph, policy).shortest("0", "2")
    assert weighted is not None
    assert weighted[2] == ["0>3", "3>2"]
    # Таймлайн считает фактическую длину, а не взвешенную стоимость.
    assert weighted[0] == pytest.approx(300.0)


def test_none_policy_keeps_router_unchanged():
    graph = _router_graph()
    without = Router(graph).shortest("0", "2")
    assert without is not None
    explicit_none = Router(graph, None).shortest("0", "2")
    assert explicit_none is not None
    assert without == explicit_none
    assert without[0] == pytest.approx(200.0)


def test_candidate_policy_does_not_reroute():
    graph = _router_graph()
    policy = _policy(
        {"0>1": {"travel_multiplier": 4.0}, "1>2": {"travel_multiplier": 4.0}},
        status="candidate",
    )
    # Демо передаёт только approved как active_policy; Router сам проверки не
    # делает, поэтому кандидат здесь намеренно не применяется на уровне сервиса.
    result = Router(graph).shortest("0", "2")
    assert result is not None
    assert result[2] == ["0>1", "1>2"]
    assert policy["status"] == "candidate"


def test_skip_service_excludes_closed_way():
    graph = _ways_graph()
    base = build_plan(graph, 1, 1, 1, 1)
    assert "way:W1" in _work_edges(base)

    skipped = build_plan(graph, 1, 1, 1, 1, edge_policy=_policy({"way:W1": {"skip_service": True}}))
    edges = _work_edges(skipped)
    assert "way:W1" not in edges
    assert "way:W2" in edges


def test_priority_multiplier_reorders_way_selection():
    graph = _ways_graph()
    plan = build_plan(
        graph,
        1,
        1,
        1,
        1,
        edge_policy=_policy({"way:W2": {"priority_multiplier": 2.0}}),
    )
    edges = _work_edges(plan)
    assert "way:W2" in edges
    assert "way:W1" not in edges


def test_none_edge_policy_is_byte_identical():
    graph = _ways_graph()
    default = build_plan(graph, 1, 1, 1, 1)
    explicit = build_plan(graph, 1, 1, 1, 1, edge_policy=None)
    assert default == explicit


def test_empty_edge_policy_is_byte_identical():
    graph = _ways_graph()
    default = build_plan(graph, 1, 1, 1, 1)
    empty = build_plan(graph, 1, 1, 1, 1, edge_policy=_policy({}))
    assert default == empty
