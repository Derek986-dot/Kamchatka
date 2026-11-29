"""Turn restriction tests on hand built ``MapData`` snapshots."""

from __future__ import annotations

import pytest
from routing_factories import MapBuilder

from kamchatka.errors import UnsupportedRestrictionError
from kamchatka.graph import RoadGraph
from kamchatka.model import EdgeKey, RestrictionStatus
from kamchatka.turns import AllowedNext, TurnState

INCOMING_WAY_1 = EdgeKey(1, 0, 1)
"""Way 1 entering the centre node 2 from the west."""


def cross_builder() -> MapBuilder:
    """Two ``both`` lines crossing at OSM node ``2``.

    Way 1 is ``1 - 2 - 3`` (west to east) and way 2 is ``4 - 2 - 5`` (south to
    north). Every segment is directional in both ways.
    """
    return (
        MapBuilder()
        .way(1, [(0.000, 0.000), (0.001, 0.000), (0.002, 0.000)], osm_nodes=(1, 2, 3))
        .way(2, [(0.001, -0.001), (0.001, 0.000), (0.001, 0.001)], osm_nodes=(4, 2, 5))
    )


def via_builder(*, long: bool = False) -> MapBuilder:
    """A from-line, a via-line and two candidates at the exit.

    ``way 1`` meets ``way 2`` at node ``2`` and ``way 2`` meets ``way 3`` and
    ``way 4`` at node ``3``. ``way 5`` also enters node ``2`` but from another
    approach. With ``long=True`` the via line has an intermediate node ``9`` and
    ``way 6`` branches from it.
    """
    builder = MapBuilder()
    builder.way(1, [(0.000, 0.000), (0.001, 0.000)], osm_nodes=(1, 2))
    if long:
        builder.way(
            2,
            [(0.001, 0.000), (0.0015, 0.000), (0.002, 0.000)],
            osm_nodes=(2, 9, 3),
        )
        builder.way(6, [(0.0015, 0.000), (0.0015, 0.001)], osm_nodes=(9, 8))
    else:
        builder.way(2, [(0.001, 0.000), (0.002, 0.000)], osm_nodes=(2, 3))
    builder.way(3, [(0.002, 0.000), (0.003, 0.000)], osm_nodes=(3, 4))
    builder.way(4, [(0.002, 0.000), (0.002, 0.001)], osm_nodes=(3, 7))
    builder.way(5, [(0.001, 0.001), (0.001, 0.000)], osm_nodes=(6, 2))
    return builder


def keys(items: tuple[AllowedNext, ...]) -> set[EdgeKey]:
    return {item.edge.key for item in items}


def ways(items: tuple[AllowedNext, ...]) -> set[int]:
    return {item.edge.way_id for item in items}


def choose(items: tuple[AllowedNext, ...], edge_key: EdgeKey) -> TurnState:
    return next(item.state for item in items if item.edge.key == edge_key)


def test_node_no_blocks_only_the_to_way_continuation() -> None:
    graph = RoadGraph(
        cross_builder()
        .restriction(10, "no_right_turn", from_way=1, to_way=2, via_node=2)
        .build()
    )

    allowed = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))

    assert ways(allowed) == {1}
    assert keys(allowed) == {EdgeKey(1, 1, 0), EdgeKey(1, 1, 2)}


def test_node_only_allows_only_the_to_way_continuation() -> None:
    graph = RoadGraph(
        cross_builder()
        .restriction(11, "only_right_turn", from_way=1, to_way=2, via_node=2)
        .build()
    )

    allowed = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))

    assert ways(allowed) == {2}
    assert keys(allowed) == {EdgeKey(2, 1, 0), EdgeKey(2, 1, 2)}


def test_node_restriction_applies_to_one_directed_entry() -> None:
    graph = RoadGraph(
        cross_builder()
        .restriction(12, "no_right_turn", from_way=1, to_way=2, via_node=2)
        .build()
    )
    other_entry = EdgeKey(2, 0, 1)  # way 2 entering node 2 from the south

    allowed = graph.allowed_next(2, TurnState(incoming=other_entry))

    assert 1 in ways(allowed)
    assert 2 in ways(allowed)


