"""Tests for the optional HGS fleet planner and its two-vehicle demo.

This module stays importable without PyVRP: the planning tests are skipped when
the optional ``hgs`` extra is absent, while the plain-data checks always run.
Every published plan is fully re-validated on the road graph, so the seam test
below pins that a candidate is rejected when a via-way restriction fires at the
transit/service joint instead of being reported as a finished plan.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from routing_factories import MapBuilder

from kamchatka.errors import InvalidSolverInputError
from kamchatka.exact import Task, quantize_mm, quantize_us
from kamchatka.fleet import VehicleCapability, load_fleet
from kamchatka.graph import RoadGraph
from kamchatka.hgs import (
    FleetPlanStatus,
    HgsBudget,
    HgsUnavailableError,
    plan_fleet,
)
from kamchatka.hgs_demo import build_demo_graph, build_demo_scenario
from kamchatka.model import Direction, SpanRef, TravelMode, VertexRef

FLEET_PATH = Path(__file__).resolve().parents[1] / "data" / "fleet" / "demo.json"
PYVRP_INSTALLED = importlib.util.find_spec("pyvrp") is not None


def _require_pyvrp() -> None:
    pytest.importorskip("pyvrp")


def _demo():
    return build_demo_scenario(FLEET_PATH)


def _plan(
    demo,
    vehicles=None,
    *,
    seed: int = 0,
    iterations: int = 500,
):
    return plan_fleet(
        demo.graph,
        demo.vehicles if vehicles is None else vehicles,
        demo.depot,
        demo.tasks,
        budget=HgsBudget(max_iterations=iterations),
        seed=seed,
    )


def _recompute(
    graph: RoadGraph,
    scenario,
    ref: SpanRef,
    mode: TravelMode,
) -> tuple[int, int]:
    span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
    distance_mm = 0
    duration_us = 0
    for edge in span.edges:
        cost = graph.edge_cost(edge.key, mode, scenario)
        distance_mm += quantize_mm(cost.distance_m)
        duration_us += quantize_us(cost.duration_s)
    return distance_mm, duration_us


def _shape(plan) -> list[tuple[str, tuple[str, ...], int]]:
    return [
        (vehicle.vehicle_id, vehicle.task_ids, vehicle.duration_us)
        for vehicle in plan.vehicles
    ]


# ------------------------------------------------ always-on (no PyVRP) checks


def test_module_reports_supported_pyvrp() -> None:
    import kamchatka.hgs as hgs

    assert hgs.SUPPORTED_PYVRP == "0.12.2"


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "10"])
def test_budget_rejects_invalid_iterations(value: object) -> None:
    with pytest.raises(InvalidSolverInputError):
        HgsBudget(max_iterations=value)  # type: ignore[arg-type]


def test_demo_selects_only_plow_vehicles() -> None:
    demo = _demo()

    assert [vehicle.id for vehicle in demo.vehicles] == ["tractor-01", "plow-01"]
    assert all(vehicle.service_speed_kmh is not None for vehicle in demo.vehicles)
    assert "dump-01" not in {vehicle.id for vehicle in demo.vehicles}


def test_demo_graph_has_depot_and_four_tasks() -> None:
    demo = build_demo_graph()

    assert [task.task_id for task in demo.tasks] == [
        "east-1",
        "east-2",
        "north-1",
        "north-2",
    ]
    way = demo.graph.get_way(demo.depot.way_id)
    assert way.node_id(demo.depot.vertex_index) == 9000


@pytest.mark.skipif(PYVRP_INSTALLED, reason="PyVRP is installed")
def test_planner_requires_pyvrp() -> None:
    demo = _demo()

    with pytest.raises(HgsUnavailableError):
        plan_fleet(demo.graph, demo.vehicles, demo.depot, demo.tasks)


# --------------------------------------------------------- planning (PyVRP)


def test_plan_covers_every_task_with_both_vehicles() -> None:
    _require_pyvrp()
    demo = _demo()
    plan = _plan(demo)

    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.makespan_us is not None
    assert {vehicle.vehicle_id for vehicle in plan.vehicles} == {
        "tractor-01",
        "plow-01",
    }

    covered = [task_id for vehicle in plan.vehicles for task_id in vehicle.task_ids]
    assert sorted(covered) == sorted(task.task_id for task in demo.tasks)
    assert len(covered) == len(set(covered))


def test_two_vehicles_beat_either_vehicle_alone() -> None:
    _require_pyvrp()
    demo = _demo()
    plan = _plan(demo)
    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.makespan_us is not None

    for vehicle in demo.vehicles:
        single = _plan(demo, [vehicle])
        assert single.status is FleetPlanStatus.COMPLETE
        assert single.makespan_us is not None
        assert plan.makespan_us < single.makespan_us


def test_steps_match_the_road_graph_and_loop_at_the_depot() -> None:
    _require_pyvrp()
    demo = _demo()
    plan = _plan(demo)
    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.makespan_us is not None

    depot_node = demo.graph.get_way(demo.depot.way_id).node_id(demo.depot.vertex_index)
    sources = {vehicle.id: vehicle for vehicle in demo.vehicles}

    makespan = 0
    for vehicle in plan.vehicles:
        source = sources[vehicle.vehicle_id]
        scenario = demo.graph.new_scenario(
            service_speed_kmh=source.service_speed_kmh,
            transit_speed_kmh=source.transit_speed_kmh,
        )

        distance_mm = 0
        duration_us = 0
        for step in vehicle.steps:
            step_mm, step_us = _recompute(demo.graph, scenario, step.ref, step.mode)
            assert step.distance_mm == step_mm
            assert step.duration_us == step_us
            distance_mm += step_mm
            duration_us += step_us
        assert vehicle.distance_mm == distance_mm
        assert vehicle.duration_us == duration_us

        flat = demo.graph.validate_path(
            [step.ref for step in vehicle.steps], scenario
        )
        assert flat[0].from_node == depot_node
        assert flat[-1].to_node == depot_node
        makespan = max(makespan, vehicle.duration_us)

    assert plan.makespan_us == makespan


def test_plan_reports_seed_budget_and_version() -> None:
    _require_pyvrp()
    demo = _demo()

    plan = plan_fleet(
        demo.graph,
        demo.vehicles,
        demo.depot,
        demo.tasks,
        budget=HgsBudget(max_iterations=250),
        seed=7,
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.seed == 7
    assert plan.budget.max_iterations == 250
    assert plan.budget.describe() == "max_iterations=250"
    assert plan.pyvrp_version == "0.12.2"


def test_same_seed_gives_the_same_plan() -> None:
    _require_pyvrp()
    demo = _demo()

    first = _plan(demo, seed=11)
    second = _plan(demo, seed=11)

    assert first.status is FleetPlanStatus.COMPLETE
    assert second.status is FleetPlanStatus.COMPLETE
    assert first.makespan_us == second.makespan_us
    assert _shape(first) == _shape(second)


def test_seam_turn_restriction_rejects_the_candidate() -> None:
    _require_pyvrp()
    data = (
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .way(2, [(0.001, 0.0), (0.001, 0.001)], osm_nodes=(2, 3))
        .restriction(500, "no_left_turn", from_way=1, to_way=2, via_node=2)
        .build()
    )
    graph = RoadGraph(data)
    depot = VertexRef(1, 0)
    tasks = (Task(task_id="seam", span=SpanRef(2, 0, 1)),)
    vehicles = load_fleet(FLEET_PATH).with_capability(VehicleCapability.PLOW)[:1]

    plan = plan_fleet(
        graph,
        vehicles,
        depot,
        tasks,
        budget=HgsBudget(max_iterations=200),
    )

    assert plan.status is FleetPlanStatus.NO_PLAN
    assert plan.makespan_us is None
    assert plan.message is not None
    assert "500" in plan.message
    assert "not drivable" in plan.message.lower()


def test_unreachable_task_reports_no_plan() -> None:
    _require_pyvrp()
    data = (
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
    graph = RoadGraph(data)
    depot = VertexRef(1, 0)
    tasks = (Task(task_id="far", span=SpanRef(2, 0, 1)),)
    vehicles = load_fleet(FLEET_PATH).with_capability(VehicleCapability.PLOW)[:1]

    plan = plan_fleet(
        graph,
        vehicles,
        depot,
        tasks,
        budget=HgsBudget(max_iterations=50),
    )

    assert plan.status is FleetPlanStatus.NO_PLAN
    assert plan.makespan_us is None
    assert plan.message is not None
    assert "cannot be reached" in plan.message
