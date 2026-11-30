"""Open ``A -> B`` route tests on hand-built ``MapData`` snapshots.

The open route reuses the graph, the scenario layer and the turn engine. These
tests pin the contract that matters for the MVP: the trip is one-way (no return
to the start), it minimises transit time, it honours closed edges and turn
restrictions, and it never hides search errors behind a ``no_route``.
"""

from __future__ import annotations

import pytest
from routing_factories import MapBuilder
from solver_factories import depot_of, qmm_edge, qus_edge, speeds

from kamchatka.errors import (
    InconclusiveSearchError,
    InvalidSolverInputError,
    StateLimitExceeded,
)
from kamchatka.exact import OpenRoute, SolveLimits, SolveStatus, solve_open_route
from kamchatka.graph import RoadGraph
from kamchatka.model import Direction, EdgeKey, TravelMode, VertexRef
from kamchatka.scenario import EdgePatch


def one_way_chain() -> RoadGraph:
    """Two forward-only lines ``A -> B -> C`` sharing OSM nodes."""
    return RoadGraph(
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(1, 2),
        )
        .way(
            2,
            [(0.001, 0.0), (0.002, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(2, 3),
        )
        .build()
    )


# ------------------------------------------------------- direction and totals


def test_open_route_follows_a_one_way_chain() -> None:
    graph = one_way_chain()
    scenario = speeds(graph)
    start = depot_of(graph, 1, 0)  # A
    finish = depot_of(graph, 2, 1)  # C

    route = solve_open_route(graph, scenario, start, finish)

    assert route.status is SolveStatus.COMPLETE
    assert [tuple(step.ref) for step in route.steps] == [(1, 0, 1), (2, 0, 1)]
    assert all(step.mode is TravelMode.TRANSIT for step in route.steps)
    assert all(step.task_id is None for step in route.steps)
    expected_mm = qmm_edge(graph, scenario, EdgeKey(1, 0, 1)) + qmm_edge(
        graph, scenario, EdgeKey(2, 0, 1)
    )
    expected_us = qus_edge(graph, scenario, EdgeKey(1, 0, 1)) + qus_edge(
        graph, scenario, EdgeKey(2, 0, 1)
    )
    assert route.distance_mm == expected_mm
    assert route.duration_us == expected_us
    assert route.distance_m == pytest.approx(expected_mm / 1000.0)
    assert route.duration_s == pytest.approx(expected_us / 1_000_000.0)


def test_open_route_is_one_way() -> None:
    graph = one_way_chain()
    scenario = speeds(graph)

    # The forward chain is drivable, the reverse chain has no directed edges.
    route = solve_open_route(
        graph, scenario, depot_of(graph, 2, 1), depot_of(graph, 1, 0)
    )

    assert route.status is SolveStatus.NO_ROUTE
    assert route.steps == ()
    assert route.distance_mm == 0
    assert route.duration_us == 0


def diamond_map() -> MapBuilder:
    """``A -> J`` then a direct and a detour branch that rejoin at ``B``."""
    return (
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .way(2, [(0.001, 0.0), (0.002, 0.0)], osm_nodes=(2, 3))
        .way(3, [(0.001, 0.0), (0.001, 0.001)], osm_nodes=(2, 4))
        .way(4, [(0.001, 0.001), (0.002, 0.0)], osm_nodes=(4, 3))
    )


def test_open_route_detours_around_a_closed_edge() -> None:
    graph = RoadGraph(diamond_map().build())
    base = speeds(graph)
    closed = graph.with_override(base, EdgeKey(2, 0, 1), EdgePatch(closed=True))
    start = depot_of(graph, 1, 0)  # A
    finish = depot_of(graph, 2, 1)  # B

    direct = solve_open_route(graph, base, start, finish)
    detour = solve_open_route(graph, closed, start, finish)

    assert direct.status is SolveStatus.COMPLETE
    assert [step.ref.way_id for step in direct.steps] == [1, 2]
    assert detour.status is SolveStatus.COMPLETE
    assert [step.ref.way_id for step in detour.steps] == [1, 3, 4]
    assert detour.distance_mm > direct.distance_mm


def test_open_route_reports_no_route_when_every_edge_is_closed() -> None:
    graph = one_way_chain()
    closed = graph.with_override(
        speeds(graph), EdgeKey(2, 0, 1), EdgePatch(closed=True)
    )

    route = solve_open_route(
        graph, closed, depot_of(graph, 1, 0), depot_of(graph, 2, 1)
    )

    assert route.status is SolveStatus.NO_ROUTE
    assert route.steps == ()


def via_restriction_map() -> MapBuilder:
    """``1 -> 2 -> 3`` plus a dead-end ``4`` for a legal detour at node 3."""
    return (
        MapBuilder()
        .way(1, [(0.000, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .way(2, [(0.001, 0.0), (0.002, 0.0)], osm_nodes=(2, 3))
        .way(3, [(0.002, 0.0), (0.003, 0.0)], osm_nodes=(3, 4))
        .way(4, [(0.002, 0.0), (0.002, 0.001)], osm_nodes=(3, 7))
    )


def test_open_route_respects_a_via_way_turn_restriction() -> None:
    free = RoadGraph(via_restriction_map().build())
    restricted = RoadGraph(
        via_restriction_map()
        .restriction(20, "no_left_turn", from_way=1, to_way=3, via_way=2)
        .build()
    )
    free_scenario = speeds(free)
    restricted_scenario = speeds(restricted)

    direct = solve_open_route(
        free, free_scenario, depot_of(free, 1, 0), depot_of(free, 3, 1)
    )
    detour = solve_open_route(
        restricted,
        restricted_scenario,
        depot_of(restricted, 1, 0),
        depot_of(restricted, 3, 1),
    )

    assert direct.status is SolveStatus.COMPLETE
    assert [step.ref.way_id for step in direct.steps] == [1, 2, 3]
    assert detour.status is SolveStatus.COMPLETE
    way_ids = [step.ref.way_id for step in detour.steps]
    # The restricted ``way 1 -> via way 2 -> way 3`` movement is never used.
    assert not any(way_ids[i : i + 3] == [1, 2, 3] for i in range(len(way_ids) - 2))
    assert detour.distance_mm > direct.distance_mm


# --------------------------------------------------------- objective and speed


def test_open_route_minimises_transit_time() -> None:
    start_point = (0.0, 0.0)
    finish_point = (0.002, 0.0)
    bend = (0.001, 0.001)
    graph = RoadGraph(
        MapBuilder()
        .way(
            1,
            [start_point, finish_point],
            direction=Direction.FORWARD,
            osm_nodes=(1, 2),
        )
        .way(
            2,
            [start_point, bend, finish_point],
            direction=Direction.FORWARD,
            osm_nodes=(1, 3, 2),
        )
        .build()
    )
    base = speeds(graph, transit=36.0)
    # The geometrically shorter way 1 is far slower than the way 2 detour.
    scenario = graph.with_override(
        base, EdgeKey(1, 0, 1), EdgePatch(transit_speed_kmh=2.0)
    )

    route = solve_open_route(
        graph, scenario, depot_of(graph, 1, 0), depot_of(graph, 1, 1)
    )

    assert route.status is SolveStatus.COMPLETE
    assert [step.ref.way_id for step in route.steps] == [2, 2]
    assert route.duration_us == qus_edge(
        graph, scenario, EdgeKey(2, 0, 1)
    ) + qus_edge(graph, scenario, EdgeKey(2, 1, 2))


def test_open_route_time_depends_on_the_transit_speed() -> None:
    graph = one_way_chain()
    fast = speeds(graph, transit=36.0)
    slow = speeds(graph, transit=9.0)
    start = depot_of(graph, 1, 0)
    finish = depot_of(graph, 2, 1)

    fast_route = solve_open_route(graph, fast, start, finish)
    slow_route = solve_open_route(graph, slow, start, finish)

    assert fast_route.distance_mm == slow_route.distance_mm
    assert slow_route.duration_us > fast_route.duration_us
    assert fast_route.duration_us == qus_edge(
        graph, fast, EdgeKey(1, 0, 1)
    ) + qus_edge(graph, fast, EdgeKey(2, 0, 1))


def mismatched_graph(end_lon: float) -> RoadGraph:
    """One two-vertex line on way 1, with a caller-chosen segment length."""
    return RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (end_lon, 0.0)], osm_nodes=(1, 2))
        .build()
    )


def test_open_route_rejects_a_foreign_scenario() -> None:
    short = mismatched_graph(0.001)
    long = mismatched_graph(0.002)
    start = depot_of(short, 1, 0)
    finish = depot_of(short, 1, 1)

    with pytest.raises(InvalidSolverInputError) as excinfo:
        solve_open_route(short, speeds(long), start, finish)
    assert "incompatible" in str(excinfo.value)

    own = speeds(short)
    route = solve_open_route(short, own, start, finish)
    assert route.status is SolveStatus.COMPLETE
    assert route.distance_mm == qmm_edge(short, own, EdgeKey(1, 0, 1))


# ------------------------------------------------------ endpoints and errors


def test_open_route_between_the_same_node_is_empty() -> None:
    graph = one_way_chain()
    scenario = speeds(graph)

    route = solve_open_route(
        graph, scenario, depot_of(graph, 1, 0), depot_of(graph, 1, 0)
    )
    assert route.status is SolveStatus.COMPLETE
    assert route.steps == ()
    assert route.distance_mm == 0
    assert route.duration_us == 0

    # Two different references that resolve to the same shared node collapse
    # to the same empty route.
    shared = solve_open_route(
        graph, scenario, depot_of(graph, 1, 1), depot_of(graph, 2, 0)
    )
    assert shared.status is SolveStatus.COMPLETE
    assert shared.steps == ()


def test_open_route_rejects_invalid_references() -> None:
    graph = one_way_chain()
    scenario = speeds(graph)
    ok = depot_of(graph, 1, 0)

    for bad in (VertexRef(99, 0), VertexRef(1, 99), VertexRef(1, -1)):
        with pytest.raises(InvalidSolverInputError):
            solve_open_route(graph, scenario, bad, ok)
        with pytest.raises(InvalidSolverInputError):
            solve_open_route(graph, scenario, ok, bad)


def ambiguous_only_via_map() -> MapBuilder:
    """``only_straight_on`` via way 2 that strict mode cannot disambiguate."""
    return (
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .way(
            2,
            [(0.001, 0.0), (0.002, 0.0), (0.003, 0.0)],
            osm_nodes=(2, 3, 4),
        )
        .way(
            3,
            [(0.002, 0.0), (0.002, 0.001), (0.003, 0.0)],
            osm_nodes=(3, 5, 4),
        )
        .restriction(200, "only_straight_on", from_way=1, to_way=3, via_way=2)
    )


def test_open_route_strict_uncertainty_is_not_no_route() -> None:
    strict = RoadGraph(ambiguous_only_via_map().build(), strict_restrictions=True)
    scenario = speeds(strict)

    with pytest.raises(InconclusiveSearchError) as captured:
        solve_open_route(
            strict, scenario, depot_of(strict, 1, 0), depot_of(strict, 3, 2)
        )
    assert captured.value.relation_id == 200


def test_open_route_state_limit_is_a_hard_error() -> None:
    graph = one_way_chain()
    scenario = speeds(graph)

    with pytest.raises(StateLimitExceeded):
        solve_open_route(
            graph,
            scenario,
            depot_of(graph, 1, 0),
            depot_of(graph, 2, 1),
            limits=SolveLimits(max_states=1),
        )


def test_open_route_api_is_exported() -> None:
    import kamchatka

    assert kamchatka.solve_open_route is solve_open_route
    assert kamchatka.OpenRoute is OpenRoute
