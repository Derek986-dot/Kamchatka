"""Turn restriction tests on hand built ``MapData`` snapshots."""

from __future__ import annotations

import pytest
from routing_factories import MapBuilder

from kamchatka.errors import (
    PathProblem,
    PathValidationError,
    UnsupportedRestrictionError,
)
from kamchatka.graph import RoadGraph
from kamchatka.model import Direction, EdgeKey, RestrictionStatus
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


def via_builder(
    *, long: bool = False, via_direction: Direction = Direction.BOTH
) -> MapBuilder:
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
            direction=via_direction,
            osm_nodes=(2, 9, 3),
        )
        builder.way(6, [(0.0015, 0.000), (0.0015, 0.001)], osm_nodes=(9, 8))
    else:
        builder.way(
            2,
            [(0.001, 0.000), (0.002, 0.000)],
            direction=via_direction,
            osm_nodes=(2, 3),
        )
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
    assert keys(entry) == {EdgeKey(2, 0, 1)}

    state = choose(entry, EdgeKey(2, 0, 1))
    exit_allowed = graph.allowed_next(3, state)

    assert ways(exit_allowed) == {3}


def test_via_only_blocks_branch_and_reverse_midway() -> None:
    graph = RoadGraph(
        via_builder(long=True)
        .restriction(22, "only_straight_on", from_way=1, to_way=3, via_way=2)
        .build()
    )
    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    midway = choose(entry, EdgeKey(2, 0, 1))
    assert keys(graph.allowed_next(9, midway)) == {EdgeKey(2, 1, 2)}
    assert graph.validate_path([(1, 0, 1), (2, 0, 2), (3, 0, 1)])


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


@pytest.mark.parametrize("to_way", [999, 5])
def test_strict_mode_reports_uncompilable_via_way(to_way: int) -> None:
    """A via-way that compiles to no rule must not be silently skipped.

    ``to_way=999`` names no line at all, while ``to_way=5`` meets the via line
    only at its entry node, so both relations compile to an empty rule set. The
    from-way/via-way entry node is still known, and strict mode must report the
    relation instead of returning continuations.
    """
    relation_id = 900 + to_way
    data = (
        via_builder()
        .restriction(
            relation_id, "no_left_turn", from_way=1, to_way=to_way, via_way=2
        )
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == relation_id
    assert "cannot be compiled" in captured.value.reason
    assert captured.value.detail == "via way entry at node 2"

    lenient = RoadGraph(data)
    assert EdgeKey(2, 0, 1) in keys(
        lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    )


def test_strict_mode_reports_a_via_way_with_unknown_direction() -> None:
    """An ``unknown`` via line cannot compile and is anchored at its entry node."""
    data = (
        via_builder(via_direction=Direction.UNKNOWN)
        .restriction(40, "no_left_turn", from_way=1, to_way=3, via_way=2)
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == 40
    assert captured.value.detail == "via way entry at node 2"

    # Another approach at the same node is unrelated, and the start state is
    # still allowed to leave the node.
    strict.allowed_next(2, TurnState(incoming=EdgeKey(5, 0, 1)))
    strict.allowed_next(2, TurnState())

    lenient = RoadGraph(data)
    assert 2 not in ways(lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)))


