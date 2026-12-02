"""Tests for the reproducible HGS run on the real Khabarovsk map.

The map is loaded once per module in strict mode. The heavily built
PyVRP-backed run is a module-scoped fixture, so its map is parsed once and the
plan is computed once; the map-loading and report-formatting checks run even
without the optional PyVRP extra.
"""

from __future__ import annotations

import pytest

from kamchatka.hgs import FleetPlan, FleetPlanStatus, HgsBudget
from kamchatka.hgs_khabarovsk_demo import (
    DEPOT,
    EXPECTED_MAP_SHA256,
    KHV_TASKS,
    build_khabarovsk_graph,
    render_report,
    run_khabarovsk_demo,
)
from kamchatka.model import TravelMode


@pytest.fixture(scope="module")
def khabarovsk_graph():
    return build_khabarovsk_graph()


@pytest.fixture(scope="module")
def khabarovsk_run():
    pytest.importorskip("pyvrp")
    return run_khabarovsk_demo(seed=42, iterations=80)


# ------------------------------------------------ map and fixed references


def test_graph_is_strict_and_pinned_to_expected_map(khabarovsk_graph) -> None:
    assert khabarovsk_graph.strict_restrictions is True
    assert khabarovsk_graph.map_sha256 == EXPECTED_MAP_SHA256


def test_all_fixed_tasks_resolve_on_the_real_map(khabarovsk_graph) -> None:
    graph = khabarovsk_graph
    way = graph.get_way(DEPOT.way_id)
    assert way.vertex_count > max(task.span.to_vertex for task in KHV_TASKS)

    for task in KHV_TASKS:
        span = graph.resolve_span(
            task.span.way_id, task.span.from_vertex, task.span.to_vertex
        )
        assert span.edges
        assert span.from_node == way.node_id(task.span.from_vertex)
        assert span.to_node == way.node_id(task.span.to_vertex)

    assert all(task.span.way_id == DEPOT.way_id for task in KHV_TASKS)
    assert len({task.task_id for task in KHV_TASKS}) == len(KHV_TASKS)
    segments = [(task.span.from_vertex, task.span.to_vertex) for task in KHV_TASKS]
    assert len(set(segments)) == len(segments)


# ------------------------------------------------- verified planning (PyVRP)


def test_plan_covers_each_task_once_and_excludes_dump(khabarovsk_run) -> None:
    plan = khabarovsk_run.plan
    assert plan.status is FleetPlanStatus.COMPLETE

    vehicle_ids = {vehicle.vehicle_id for vehicle in plan.vehicles}
    assert vehicle_ids
    assert "dump-01" not in vehicle_ids
    assert vehicle_ids <= {"tractor-01", "plow-01"}

    covered = [task_id for vehicle in plan.vehicles for task_id in vehicle.task_ids]
    assert sorted(covered) == sorted(task.task_id for task in KHV_TASKS)
    assert len(covered) == len(set(covered))


def test_routes_start_and_end_at_the_depot(khabarovsk_run) -> None:
    graph = khabarovsk_run.graph
    depot_node = graph.get_way(DEPOT.way_id).node_id(DEPOT.vertex_index)

    assert khabarovsk_run.plan.vehicles
    for vehicle in khabarovsk_run.plan.vehicles:
        assert vehicle.steps
        first = graph.resolve_span(*tuple(vehicle.steps[0].ref))
        last = graph.resolve_span(*tuple(vehicle.steps[-1].ref))
        assert first.from_node == depot_node
        assert last.to_node == depot_node


def test_breakdown_matches_verified_steps_and_makespan(khabarovsk_run) -> None:
    plan = khabarovsk_run.plan
    assert plan.status is FleetPlanStatus.COMPLETE

    by_id = {vehicle.vehicle_id: vehicle for vehicle in plan.vehicles}
    assert len(khabarovsk_run.breakdown) == len(plan.vehicles)

    makespan = 0
    for item in khabarovsk_run.breakdown:
        vehicle = by_id[item.vehicle_id]
        transit = sum(
            step.duration_us
            for step in vehicle.steps
            if step.mode is TravelMode.TRANSIT
        )
        service = sum(
            step.duration_us
            for step in vehicle.steps
            if step.mode is TravelMode.SERVICE
        )
        assert item.transit_us == transit
        assert item.service_us == service
        assert item.total_us == transit + service
        assert item.total_us == vehicle.duration_us
        makespan = max(makespan, item.total_us)

    assert plan.makespan_us == makespan


# ------------------------------------------------------- explicit no_plan


def test_render_reports_no_plan_without_a_route() -> None:
    plan = FleetPlan(
        status=FleetPlanStatus.NO_PLAN,
        vehicles=(),
        makespan_us=None,
        seed=42,
        budget=HgsBudget(max_iterations=80),
        message="HGS found no verified plan within the configured budget",
        pyvrp_version="0.12.2",
    )

    text = render_report(plan, (), map_sha256=EXPECTED_MAP_SHA256, elapsed_s=1.5)

    assert "status: no_plan" in text
    assert "no verified plan" in text
    assert "makespan:" not in text
    assert "khv-" not in text
    assert EXPECTED_MAP_SHA256 in text
