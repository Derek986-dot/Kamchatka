"""Span resolution, neighbour indexes and path validation tests."""

from __future__ import annotations

import pytest
from routing_factories import MapBuilder, signal_link, timing

from kamchatka.errors import (
    InvalidSpanError,
    PathProblem,
    PathValidationError,
    SpanProblem,
    UnknownEdgeError,
    UnknownNodeError,
    UnknownSignalError,
    UnknownWayError,
)
from kamchatka.graph import RoadGraph
from kamchatka.model import Direction, EdgeKey, SpanRef, TravelMode
from kamchatka.scenario import EdgePatch

LINE = ((0.000, 0.000), (0.001, 0.000), (0.002, 0.000))


def cross_builder() -> MapBuilder:
    """Two ``both`` lines crossing at OSM node ``2`` (ways ``1`` and ``2``)."""
    return (
        MapBuilder()
        .way(1, LINE, osm_nodes=(1, 2, 3))
        .way(2, [(0.001, -0.001), (0.001, 0.000), (0.001, 0.001)], osm_nodes=(4, 2, 5))
    )


def line_graph(direction: Direction | str = Direction.BOTH) -> RoadGraph:
    return RoadGraph(
        MapBuilder()
        .way(1, LINE, direction=direction, osm_nodes=(1, 2, 3), slope_pct=4.0)
        .build()
    )


def test_typed_lookups_raise_unknown_errors() -> None:
    data = (
        MapBuilder()
        .way(1, [(0.000, 0.000), (0.001, 0.000)], osm_nodes=(1, 2))
        .signal(
            "signal-1",
            (0.000, 0.000),
            name="Main",
            links=(signal_link(1, (1,)),),
            timings=(timing(green_s=30.0),),
        )
        .build()
    )
    graph = RoadGraph(data)

    assert graph.get_node(2).node_id == 2
    assert graph.get_edge(EdgeKey(1, 0, 1)).way_id == 1
    assert graph.get_way(1).way_id == 1
    assert graph.get_signal("signal-1").name == "Main"
    assert graph.signals_for_way(1) == (graph.get_signal("signal-1"),)

    with pytest.raises(UnknownNodeError):
        graph.get_node(999)
    with pytest.raises(UnknownEdgeError):
        graph.get_edge(EdgeKey(99, 0, 1))
    with pytest.raises(UnknownWayError):
        graph.get_way(999)
    with pytest.raises(UnknownSignalError):
        graph.get_signal("missing")
    with pytest.raises(UnknownNodeError):
        graph.incoming(999)
    with pytest.raises(UnknownNodeError):
        graph.outgoing(999)
    with pytest.raises(UnknownWayError):
        graph.signals_for_way(999)


def test_incoming_and_outgoing_are_stable_and_correctly_sized() -> None:
    graph = RoadGraph(cross_builder().build())

    outgoing_centre = graph.outgoing(2)
    incoming_centre = graph.incoming(2)

    assert tuple(edge.key for edge in outgoing_centre) == (
        EdgeKey(1, 1, 0),
        EdgeKey(1, 1, 2),
        EdgeKey(2, 1, 0),
        EdgeKey(2, 1, 2),
    )
    assert tuple(edge.key for edge in incoming_centre) == (
        EdgeKey(1, 0, 1),
        EdgeKey(1, 2, 1),
        EdgeKey(2, 0, 1),
        EdgeKey(2, 2, 1),
    )
    assert len(outgoing_centre) == 4
    assert len(incoming_centre) == 4

    assert tuple(edge.key for edge in graph.outgoing(1)) == (EdgeKey(1, 0, 1),)
    assert tuple(edge.key for edge in graph.incoming(1)) == (EdgeKey(1, 1, 0),)


def test_resolve_span_forward_and_reverse_geometry() -> None:
    graph = line_graph()

    forward = graph.resolve_span(1, 0, 2)
    assert forward.ref == SpanRef(1, 0, 2)
    assert forward.keys() == (EdgeKey(1, 0, 1), EdgeKey(1, 1, 2))
    assert forward.geometry == LINE
    assert forward.from_node == 1
    assert forward.to_node == 3
    assert forward.edges[0].slope_pct == 4.0
    assert forward.edges[1].slope_pct == 4.0

    reverse = graph.resolve_span(1, 2, 0)
    assert reverse.ref == SpanRef(1, 2, 0)
    assert reverse.keys() == (EdgeKey(1, 2, 1), EdgeKey(1, 1, 0))
    assert reverse.geometry == tuple(reversed(LINE))
    assert reverse.from_node == 3
    assert reverse.to_node == 1
    assert reverse.edges[0].slope_pct == -4.0
    assert reverse.edges[1].slope_pct == -4.0


def test_multi_vertex_span_length_is_the_sum_of_atomic_lengths() -> None:
    graph = line_graph()

    span = graph.resolve_span(1, 0, 2)

    atomic = sum(edge.length_m for edge in span.edges)
    assert span.length_m == pytest.approx(atomic)
    assert span.length_m > 0.0


def test_resolve_span_rejects_bad_vertices_and_unknown_ways() -> None:
    graph = line_graph()

    with pytest.raises(InvalidSpanError) as same:
        graph.resolve_span(1, 1, 1)
    assert same.value.problem is SpanProblem.SAME_VERTEX

    with pytest.raises(InvalidSpanError) as out_of_range:
        graph.resolve_span(1, 0, 9)
    assert out_of_range.value.problem is SpanProblem.VERTEX_OUT_OF_RANGE

    with pytest.raises(InvalidSpanError) as unknown_way:
        graph.resolve_span(99, 0, 1)
    assert unknown_way.value.problem is SpanProblem.UNKNOWN_WAY