def test_strict_mode_reports_a_via_way_without_a_directed_sequence() -> None:
    """A one-way via line pointing the wrong way cannot compile either."""
    data = (
        via_builder(via_direction=Direction.REVERSE)
        .restriction(41, "no_left_turn", from_way=1, to_way=3, via_way=2)
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == 41
    assert captured.value.detail == "via way entry at node 2"


def test_missing_via_line_still_scopes_the_error_to_its_from_way() -> None:
    """Without a via line the from-way scopes the failure to its own approaches."""
    data = (
        via_builder()
        .restriction(50, "no_left_turn", from_way=1, to_way=3, via_way=999)
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == 50
    assert captured.value.detail == "unlocalized approach at node 2"

    # A different approach to the entry node and an unrelated node keep working.
    strict.allowed_next(2, TurnState(incoming=EdgeKey(5, 0, 1)))
    strict.allowed_next(3, TurnState(incoming=EdgeKey(2, 0, 1)))
    strict.allowed_next(2, TurnState())

    lenient = RoadGraph(data)
    assert EdgeKey(2, 0, 1) in keys(
        lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    )


def test_unlocalizable_relation_fails_closed_for_every_approach() -> None:
    """With no from-way and no entry the strict failure widens to all approaches."""
    data = (
        via_builder()
        .restriction(51, "no_left_turn", from_way=None, to_way=3, via_way=999)
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=EdgeKey(5, 0, 1)))
    assert captured.value.relation_id == 51
    assert captured.value.detail == "unlocalized approach at node 2"

    # The start state without an incoming edge keeps the normal contract.
    strict.allowed_next(2, TurnState())

    lenient = RoadGraph(data)
    assert EdgeKey(5, 1, 0) in keys(
        lenient.allowed_next(2, TurnState(incoming=EdgeKey(5, 0, 1)))
    )


def test_strict_mode_keeps_a_compiled_no_via_rule() -> None:
    graph = RoadGraph(
        via_builder()
        .restriction(70, "no_left_turn", from_way=1, to_way=3, via_way=2)
        .build(),
        strict_restrictions=True,
    )

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert EdgeKey(2, 0, 1) in keys(entry)

    state = choose(entry, EdgeKey(2, 0, 1))
    exit_allowed = graph.allowed_next(3, state)
    assert 3 not in ways(exit_allowed)
    assert 4 in ways(exit_allowed)


def test_strict_mode_keeps_a_compiled_only_via_rule() -> None:
    graph = RoadGraph(
        via_builder()
        .restriction(71, "only_straight_on", from_way=1, to_way=3, via_way=2)
        .build(),
        strict_restrictions=True,
    )

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert keys(entry) == {EdgeKey(2, 0, 1)}

    state = choose(entry, EdgeKey(2, 0, 1))
    assert ways(graph.allowed_next(3, state)) == {3}


def test_strict_error_propagates_through_validate_path() -> None:
    graph = RoadGraph(
        via_builder()
        .restriction(80, "no_left_turn", from_way=1, to_way=999, via_way=2)
        .build(),
        strict_restrictions=True,
    )

    with pytest.raises(UnsupportedRestrictionError) as captured:
        graph.validate_path([(1, 0, 1), (2, 0, 1)])
    assert captured.value.relation_id == 80


def test_missing_to_way_keeps_a_known_via_node_local() -> None:
    """An existing via node anchors a missing-to-way relation to that node."""
    data = (
        cross_builder()
        .restriction(777, "no_left_turn", from_way=1, to_way=None, via_node=2)
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == 777
    assert captured.value.detail == "approach at node 2"

    # An unaffected node and the start state keep working.
    strict.allowed_next(3, TurnState(incoming=EdgeKey(1, 1, 2)))
    strict.allowed_next(2, TurnState())

    lenient = RoadGraph(data)
    assert 2 in ways(lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)))


def test_missing_from_way_keeps_the_error_at_the_via_node() -> None:
    """Without a from-way the failure still stays on the known via node."""
    data = (
        cross_builder()
        .restriction(778, "no_left_turn", from_way=None, to_way=2, via_node=2)
        .build()
    )

    strict = RoadGraph(data, strict_restrictions=True)
    with pytest.raises(UnsupportedRestrictionError) as captured:
        strict.allowed_next(2, TurnState(incoming=EdgeKey(2, 0, 1)))
    assert captured.value.relation_id == 778
    assert captured.value.detail == "approach at node 2"

    # Another node's approach and the start state stay unaffected.
    strict.allowed_next(3, TurnState(incoming=EdgeKey(1, 1, 2)))
    strict.allowed_next(2, TurnState())

    lenient = RoadGraph(data)
    assert 1 in ways(lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)))