def test_no_u_turn_keeps_straight_transit_allowed() -> None:
    graph = RoadGraph(
        cross_builder()
        .restriction(13, "no_u_turn", from_way=1, to_way=1, via_node=2)
        .build()
    )

    allowed = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    allowed_keys = keys(allowed)

    assert EdgeKey(1, 1, 0) not in allowed_keys
    assert EdgeKey(1, 1, 2) in allowed_keys
    assert EdgeKey(2, 1, 0) in allowed_keys
    assert EdgeKey(2, 1, 2) in allowed_keys


def test_via_no_blocks_at_exit() -> None:
    builder = via_builder().restriction(
        20, "no_left_turn", from_way=1, to_way=3, via_way=2
    )
    graph = RoadGraph(builder.build())

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert EdgeKey(2, 0, 1) in keys(entry)

    exit_node = graph.get_edge(EdgeKey(2, 0, 1)).to_node
    state = choose(entry, EdgeKey(2, 0, 1))
    exit_allowed = graph.allowed_next(exit_node, state)

    assert 3 not in ways(exit_allowed)
    assert 4 in ways(exit_allowed)


def test_via_no_ignores_a_different_approach_to_the_via_line() -> None:
    builder = via_builder().restriction(
        21, "no_left_turn", from_way=1, to_way=3, via_way=2
    )
    graph = RoadGraph(builder.build())

    other_entry = EdgeKey(5, 0, 1)
    entry = graph.allowed_next(2, TurnState(incoming=other_entry))
    state = choose(entry, EdgeKey(2, 0, 1))

    exit_allowed = graph.allowed_next(3, state)

    assert 3 in ways(exit_allowed)


def test_via_only_forces_the_prescribed_continuation() -> None:
    builder = via_builder().restriction(
        22, "only_straight_on", from_way=1, to_way=3, via_way=2
    )
    graph = RoadGraph(builder.build())

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert EdgeKey(2, 0, 1) in keys(entry)

    state = choose(entry, EdgeKey(2, 0, 1))
    exit_allowed = graph.allowed_next(3, state)

    assert ways(exit_allowed) == {3}


def test_via_partial_match_is_carried_between_calls() -> None:
    builder = via_builder(long=True).restriction(
        23, "no_left_turn", from_way=1, to_way=3, via_way=2
    )
    graph = RoadGraph(builder.build())

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    first_state = choose(entry, EdgeKey(2, 0, 1))

    mid_allowed = graph.allowed_next(9, first_state)
    assert EdgeKey(2, 1, 2) in keys(mid_allowed)
    assert EdgeKey(6, 0, 1) in keys(mid_allowed)
    assert ways(mid_allowed) == {2, 6}

    second_state = choose(mid_allowed, EdgeKey(2, 1, 2))
    exit_allowed = graph.allowed_next(3, second_state)

    assert 3 not in ways(exit_allowed)


def test_overlapping_via_restrictions_accumulate() -> None:
    builder = (
        via_builder()
        .restriction(24, "no_left_turn", from_way=1, to_way=3, via_way=2)
        .restriction(25, "no_right_turn", from_way=1, to_way=4, via_way=2)
    )
    graph = RoadGraph(builder.build())

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    state = choose(entry, EdgeKey(2, 0, 1))
    exit_allowed = graph.allowed_next(3, state)

    assert ways(exit_allowed) == {2}
    assert list(item.edge.key for item in exit_allowed) == sorted(
        item.edge.key for item in exit_allowed
    )


def test_start_state_allows_all_outgoing_edges() -> None:
    graph = RoadGraph(
        cross_builder()
        .restriction(26, "no_right_turn", from_way=1, to_way=2, via_node=2)
        .build()
    )

    allowed = graph.allowed_next(2, TurnState())

    assert keys(allowed) == {edge.key for edge in graph.outgoing(2)}
    assert 2 in ways(allowed)


def test_strict_mode_raises_for_an_affected_unproven_relation() -> None:
    data = (
        cross_builder()
        .restriction(
            30,
            "no_left_turn",
            from_way=1,
            to_way=2,
            via_node=2,
            status=RestrictionStatus.UNSUPPORTED,
            reason="relation type is not supported",
        )
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == 30

    # A different approach at the same node is not affected.
    strict.allowed_next(2, TurnState(incoming=EdgeKey(2, 0, 1)))
    # The start state carries no approach at all.
    strict.allowed_next(2, TurnState())

    lenient = RoadGraph(data)
    assert 2 in ways(lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)))
