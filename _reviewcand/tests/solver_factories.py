"""Helpers shared by the exact-solver and saved-run tests."""

from __future__ import annotations

from collections.abc import Sequence

from routing_factories import MapBuilder

from kamchatka.exact import ExactResult, Task, quantize_mm, quantize_us
from kamchatka.graph import RoadGraph
from kamchatka.model import EdgeKey, SpanRef, TravelMode, VertexRef
from kamchatka.scenario import Scenario


def task(
    task_id: str,
    way_id: int,
    from_vertex: int,
    to_vertex: int,
    *,
    priority: int = 1,
) -> Task:
    """Build a :class:`Task` from the tuple fields used in the benchmark."""
    return Task(
        task_id=task_id,
        span=SpanRef(way_id, from_vertex, to_vertex),
        priority=priority,
    )


def speeds(
    graph: RoadGraph,
    *,
    service: float = 18.0,
    transit: float = 36.0,
) -> Scenario:
    """A scenario with both static benchmark speeds set."""
    return graph.new_scenario(
        service_speed_kmh=service, transit_speed_kmh=transit
    )


def qmm_edge(
    graph: RoadGraph,
    scenario: Scenario,
    key: EdgeKey,
    mode: TravelMode = TravelMode.TRANSIT,
) -> int:
    """Quantized millimetres of one atomic edge in the given mode."""
    return quantize_mm(graph.edge_cost(key, mode, scenario).distance_m)


def qus_edge(
    graph: RoadGraph,
    scenario: Scenario,
    key: EdgeKey,
    mode: TravelMode = TravelMode.TRANSIT,
) -> int:
    """Quantized microseconds of one atomic edge in the given mode."""
    return quantize_us(graph.edge_cost(key, mode, scenario).duration_s)


def qmm_span(
    graph: RoadGraph,
    scenario: Scenario,
    way_id: int,
    from_vertex: int,
    to_vertex: int,
    mode: TravelMode = TravelMode.SERVICE,
) -> int:
    """Quantized millimetres of a resolved span in the given mode."""
    span = graph.resolve_span(way_id, from_vertex, to_vertex)
    keys = span.keys()
    return sum(
        quantize_mm(graph.edge_cost(key, mode, scenario).distance_m)
        for key in keys
    )


def service_order(result: ExactResult) -> list[str | None]:
    """Task ids in service order."""
    return [
        step.task_id
        for step in result.steps
        if step.mode is TravelMode.SERVICE
    ]


def service_index(result: ExactResult) -> int:
    """Index of the single service step of a one-task result."""
    for index, step in enumerate(result.steps):
        if step.mode is TravelMode.SERVICE:
            return index
    raise AssertionError("the result has no service step")


def transit_way_ids(result: ExactResult) -> list[int]:
    """Way ids of the transit steps in travel order."""
    return [
        step.ref.way_id
        for step in result.steps
        if step.mode is TravelMode.TRANSIT
    ]


def step_signature(result: ExactResult) -> tuple[tuple[object, ...], ...]:
    """A stable, comparable summary of the published steps."""
    return tuple(
        (
            step.mode,
            step.task_id,
            tuple(step.ref),
            step.distance_mm,
            step.duration_us,
        )
        for step in result.steps
    )


def depot_of(graph: RoadGraph, way_id: int, vertex_index: int = 0) -> VertexRef:
    """A vertex reference that names an existing line vertex."""
    graph.get_way(way_id)
    return VertexRef(way_id, vertex_index)


def build_line(
    way_id: int,
    points: Sequence[tuple[float, float]],
    *,
    osm_nodes: Sequence[int],
    **kwargs: object,
) -> MapBuilder:
    """Small convenience wrapper around ``MapBuilder.way``."""
    return MapBuilder().way(way_id, points, osm_nodes=osm_nodes, **kwargs)