def only_via_builder(
    *, to_direction: Direction = Direction.BOTH
) -> MapBuilder:
    """One ``only_*`` relation with two via alternatives for a single entry.

    ``way 1`` enters the via line ``way 2`` at node ``2``. The via line runs
    ``2 - 3 - 4`` and the to-way ``way 3`` touches it at *both* node ``3`` and
    node ``4``. So the directed entry ``(way 1, node 2)`` has two distinct via
    sequences: finish at node ``3`` or continue to node ``4``. ``way 4`` forks
    from node ``3`` as an unrelated exit that the relation must still forbid.

    ``to_direction`` narrows ``way 3``; with ``Direction.FORWARD`` (nodes
    ``3 -> 5 -> 4``) node ``4`` has no usable directed to-way exit, so only the
    sequence ending at node ``3`` remains.
    """
    return (
        MapBuilder()
        .way(1, [(0.000, 0.000), (0.001, 0.000)], osm_nodes=(1, 2))
        .way(
            2,
            [(0.001, 0.000), (0.002, 0.000), (0.003, 0.000)],
            osm_nodes=(2, 3, 4),
        )
        .way(
            3,
            [(0.002, 0.000), (0.002, 0.001), (0.003, 0.000)],
            direction=to_direction,
            osm_nodes=(3, 5, 4),
        )
        .way(4, [(0.002, 0.000), (0.002, -0.001)], osm_nodes=(3, 6))
        .restriction(200, "only_straight_on", from_way=1, to_way=3, via_way=2)
    )


def test_only_via_alternatives_union_in_lenient_mode() -> None:
    """One relation unions its completed exit and its still-open via path."""
    graph = RoadGraph(only_via_builder().build())

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert keys(entry) == {EdgeKey(2, 0, 1)}

    state = choose(entry, EdgeKey(2, 0, 1))
    allowed = graph.allowed_next(3, state)

    # Both alternatives stay legal: leaving on the to-way ``way 3`` and keeping
    # on the via line ``way 2``. The outsider ``way 4`` and the reverse via
    # edge (back to node 2) are still forbidden.
    assert keys(allowed) == {EdgeKey(3, 0, 1), EdgeKey(2, 1, 2)}


def test_blocking_relation_accepts_alternatives_and_flags_outsider() -> None:
    """``blocking_relation`` mirrors ``allowed_next`` for the same conditions."""
    graph = RoadGraph(only_via_builder().build())
    entry = choose(
        graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)),
        EdgeKey(2, 0, 1),
    )
    turns = graph._turns

    assert turns.blocking_relation(3, entry, EdgeKey(3, 0, 1)) is None
    assert turns.blocking_relation(3, entry, EdgeKey(2, 1, 2)) is None
    assert turns.blocking_relation(3, entry, EdgeKey(4, 0, 1)) == 200
    assert turns.blocking_relation(3, entry, EdgeKey(2, 1, 0)) == 200

    # ``validate_path`` uses the same condition and reports the relation id.
    graph.validate_path([(1, 0, 1), (2, 0, 1), (3, 0, 1)])
    graph.validate_path([(1, 0, 1), (2, 0, 1), (2, 1, 2)])
    with pytest.raises(PathValidationError) as captured:
        graph.validate_path([(1, 0, 1), (2, 0, 1), (4, 0, 1)])
    assert captured.value.problem is PathProblem.TURN_RESTRICTED
    assert captured.value.relation_id == 200


def test_strict_ambiguous_only_via_raises_at_entry() -> None:
    """An ambiguous entry is unproven, so strict mode refuses it at the entry."""
    graph = RoadGraph(only_via_builder().build(), strict_restrictions=True)

    with pytest.raises(UnsupportedRestrictionError) as captured:
        graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert captured.value.relation_id == 200
    assert captured.value.detail == "via way entry at node 2"

    # Another approach at the same node and the start state still work.
    graph.allowed_next(2, TurnState(incoming=EdgeKey(2, 1, 0)))
    graph.allowed_next(2, TurnState())

    # Lenient mode keeps both alternatives at node 3.
    lenient = RoadGraph(only_via_builder().build())
    state = choose(
        lenient.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)),
        EdgeKey(2, 0, 1),
    )
    assert keys(lenient.allowed_next(3, state)) == {
        EdgeKey(3, 0, 1),
        EdgeKey(2, 1, 2),
    }


def test_strict_ambiguous_only_via_propagates_through_validate_path() -> None:
    graph = RoadGraph(only_via_builder().build(), strict_restrictions=True)

    with pytest.raises(UnsupportedRestrictionError) as captured:
        graph.validate_path([(1, 0, 1), (2, 0, 1)])
    assert captured.value.relation_id == 200