def test_resolve_span_rejects_forbidden_directions() -> None:
    forward = line_graph(Direction.FORWARD)
    forward.resolve_span(1, 0, 2)
    with pytest.raises(InvalidSpanError) as forbidden:
        forward.resolve_span(1, 2, 0)
    assert forbidden.value.problem is SpanProblem.FORBIDDEN_DIRECTION

    reverse = line_graph(Direction.REVERSE)
    reverse.resolve_span(1, 2, 0)
    with pytest.raises(InvalidSpanError) as forbidden:
        reverse.resolve_span(1, 0, 2)
    assert forbidden.value.problem is SpanProblem.FORBIDDEN_DIRECTION


def test_unknown_direction_is_viewable_but_not_traversable() -> None:
    graph = line_graph(Direction.UNKNOWN)

    forward = graph.resolve_span(1, 0, 2)
    reverse = graph.resolve_span(1, 2, 0)
    assert forward.keys() == (EdgeKey(1, 0, 1), EdgeKey(1, 1, 2))
    assert reverse.keys() == (EdgeKey(1, 2, 1), EdgeKey(1, 1, 0))
    assert not forward.edges[0].traversable

    with pytest.raises(PathValidationError) as captured:
        graph.validate_path([SpanRef(1, 0, 1)])
    assert captured.value.problem is PathProblem.UNKNOWN_DIRECTION
    assert captured.value.step_index == 0
    assert captured.value.edge_key == EdgeKey(1, 0, 1)


def test_validate_path_rejects_disconnected_chain() -> None:
    data = (
        MapBuilder()
        .way(1, [(0.000, 0.000), (0.001, 0.000)])
        .way(2, [(0.002, 0.000), (0.003, 0.000)])
        .build()
    )
    graph = RoadGraph(data)

    with pytest.raises(PathValidationError) as captured:
        graph.validate_path([SpanRef(1, 0, 1), SpanRef(2, 0, 1)])

    assert captured.value.problem is PathProblem.DISCONNECTED
    assert captured.value.step_index == 1
    assert captured.value.span == SpanRef(2, 0, 1)


def test_validate_path_rejects_closed_edges() -> None:
    graph = line_graph()
    scenario = graph.new_scenario(service_speed_kmh=20.0)
    closed = graph.with_override(
        scenario,
        EdgeKey(1, 0, 1),
        EdgePatch(closed=True),
    )

    with pytest.raises(PathValidationError) as captured:
        graph.validate_path([SpanRef(1, 0, 1)], closed)

    assert captured.value.problem is PathProblem.CLOSED
    assert captured.value.step_index == 0
    assert captured.value.edge_key == EdgeKey(1, 0, 1)


def test_validate_path_rejects_a_restricted_turn_with_relation_id() -> None:
    data = (
        cross_builder()
        .restriction(40, "no_right_turn", from_way=1, to_way=2, via_node=2)
        .build()
    )
    graph = RoadGraph(data)

    with pytest.raises(PathValidationError) as captured:
        graph.validate_path([SpanRef(1, 0, 1), SpanRef(2, 1, 2)])

    assert captured.value.problem is PathProblem.TURN_RESTRICTED
    assert captured.value.step_index == 1
    assert captured.value.edge_key == EdgeKey(2, 1, 2)
    assert captured.value.relation_id == 40


def test_validate_path_returns_flat_edges_and_preserves_repetitions() -> None:
    graph = line_graph()
    spans = [
        SpanRef(1, 0, 1),
        EdgeKey(1, 1, 2),
        graph.resolve_span(1, 2, 1),
        SpanRef(1, 1, 0),
        SpanRef(1, 0, 1),
    ]

    edges = graph.validate_path(spans)

    assert tuple(edge.key for edge in edges) == (
        EdgeKey(1, 0, 1),
        EdgeKey(1, 1, 2),
        EdgeKey(1, 2, 1),
        EdgeKey(1, 1, 0),
        EdgeKey(1, 0, 1),
    )


def test_validate_path_empty_input_returns_empty_tuple() -> None:
    assert line_graph().validate_path([]) == ()


def test_span_contract_matches_runs_readme() -> None:
    graph = line_graph()
    forward = graph.resolve_span(1, 0, 2)
    reverse = graph.resolve_span(1, 2, 0)

    for value in forward.ref:
        assert type(value) is int
    assert forward.ref != reverse.ref
    assert set(forward.keys()).isdisjoint(reverse.keys())

    scenario = graph.new_scenario(service_speed_kmh=18.0, transit_speed_kmh=36.0)
    keys = forward.keys()
    service = [graph.edge_cost(key, TravelMode.SERVICE, scenario) for key in keys]
    transit = [graph.edge_cost(key, TravelMode.TRANSIT, scenario) for key in keys]

    assert sum(cost.distance_m for cost in service) == pytest.approx(forward.length_m)
    assert sum(cost.duration_s for cost in service) == pytest.approx(
        forward.length_m / (18.0 / 3.6)
    )
    assert sum(cost.duration_s for cost in transit) == pytest.approx(
        forward.length_m / (36.0 / 3.6)
    )
    assert sum(cost.duration_s for cost in service) > sum(
        cost.duration_s for cost in transit
    )
