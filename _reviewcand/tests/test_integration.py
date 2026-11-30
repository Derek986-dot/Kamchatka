"""Integration checks on the real Khabarovsk snapshot (no network access).

The map is loaded once per session. Counts are the ones published by the task
for this map version; when the snapshot is refreshed they must be re-reviewed
together with its hash.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from kamchatka.graph import RoadGraph, load_graph
from kamchatka.model import Direction, RestrictionKind
from kamchatka.turns import TurnState

MAP_PATH = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"


@pytest.fixture(scope="session")
def graph() -> Iterator[RoadGraph]:
    yield load_graph(MAP_PATH)


def test_snapshot_counts_and_restriction_balance(graph: RoadGraph) -> None:
    null_vertices = sum(
        1 for way in graph.ways.values() for node in way.osm_nodes if node is None
    )
    report = graph.restriction_report

    assert len(graph.ways) == 3764
    assert len(graph.signals) == 186
    assert null_vertices == 1
    assert len(graph.restrictions) == 837
    assert report.total == 837
    assert sum(report.counts().values()) == 837
    assert len(report.relation_ids) == 837
    assert len(report.via_way) == 1
    assert graph.diagnostics.errors == ()
    assert len(graph.nodes) > 0
    assert len(graph.edges) > 0

    print(f"parsed nodes={len(graph.nodes)} edges={len(graph.edges)}")


def test_a_real_forbidden_maneuver_is_blocked(graph: RoadGraph) -> None:
    checked = 0
    with_other_continuation = 0
    for restriction in graph.restrictions:
        if restriction.kind is not RestrictionKind.NO:
            continue
        if restriction.via_node_id is None:
            continue
        if restriction.from_way_id is None or restriction.to_way_id is None:
            continue
        if restriction.from_way_id == restriction.to_way_id:
            # Same-way restrictions only remove the exact reverse edge.
            continue
        node_id = restriction.via_node_id
        if node_id not in graph.nodes:
            continue
        incoming = [
            edge for edge in graph.incoming(node_id) if edge.way_id == restriction.from_way_id
        ]
        if not incoming:
            continue

        allowed = graph.allowed_next(node_id, TurnState(incoming=incoming[0].key))
        assert all(item.edge.way_id != restriction.to_way_id for item in allowed)
        checked += 1
        if allowed:
            with_other_continuation += 1

    assert checked >= 1
    assert with_other_continuation >= 1


def test_a_fresh_state_has_allowed_neighbours(graph: RoadGraph) -> None:
    for node_id in graph.nodes:
        if not graph.outgoing(node_id):
            continue
        allowed = graph.allowed_next(node_id, TurnState())
        if not allowed:
            continue
        assert all(item.edge.direction is not Direction.UNKNOWN for item in allowed)
        return
    pytest.fail("the real map has no traversable continuation at all")


def test_every_edge_endpoint_exists(graph: RoadGraph) -> None:
    for edge in graph.edges.values():
        assert edge.from_node in graph.nodes
        assert edge.to_node in graph.nodes


def test_unknown_direction_ways_are_viewable_but_not_drivable(graph: RoadGraph) -> None:
    unknown_ways = [
        way for way in graph.ways.values() if way.direction is Direction.UNKNOWN
    ]
    assert unknown_ways

    for way in unknown_ways:
        edges = [edge for edge in graph.edges.values() if edge.way_id == way.way_id]
        assert edges
        for edge in edges:
            allowed = graph.allowed_next(edge.from_node, TurnState())
            assert all(item.edge.key != edge.key for item in allowed)
            assert all(item.edge.way_id != way.way_id for item in allowed)


def test_validate_path_accepts_a_single_edge_both_way_span(graph: RoadGraph) -> None:
    way = next(
        way
        for way in graph.ways.values()
        if way.direction is Direction.BOTH and way.vertex_count >= 2
    )
    span = graph.resolve_span(way.way_id, 0, 1)

    edges = graph.validate_path([span])

    assert len(edges) == 1
    assert edges[0].key == span.keys()[0]
    assert edges[0].way_id == way.way_id