def test_independent_only_relations_intersect_and_no_still_blocks() -> None:
    """Independent relations intersect; ``no_*`` still removes the exit."""
    builder = only_via_builder().restriction(
        201, "only_straight_on", from_way=2, to_way=3, via_node=3
    )
    graph = RoadGraph(builder.build())
    state = choose(
        graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)),
        EdgeKey(2, 0, 1),
    )
    # Relation 200 permits the to-way exit and the via continuation; relation
    # 201 permits only the to-way, so the intersection keeps just the to-way.
    assert keys(graph.allowed_next(3, state)) == {EdgeKey(3, 0, 1)}

    blocking = RoadGraph(
        builder.restriction(
            202, "no_right_turn", from_way=2, to_way=3, via_node=3
        ).build()
    )
    state = choose(
        blocking.allowed_next(2, TurnState(incoming=INCOMING_WAY_1)),
        EdgeKey(2, 0, 1),
    )
    assert keys(blocking.allowed_next(3, state)) == set()


def test_different_entries_with_single_sequence_are_not_ambiguous() -> None:
    """Two approaches, one via sequence each, are both provable."""
    data = (
        MapBuilder()
        .way(
            1,
            [(0.001, 0.000), (0.001, 0.001), (0.003, 0.000)],
            osm_nodes=(2, 5, 4),
        )
        .way(
            2,
            [(0.001, 0.000), (0.002, 0.000), (0.003, 0.000)],
            osm_nodes=(2, 3, 4),
        )
        .way(3, [(0.002, 0.000), (0.002, 0.001)], osm_nodes=(3, 6))
        .restriction(300, "only_straight_on", from_way=1, to_way=3, via_way=2)
        .build()
    )
    graph = RoadGraph(data, strict_restrictions=True)

    assert keys(graph.allowed_next(2, TurnState(incoming=EdgeKey(1, 1, 0)))) == {
        EdgeKey(2, 0, 1)
    }
    assert keys(graph.allowed_next(4, TurnState(incoming=EdgeKey(1, 1, 2)))) == {
        EdgeKey(2, 2, 1)
    }


def test_duplicate_relation_entries_do_not_create_ambiguity() -> None:
    """Repeated identical sequences deduplicate instead of looking ambiguous."""
    data = (
        MapBuilder()
        .way(
            1,
            [(0.001, 0.000), (0.001, 0.001), (0.003, 0.000)],
            osm_nodes=(2, 5, 4),
        )
        .way(
            2,
            [(0.001, 0.000), (0.002, 0.000), (0.003, 0.000)],
            osm_nodes=(2, 3, 4),
        )
        .way(3, [(0.002, 0.000), (0.002, 0.001)], osm_nodes=(3, 6))
        .restriction(400, "only_straight_on", from_way=1, to_way=3, via_way=2)
        .restriction(400, "only_straight_on", from_way=1, to_way=3, via_way=2)
        .build()
    )
    graph = RoadGraph(data, strict_restrictions=True)

    assert not [
        item
        for item in graph.diagnostics
        if item.relation_id == 400 and "ambiguous" in item.message
    ]
    assert keys(graph.allowed_next(2, TurnState(incoming=EdgeKey(1, 1, 0)))) == {
        EdgeKey(2, 0, 1)
    }


def test_ambiguous_via_diagnostic_has_relation_and_reason() -> None:
    graph = RoadGraph(only_via_builder().build())

    ambiguous = [
        item
        for item in graph.diagnostics
        if item.relation_id == 200 and "ambiguous" in item.message
    ]
    assert len(ambiguous) == 1


def test_one_way_to_way_exit_is_not_ambiguous() -> None:
    """A to-way that can only be entered at one node yields one alternative.

    ``way 3`` runs one-way ``3 -> 5 -> 4``, so leaving the via line at node ``4``
    cannot turn onto it. That shared node must not count as a via alternative:
    the entry stays unambiguous and the dead-end continuation is not allowed.
    """
    graph = RoadGraph(
        only_via_builder(to_direction=Direction.FORWARD).build(),
        strict_restrictions=True,
    )

    # The unusable exit is dropped, so no ambiguity is reported for relation 200.
    assert not [
        item
        for item in graph.diagnostics
        if item.relation_id == 200 and "ambiguous" in item.message
    ]

    entry = graph.allowed_next(2, TurnState(incoming=INCOMING_WAY_1))
    assert keys(entry) == {EdgeKey(2, 0, 1)}

    # Only the to-way exit leaving node 3 is usable; the via line must not be
    # followed to node 4, where the one-way to-way cannot be entered.
    state = choose(entry, EdgeKey(2, 0, 1))
    assert keys(graph.allowed_next(3, state)) == {EdgeKey(3, 0, 1)}


