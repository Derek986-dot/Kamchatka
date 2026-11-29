"""Exact benchmark solver tests on hand-built ``MapData`` snapshots."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import pytest
from routing_factories import MapBuilder
from solver_factories import (
    depot_of,
    qmm_edge,
    qus_edge,
    service_index,
    service_order,
    speeds,
    step_signature,
    task,
)

from kamchatka.errors import (
    DuplicateTaskError,
    InconclusiveSearchError,
    InvalidDepotError,
    InvalidSolverInputError,
    InvalidTaskError,
    SolutionVerificationError,
    StateLimitExceeded,
    TaskLimitExceeded,
)
from kamchatka.exact import (
    ExactResult,
    SolveLimits,
    SolveStatus,
    Task,
    Totals,
    TripCost,
    UnservedReason,
    quantize_mm,
    quantize_us,
    solve_exact,
    verify_solution,
)
from kamchatka.graph import RoadGraph
from kamchatka.model import (
    Direction,
    EdgeKey,
    NodeId,
    RestrictionStatus,
    SpanRef,
    TravelMode,
    VertexRef,
)
from kamchatka.scenario import EdgePatch, Scenario
from kamchatka.turns import TurnState


def greedy_graph() -> RoadGraph:
    """``D-J-E`` on way 10 plus ``J-X`` on way 20.

    ``D`` is vertex 0 of way 10, ``J`` vertex 1 (shared OSM node), ``E`` vertex
    2. ``X`` is vertex 1 of way 20. Both ways are ``both``.
    """
    builder = (
        MapBuilder()
        .way(10, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)], osm_nodes=(10, 11, 12))
        .way(20, [(0.001, 0.0), (0.001, 0.001)], osm_nodes=(11, 21))
    )
    return RoadGraph(builder.build())


def test_greedy_nearest_serves_the_wrong_task_first() -> None:
    graph = greedy_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("a", 10, 1, 0), task("b", 20, 1, 0)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    assert service_order(result) == ["b", "a"]
    verify_solution(graph, scenario, depot, tasks, result)

    l10 = qmm_edge(graph, scenario, EdgeKey(10, 0, 1))
    l20 = qmm_edge(graph, scenario, EdgeKey(20, 0, 1))
    assert result.cost == TripCost(l10 + l20, result.cost.duration_us)
    assert result.totals.transit_distance_mm == l10 + l20
    assert result.totals.service_distance_mm == l10 + l20
    # Serving the nearer task first costs three D-J transits plus one J-X.
    assert result.cost.transit_mm < 3 * l10 + l20


def approach_graph() -> RoadGraph:
    """Three lines meeting at node 51 with a ``no_left_turn`` from way 10."""
    c = (0.001, 0.001)
    n = (0.001, 0.002)
    e = (0.002, 0.001)
    w = (0.0, 0.001)
    return RoadGraph(
        MapBuilder()
        .way(10, [n, c], osm_nodes=(50, 51))
        .way(11, [e, c], osm_nodes=(52, 51))
        .way(12, [c, w], osm_nodes=(51, 53))
        .restriction(71, "no_left_turn", from_way=10, to_way=12, via_node=51)
        .build()
    )


def test_approach_dependent_restriction_changes_the_entry_way() -> None:
    graph = approach_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("t", 12, 0, 1)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    verify_solution(graph, scenario, depot, tasks, result)
    index = service_index(result)
    assert index >= 1
    # Approaching node C from way 10 forbids way 12; the detour must arrive
    # from the east (way 11) instead.
    assert result.steps[index - 1].mode is TravelMode.TRANSIT
    assert result.steps[index - 1].ref.way_id == 11


def lex_graph(*, identical: bool) -> RoadGraph:
    d = (0.0, 0.0)
    j = (0.001, 0.0)
    m = (0.0005, 0.001)
    builder = MapBuilder().way(10, [d, j], osm_nodes=(60, 61))
    if identical:
        builder.way(11, [d, j], osm_nodes=(60, 61))
    else:
        builder.way(11, [d, m, j], osm_nodes=(60, 62, 61))
    builder.way(12, [j, d], osm_nodes=(61, 60), direction="forward")
    return RoadGraph(builder.build())


def test_lexicographic_prefers_fewer_transit_metres_over_time() -> None:
    graph = lex_graph(identical=False)
    base = speeds(graph)
    scenario = graph.with_override(
        base, EdgeKey(10, 0, 1), EdgePatch(transit_speed_kmh=5.0)
    )
    scenario = graph.with_override(
        scenario, EdgeKey(11, 0, 1), EdgePatch(transit_speed_kmh=100.0)
    )
    scenario = graph.with_override(
        scenario, EdgeKey(11, 1, 2), EdgePatch(transit_speed_kmh=100.0)
    )
    depot = depot_of(graph, 10, 0)
    tasks = [task("t", 12, 0, 1)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    verify_solution(graph, scenario, depot, tasks, result)
    transit = [step for step in result.steps if step.mode is TravelMode.TRANSIT]
    assert len(transit) == 1 and transit[0].ref.way_id == 10

    short_mm = qmm_edge(graph, scenario, EdgeKey(10, 0, 1))
    long_mm = qmm_edge(graph, scenario, EdgeKey(11, 0, 1)) + qmm_edge(
        graph, scenario, EdgeKey(11, 1, 2)
    )
    assert result.cost.transit_mm == short_mm < long_mm
    # The chosen short route is slower than the long fast one.
    fast_transit_us = qus_edge(graph, scenario, EdgeKey(11, 0, 1)) + qus_edge(
        graph, scenario, EdgeKey(11, 1, 2)
    )
    assert transit[0].duration_us > fast_transit_us


def test_lexicographic_tie_breaks_on_duration() -> None:
    graph = lex_graph(identical=True)
    base = speeds(graph)
    scenario = graph.with_override(
        base, EdgeKey(11, 0, 1), EdgePatch(transit_speed_kmh=100.0)
    )
    depot = depot_of(graph, 10, 0)
    tasks = [task("t", 12, 0, 1)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    verify_solution(graph, scenario, depot, tasks, result)
    transit = [step for step in result.steps if step.mode is TravelMode.TRANSIT]
    assert len(transit) == 1 and transit[0].ref.way_id == 11
    assert qmm_edge(graph, scenario, EdgeKey(10, 0, 1)) == qmm_edge(
        graph, scenario, EdgeKey(11, 0, 1)
    )
    assert result.cost.transit_mm == qmm_edge(
        graph, scenario, EdgeKey(10, 0, 1)
    )


def test_equal_ties_are_deterministic() -> None:
    graph = lex_graph(identical=True)
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("t", 12, 0, 1)]

    first = solve_exact(graph, scenario, depot, tasks)
    second = solve_exact(graph, scenario, depot, tasks)

    assert step_signature(first) == step_signature(second)
    assert first.cost == second.cost


def via_builder(**kwargs: object) -> MapBuilder:
    builder = MapBuilder()
    builder.way(1, [(0.000, 0.000), (0.001, 0.000)], osm_nodes=(1, 2), **kwargs)
    builder.way(2, [(0.001, 0.000), (0.002, 0.000)], osm_nodes=(2, 3), **kwargs)
    builder.way(3, [(0.002, 0.000), (0.003, 0.000)], osm_nodes=(3, 4), **kwargs)
    builder.way(4, [(0.002, 0.000), (0.002, 0.001)], osm_nodes=(3, 7), **kwargs)
    builder.way(5, [(0.001, 0.001), (0.001, 0.000)], osm_nodes=(6, 2), **kwargs)
    return builder


def test_via_way_restriction_forces_a_detour() -> None:
    plain = RoadGraph(via_builder().build())
    restricted = RoadGraph(
        via_builder()
        .restriction(20, "no_left_turn", from_way=1, to_way=3, via_way=2)
        .build()
    )
    tasks = [task("t", 3, 0, 1)]
    depot = depot_of(plain, 1, 0)

    free = solve_exact(plain, speeds(plain), depot, tasks)
    fixed = solve_exact(restricted, speeds(restricted), depot, tasks)

    assert free.status is SolveStatus.COMPLETE
    assert fixed.status is SolveStatus.COMPLETE
    verify_solution(restricted, speeds(restricted), depot, tasks, fixed)
    index = service_index(fixed)
    # The direct way-1 -> way-2 -> way-3 chain must not be used.
    assert not (
        index >= 2
        and fixed.steps[index - 2].ref.way_id == 1
        and fixed.steps[index - 1].ref.way_id == 2
    )
    # The restriction makes the intact trip strictly longer.
    assert fixed.cost.transit_mm > free.cost.transit_mm


def test_internal_forbidden_transition_makes_the_task_unreachable() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(20, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)], osm_nodes=(60, 61, 62))
        .restriction(72, "no_straight_on", from_way=20, to_way=20, via_node=61)
        .build()
    )
    scenario = speeds(graph)
    depot = depot_of(graph, 20, 0)
    tasks = [task("t", 20, 0, 2)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.NO_ROUTE
    assert result.steps == ()
    assert result.totals == Totals()
    assert result.unserved == (
        type(result.unserved[0])("t", UnservedReason.UNREACHABLE),
    )
    verify_solution(graph, scenario, depot, tasks, result)


def test_outward_transit_does_not_service_the_reverse_task() -> None:
    graph = RoadGraph(
        MapBuilder().way(
            1,
            [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0), (0.003, 0.0)],
            osm_nodes=(1, 2, 3, 4),
        ).build()
    )
    scenario = speeds(graph)
    depot = depot_of(graph, 1, 0)
    tasks = [task("t", 1, 3, 2)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    verify_solution(graph, scenario, depot, tasks, result)
    assert service_order(result) == ["t"]
    assert EdgeKey(1, 2, 3) in {
        EdgeKey(step.ref.way_id, step.ref.from_vertex, step.ref.to_vertex)
        for step in result.steps
        if step.mode is TravelMode.TRANSIT
    }


def test_two_identical_spans_need_two_passes() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .build()
    )
    scenario = speeds(graph)
    depot = depot_of(graph, 1, 0)
    tasks = [task("first", 1, 0, 1), task("second", 1, 0, 1)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    verify_solution(graph, scenario, depot, tasks, result)
    assert service_order(result) == ["first", "second"]
    one_way = qmm_edge(graph, scenario, EdgeKey(1, 0, 1), TravelMode.SERVICE)
    assert result.totals.service_distance_mm == 2 * one_way


def test_closed_task_edge_is_reported_unreachable() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .build()
    )
    closed = graph.with_override(
        speeds(graph), EdgeKey(1, 0, 1), EdgePatch(closed=True)
    )
    depot = depot_of(graph, 1, 0)
    tasks = [task("t", 1, 0, 1)]

    result = solve_exact(graph, closed, depot, tasks)

    assert result.status is SolveStatus.NO_ROUTE
    assert result.unserved[0].reason is UnservedReason.UNREACHABLE
    verify_solution(graph, closed, depot, tasks, result)


def test_closed_access_edge_is_not_planned() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)], osm_nodes=(1, 2, 3))
        .build()
    )
    blocked = graph.with_override(
        speeds(graph), EdgeKey(1, 0, 1), EdgePatch(closed=True)
    )
    depot = depot_of(graph, 1, 0)
    tasks = [task("t", 1, 1, 2)]

    result = solve_exact(graph, blocked, depot, tasks)

    assert result.status is SolveStatus.NO_ROUTE
    assert result.unserved[0].reason is UnservedReason.NOT_PLANNED
    verify_solution(graph, blocked, depot, tasks, result)


def test_empty_task_set_is_zero() -> None:
    graph = greedy_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)

    result = solve_exact(graph, scenario, depot, [])

    assert result.status is SolveStatus.COMPLETE
    assert result.steps == ()
    assert result.unserved == ()
    assert result.totals == Totals()
    assert result.cost == TripCost(0, 0)
    assert result.stats.task_count == 0
    verify_solution(graph, scenario, depot, [], result)


def test_forward_only_line_without_return_is_no_route() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(1, 2),
        )
        .build()
    )
    scenario = speeds(graph)
    depot = depot_of(graph, 1, 0)
    tasks = [task("t", 1, 0, 1)]

    result = solve_exact(graph, scenario, depot, tasks)

    # The task itself is drivable, but the return to the depot is not, so the
    # combination fails rather than the individual span.
    assert result.status is SolveStatus.NO_ROUTE
    assert result.unserved[0].reason is UnservedReason.NOT_PLANNED
    verify_solution(graph, scenario, depot, tasks, result)


def test_invalid_depot_is_rejected() -> None:
    graph = greedy_graph()
    scenario = speeds(graph)
    tasks = [task("t", 10, 0, 1)]

    with pytest.raises(InvalidDepotError):
        solve_exact(graph, scenario, VertexRef(99, 0), tasks)
    with pytest.raises(InvalidDepotError):
        solve_exact(graph, scenario, VertexRef(10, 3), tasks)


def test_invalid_task_spans_are_rejected() -> None:
    graph = greedy_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)

    for span in ((99, 0, 1), (10, 0, 0), (10, 0, 5)):
        bad = Task(task_id="t", span=SpanRef(*span))
        with pytest.raises(InvalidTaskError):
            solve_exact(graph, scenario, depot, [bad])


def test_duplicate_task_ids_are_rejected() -> None:
    graph = greedy_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("dup", 10, 0, 1), task("dup", 20, 0, 1)]

    with pytest.raises(DuplicateTaskError):
        solve_exact(graph, scenario, depot, tasks)


def test_task_limit_is_a_hard_error() -> None:
    graph = greedy_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("a", 10, 0, 1), task("b", 20, 0, 1)]

    with pytest.raises(TaskLimitExceeded):
        solve_exact(graph, scenario, depot, tasks, limits=SolveLimits(max_tasks=1))


def test_state_limit_is_a_hard_error() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .build()
    )
    scenario = speeds(graph)
    depot = depot_of(graph, 1, 0)
    tasks = [task("t", 1, 0, 1)]

    with pytest.raises(StateLimitExceeded):
        solve_exact(graph, scenario, depot, tasks, limits=SolveLimits(max_states=1))


def test_strict_diagnostics_are_not_no_route() -> None:
    data = (
        MapBuilder()
        .way(
            1,
            [(0.000, 0.0), (0.001, 0.0), (0.002, 0.0)],
            osm_nodes=(1, 2, 3),
        )
        .way(
            2,
            [(0.001, -0.001), (0.001, 0.0), (0.001, 0.001)],
            osm_nodes=(4, 2, 5),
        )
        .restriction(
            30,
            "no_left_turn",
            from_way=1,
            to_way=2,
            via_node=2,
            status=RestrictionStatus.UNSUPPORTED,
            reason="unproven fixture",
        )
        .build()
    )
    strict = RoadGraph(data, strict_restrictions=True)
    lenient = RoadGraph(data)
    depot = depot_of(strict, 1, 0)
    tasks = [task("t", 2, 0, 1)]

    with pytest.raises(InconclusiveSearchError):
        solve_exact(strict, speeds(strict), depot, tasks)

    result = solve_exact(lenient, speeds(lenient), depot, tasks)
    assert result.status is SolveStatus.COMPLETE
    verify_solution(lenient, speeds(lenient), depot, tasks, result)


def diamond_graph(*, restricted: bool = True) -> RoadGraph:
    """A four-way loop ``D-A-B-E-D`` with an optional ``no_left_turn`` at ``A``."""
    d = (0.0, 0.0)
    a = (0.001, 0.0)
    b = (0.001, 0.001)
    e = (0.0, 0.001)
    builder = (
        MapBuilder()
        .way(1, [d, a], osm_nodes=(80, 81))
        .way(2, [a, b], osm_nodes=(81, 82))
        .way(3, [b, e], osm_nodes=(82, 83))
        .way(4, [e, d], osm_nodes=(83, 80))
    )
    if restricted:
        builder.restriction(90, "no_left_turn", from_way=1, to_way=2, via_node=81)
    return RoadGraph(builder.build())


def _brute_force_cost(
    graph: RoadGraph,
    scenario: Scenario,
    depot_node: NodeId,
    spans: Sequence[SpanRef],
) -> tuple[int, int]:
    """Enumerate every legal chain; return the best ``(transit_mm, duration_us)``.

    Unlike a distance matrix, this replay keeps the incoming edge and the
    turn state, so restrictions that depend on the approach are honoured.
    """
    plans: list[tuple[tuple[EdgeKey, ...], NodeId, NodeId, int]] = []
    for ref in spans:
        span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
        keys = span.keys()
        service_us = sum(
            quantize_us(
                graph.edge_cost(key, TravelMode.SERVICE, scenario).duration_s
            )
            for key in keys
        )
        plans.append((keys, span.from_node, span.to_node, service_us))

    full = (1 << len(plans)) - 1
    best: list[tuple[int, int]] = []
    seen: dict[tuple[object, ...], tuple[int, int]] = {}

    def visit(
        node: NodeId,
        state: TurnState,
        mask: int,
        transit_mm: int,
        duration_us: int,
    ) -> None:
        if mask == full and node == depot_node:
            candidate = (transit_mm, duration_us)
            if not best or candidate < best[0]:
                best[:] = [candidate]
            return
        memo_key = (node, state, mask)
        previous = seen.get(memo_key)
        if previous is not None and previous <= (transit_mm, duration_us):
            return
        seen[memo_key] = (transit_mm, duration_us)

        for item in graph.allowed_next(node, state, scenario):
            cost = graph.edge_cost(item.edge.key, TravelMode.TRANSIT, scenario)
            visit(
                item.edge.to_node,
                item.state,
                mask,
                transit_mm + quantize_mm(cost.distance_m),
                duration_us + quantize_us(cost.duration_s),
            )

        for index, (keys, start, _end, service_us) in enumerate(plans):
            bit = 1 << index
            if mask & bit or start != node:
                continue
            current_node = node
            current_state = state
            legal = True
            for key in keys:
                match = next(
                    (
                        item
                        for item in graph.allowed_next(
                            current_node, current_state, scenario
                        )
                        if item.edge.key == key
                    ),
                    None,
                )
                if match is None:
                    legal = False
                    break
                current_node = match.edge.to_node
                current_state = match.state
            if legal:
                visit(
                    current_node,
                    current_state,
                    mask | bit,
                    transit_mm,
                    duration_us + service_us,
                )

    visit(depot_node, TurnState(), 0, 0, 0)
    assert best, "the brute force found no admissible trip"
    return best[0]


def test_brute_force_matches_the_exact_optimum() -> None:
    graph = diamond_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 1, 0)
    tasks = [task("t1", 2, 0, 1), task("t2", 3, 0, 1)]

    result = solve_exact(graph, scenario, depot, tasks)

    assert result.status is SolveStatus.COMPLETE
    verify_solution(graph, scenario, depot, tasks, result)
    expected = _brute_force_cost(
        graph,
        scenario,
        graph.get_way(1).node_id(0),
        [item.span for item in tasks],
    )
    assert (result.cost.transit_mm, result.cost.duration_us) == expected

    free = diamond_graph(restricted=False)
    free_result = solve_exact(free, speeds(free), depot, tasks)
    assert free_result.status is SolveStatus.COMPLETE
    verify_solution(free, speeds(free), depot, tasks, free_result)
    assert result.cost.transit_mm > free_result.cost.transit_mm


def _two_task_result() -> tuple[
    RoadGraph, Scenario, VertexRef, list[Task], ExactResult
]:
    graph = greedy_graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("a", 10, 1, 0), task("b", 20, 1, 0)]
    result = solve_exact(graph, scenario, depot, tasks)
    assert result.status is SolveStatus.COMPLETE
    return graph, scenario, depot, tasks, result


def test_verifier_rejects_a_tampered_step_metric() -> None:
    graph, scenario, depot, tasks, result = _two_task_result()
    tampered = replace(
        result.steps[0],
        distance_mm=result.steps[0].distance_mm + 1,
    )
    broken = replace(result, steps=(tampered, *result.steps[1:]))

    with pytest.raises(SolutionVerificationError):
        verify_solution(graph, scenario, depot, tasks, broken)


def test_verifier_rejects_wrong_totals() -> None:
    graph, scenario, depot, tasks, result = _two_task_result()
    totals = replace(
        result.totals,
        transit_distance_mm=result.totals.transit_distance_mm + 1,
    )
    broken = replace(result, totals=totals)

    with pytest.raises(SolutionVerificationError):
        verify_solution(graph, scenario, depot, tasks, broken)


def test_verifier_rejects_a_duplicate_service() -> None:
    graph, scenario, depot, tasks, result = _two_task_result()
    service = next(
        step for step in result.steps if step.mode is TravelMode.SERVICE
    )
    broken = replace(result, steps=(*result.steps, service))

    with pytest.raises(SolutionVerificationError):
        verify_solution(graph, scenario, depot, tasks, broken)


def test_quantization_rounds_half_up() -> None:
    assert quantize_mm(0.0004) == 0
    assert quantize_mm(0.0005) == 1
    assert quantize_mm(1.0005) == 1001
    assert quantize_us(0.0000004) == 0
    assert quantize_us(0.0000005) == 1
    assert quantize_us(1.0000005) == 1_000_001


def test_quantization_rejects_negative_and_non_finite() -> None:
    for value in (-0.001, float("nan"), float("inf"), True):
        with pytest.raises(InvalidSolverInputError):
            quantize_mm(value)
        with pytest.raises(InvalidSolverInputError):
            quantize_us(value)