def partial_via_builder() -> MapBuilder:
    """One entry compiles, another has no directed via sequence to the to-way.

    ``way 2`` runs one-way ``2 -> 3 -> 4``. The from-way ``way 1`` touches it at
    node ``2`` and node ``4``, and the to-way ``way 3`` meets it at node ``3``.
    Entering at node ``2`` can drive forward onto the to-way, but entering at
    node ``4`` would need to drive the via line backwards, which the one-way
    forbids. Relation ``300`` therefore only half compiles.
    """
    return (
        MapBuilder()
        .way(
            1,
            [(0.001, 0.000), (0.001, 0.001), (0.003, 0.000)],
            osm_nodes=(2, 5, 4),
        )
        .way(
            2,
            [(0.001, 0.000), (0.002, 0.000), (0.003, 0.000)],
            osm_nodes=(2, 3, 4),
            direction=Direction.FORWARD,
        )
        .way(3, [(0.002, 0.000), (0.002, 0.001)], osm_nodes=(3, 6))
        .way(4, [(0.004, 0.000), (0.003, 0.000)], osm_nodes=(7, 4))
        .restriction(300, "only_straight_on", from_way=1, to_way=3, via_way=2)
    )


def test_partial_via_keeps_working_entry_in_both_modes() -> None:
    """A working entry keeps its ``only_*`` restriction in strict and lenient."""
    data = partial_via_builder().build()

    for strict in (False, True):
        graph = RoadGraph(data, strict_restrictions=strict)
        entry = graph.allowed_next(2, TurnState(incoming=EdgeKey(1, 1, 0)))
        assert keys(entry) == {EdgeKey(2, 0, 1)}


def test_strict_partial_via_reports_unresolved_entry() -> None:
    """Strict refuses the entry whose via line cannot be driven to the to-way."""
    graph = RoadGraph(partial_via_builder().build(), strict_restrictions=True)

    with pytest.raises(UnsupportedRestrictionError) as captured:
        graph.allowed_next(4, TurnState(incoming=EdgeKey(1, 1, 2)))
    assert captured.value.relation_id == 300
    assert captured.value.reason
    assert captured.value.detail == "via way entry at node 4"

    with pytest.raises(UnsupportedRestrictionError) as captured:
        graph.validate_path([(1, 1, 2), (1, 2, 1)])
    assert captured.value.relation_id == 300


def test_strict_partial_via_skips_unrelated_entry_and_start() -> None:
    """The unresolved entry stays local: another approach and the start work."""
    graph = RoadGraph(partial_via_builder().build(), strict_restrictions=True)

    # Entering node 4 along way 4 is unrelated to the relation's from-way.
    unrelated = graph.allowed_next(4, TurnState(incoming=EdgeKey(4, 0, 1)))
    assert keys(unrelated) == {EdgeKey(1, 2, 1), EdgeKey(4, 1, 0)}

    # The start state without an incoming edge keeps the normal contract.
    start = graph.allowed_next(4, TurnState())
    assert keys(start) == {EdgeKey(1, 2, 1), EdgeKey(4, 1, 0)}


def test_lenient_partial_via_diagnostic_names_entry() -> None:
    """Lenient keeps the working entry and reports the unresolved one."""
    graph = RoadGraph(partial_via_builder().build())

    assert keys(graph.allowed_next(2, TurnState(incoming=EdgeKey(1, 1, 0)))) == {
        EdgeKey(2, 0, 1)
    }

    unresolved = [
        item
        for item in graph.diagnostics
        if item.relation_id == 300 and "entry at 4" in item.message
    ]
    assert len(unresolved) == 1
    assert "directed sequence" in unresolved[0].message

    # Lenient keeps the unresolved entry traversable instead of raising.
    lenient_entry = graph.allowed_next(4, TurnState(incoming=EdgeKey(1, 1, 2)))
    assert keys(lenient_entry) == {EdgeKey(1, 2, 1), EdgeKey(4, 1, 0)}
