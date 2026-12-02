"""Optional fleet planner built on top of PyVRP 0.12 (the ``hgs`` extra).

The base package never imports PyVRP: this module is importable without it and
only :func:`plan_fleet`, :meth:`HgsBudget.stop` and the demo touch the library
lazily. The planner uses a fast HGS heuristic to *propose* a distribution of
``n`` mandatory directed tasks between several vehicles and a visiting order
per vehicle. Every proposal is then expanded into full directed road edges and
re-validated through the ordinary :class:`RoadGraph` turn engine, so a proposal
is only ever reported as a plan once it has been replayed on the real graph.

Encoding
--------
PyVRP routes locations, so the directed task structure is folded into an
asymmetric matrix with one profile per vehicle::

    depot -> task i   travel(depot, start_i)  + service_i
    task i -> task j  travel(end_i, start_j)  + service_j
    task i -> depot   travel(end_i, depot)
    depot -> depot    0 / 0

Service is charged once, on the incoming arc, which keeps a route's PyVRP
duration equal to the real transit plus cleaning time of that route. Durations
are integer microseconds and distances integer millimetres, matching
:mod:`kamchatka.exact`. The travel times come from a plain Dijkstra over the
road edges (a surrogate that deliberately ignores turn state); turn
restrictions are enforced later by the validator, exactly so a via-way
restriction can stop a candidate at a transit/service seam.

Objective
---------
The demonstration objective is the fleet makespan, i.e. the longest single
vehicle route (transit plus service). PyVRP minimises the *sum* of route
durations, so the planner binary-searches the per-vehicle ``shift_duration``
cap: the smallest cap for which HGS still yields a fully re-validated plan
bounds the makespan. Among all verified candidates the one with the smallest
recomputed makespan is returned.
"""

from __future__ import annotations

import heapq
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import PackageNotFoundError, version
from itertools import count
from typing import Any, Final

from .errors import (
    EdgeUnavailableError,
    InconclusiveSearchError,
    InvalidSolverInputError,
    InvalidSpanError,
    KamchatkaError,
    PathValidationError,
    StateLimitExceeded,
    UnknownWayError,
    UnsupportedRestrictionError,
)
from .exact import SolveLimits, Task, quantize_mm, quantize_us
from .fleet import FleetVehicle
from .graph import RoadGraph
from .model import Edge, EdgeKey, NodeId, SpanRef, TravelMode, VertexRef
from .scenario import Scenario
from .turns import AllowedNext, TurnState

__all__ = [
    "FleetPlan",
    "FleetPlanStatus",
    "HgsBudget",
    "HgsUnavailableError",
    "VehiclePlan",
    "VehiclePlanStep",
    "plan_fleet",
    "span_round_trip_reachable",
]

SUPPORTED_PYVRP: Final = "0.12.2"

_DEPOT_INDEX: Final = 0

# The expansion can prove that a proposed task-to-task seam is not drivable.
# PyVRP fills omitted arcs with ``MAX_VALUE`` (a large but stable sentinel), so
# dropping the arc makes HGS search another order without numeric warnings.
_MAX_FORBIDDEN_ARCS: Final = 64
_MAX_RETRIES_PER_CAP: Final = 16


class HgsUnavailableError(KamchatkaError):
    """PyVRP, the optional ``hgs`` extra, is not installed."""


class FleetPlanStatus(StrEnum):
    """Outcome of one fleet planning run."""

    COMPLETE = "complete"
    NO_PLAN = "no_plan"


@dataclass(frozen=True, slots=True)
class HgsBudget:
    """Search budget of one HGS solve, expressed in solver iterations."""

    max_iterations: int = 300

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_iterations, bool)
            or not isinstance(self.max_iterations, int)
            or self.max_iterations < 1
        ):
            raise InvalidSolverInputError(
                f"max_iterations must be an integer >= 1, got {self.max_iterations!r}"
            )

    def stop(self) -> Any:
        """Build the PyVRP stopping criterion, importing it lazily."""
        try:
            from pyvrp.stop import MaxIterations
        except ImportError as error:  # pragma: no cover - depends on the install
            raise HgsUnavailableError(
                "PyVRP is not installed; install the optional 'hgs' extra "
                "(pip install 'kamchatka[hgs]')"
            ) from error
        return MaxIterations(self.max_iterations)

    def describe(self) -> str:
        """Stable human readable summary, used by the demo and tests."""
        return f"max_iterations={self.max_iterations}"


@dataclass(frozen=True, slots=True)
class VehiclePlanStep:
    """One published step of a vehicle route: a service span or a transit edge."""

    mode: TravelMode
    ref: SpanRef
    task_id: str | None
    distance_mm: int
    duration_us: int

    @property
    def distance_m(self) -> float:
        return self.distance_mm / 1000.0

    @property
    def duration_s(self) -> float:
        return self.duration_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class VehiclePlan:
    """One verified vehicle route, starting and ending at the depot."""

    vehicle_id: str
    task_ids: tuple[str, ...]
    steps: tuple[VehiclePlanStep, ...]
    distance_mm: int
    duration_us: int

    @property
    def distance_m(self) -> float:
        return self.distance_mm / 1000.0

    @property
    def duration_s(self) -> float:
        return self.duration_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class FleetPlan:
    """Verified makespan plan or an explicit, non-fake ``no_plan`` outcome."""

    status: FleetPlanStatus
    vehicles: tuple[VehiclePlan, ...]
    makespan_us: int | None
    seed: int
    budget: HgsBudget
    message: str | None
    pyvrp_version: str | None

    @property
    def makespan_s(self) -> float | None:
        return None if self.makespan_us is None else self.makespan_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class _TaskInfo:
    task: Task
    start_node: NodeId
    end_node: NodeId
    start_ref: VertexRef
    end_ref: VertexRef


def _require_pyvrp() -> tuple[Any, str]:
    """Import the PyVRP builder or raise a clear optional-dependency error."""
    try:
        from pyvrp import Model
    except ImportError as error:
        raise HgsUnavailableError(
            "PyVRP is not installed; install the optional 'hgs' extra "
            "(pip install 'kamchatka[hgs]')"
        ) from error
    try:
        installed = version("pyvrp")
    except PackageNotFoundError:  # pragma: no cover - metadata always present
        installed = "unknown"
    return Model, installed


def _resolve_depot(graph: RoadGraph, depot: VertexRef) -> NodeId:
    """Resolve a depot vertex reference into its network node."""
    try:
        parsed = depot if isinstance(depot, VertexRef) else VertexRef(*depot)
    except (TypeError, ValueError) as error:
        raise InvalidSolverInputError(f"invalid depot {depot!r}") from error
    if (
        isinstance(parsed.way_id, bool)
        or not isinstance(parsed.way_id, int)
        or isinstance(parsed.vertex_index, bool)
        or not isinstance(parsed.vertex_index, int)
    ):
        raise InvalidSolverInputError(f"depot {parsed!r} must use integer fields")
    try:
        way = graph.get_way(parsed.way_id)
    except UnknownWayError as error:
        raise InvalidSolverInputError(
            f"depot way {parsed.way_id!r} is not present in the graph"
        ) from error
    if not 0 <= parsed.vertex_index < way.vertex_count:
        raise InvalidSolverInputError(
            f"depot vertex {parsed.vertex_index!r} is outside way {parsed.way_id!r}"
        )
    return way.node_id(parsed.vertex_index)


def _task_infos(graph: RoadGraph, tasks: Sequence[Task]) -> tuple[_TaskInfo, ...]:
    infos: list[_TaskInfo] = []
    for task in tasks:
        ref = task.span
        try:
            span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
        except (InvalidSpanError, ValueError) as error:
            raise InvalidSolverInputError(
                f"task {task.task_id!r}: {error}"
            ) from error
        infos.append(
            _TaskInfo(
                task=task,
                start_node=span.from_node,
                end_node=span.to_node,
                start_ref=VertexRef(ref.way_id, ref.from_vertex),
                end_ref=VertexRef(ref.way_id, ref.to_vertex),
            )
        )
    return tuple(infos)


def _span_totals(
    graph: RoadGraph,
    scenario: Scenario,
    ref: SpanRef,
    mode: TravelMode,
) -> tuple[int, int]:
    """Quantized ``(mm, us)`` of one directed span in the given mode."""
    span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
    distance_mm = 0
    duration_us = 0
    keys: tuple[EdgeKey, ...] = span.keys()
    for key in keys:
        cost = graph.edge_cost(key, mode, scenario)
        distance_mm += quantize_mm(cost.distance_m)
        duration_us += quantize_us(cost.duration_s)
    return distance_mm, duration_us


def _shortest(
    graph: RoadGraph,
    scenario: Scenario,
    source: NodeId,
) -> dict[NodeId, tuple[int, int]]:
    """Lexicographic ``(duration_us, distance_mm)`` shortest travel times.

    This is only a surrogate for HGS: it walks the directed road edges without
    the turn state, skipping edges the scenario closes or leaves undefined.
    """
    best: dict[NodeId, tuple[int, int]] = {source: (0, 0)}
    sequence = count()
    heap: list[tuple[int, int, int, NodeId]] = [(0, 0, next(sequence), source)]
    while heap:
        duration_us, distance_mm, _, node = heapq.heappop(heap)
        if best.get(node) != (duration_us, distance_mm):
            continue
        for edge in graph.outgoing(node):
            try:
                cost = graph.edge_cost(edge.key, TravelMode.TRANSIT, scenario)
            except EdgeUnavailableError:
                continue
            next_us = duration_us + quantize_us(cost.duration_s)
            next_mm = distance_mm + quantize_mm(cost.distance_m)
            previous = best.get(edge.to_node)
            if previous is not None and previous <= (next_us, next_mm):
                continue
            best[edge.to_node] = (next_us, next_mm)
            heapq.heappush(heap, (next_us, next_mm, next(sequence), edge.to_node))
    return best


def _vehicle_arcs(
    graph: RoadGraph,
    vehicle: FleetVehicle,
    depot_node: NodeId,
    infos: tuple[_TaskInfo, ...],
) -> tuple[Scenario, dict[tuple[int, int], tuple[int, int]]]:
    """Build the directed HGS matrix for one vehicle.

    Keys are ``(from_location, to_location)`` with ``0`` the depot and ``i + 1``
    the ``i``-th task; values are ``(distance_mm, duration_us)``.
    """
    scenario = graph.new_scenario(
        service_speed_kmh=vehicle.service_speed_kmh,
        transit_speed_kmh=vehicle.transit_speed_kmh,
    )
    service: list[tuple[int, int] | None] = []
    for info in infos:
        try:
            service.append(_span_totals(graph, scenario, info.task.span, TravelMode.SERVICE))
        except (EdgeUnavailableError, InvalidSpanError, ValueError):
            service.append(None)

    from_depot = _shortest(graph, scenario, depot_node)
    from_end = [_shortest(graph, scenario, info.end_node) for info in infos]

    arcs: dict[tuple[int, int], tuple[int, int]] = {(0, 0): (0, 0)}
    for index, info in enumerate(infos):
        own = service[index]
        if own is None:
            continue
        trip = from_depot.get(info.start_node)
        if trip is not None:
            arcs[(0, index + 1)] = (trip[1] + own[0], trip[0] + own[1])
        back = from_end[index].get(depot_node)
        if back is not None:
            arcs[(index + 1, 0)] = (back[1], back[0])
        for other, other_info in enumerate(infos):
            if other == index:
                continue
            other_service = service[other]
            if other_service is None:
                continue
            leg = from_end[index].get(other_info.start_node)
            if leg is None:
                continue
            arcs[(index + 1, other + 1)] = (
                leg[1] + other_service[0],
                leg[0] + other_service[1],
            )
    return scenario, arcs


_AdvanceKey = tuple[NodeId, TurnState]


@dataclass(frozen=True, slots=True)
class _AdvanceLabel:
    """Best known label of one ``(node, turn_state)`` during an advance search."""

    duration_us: int
    distance_mm: int
    previous: "_AdvanceKey | None"
    edge: Edge | None


def _legal(
    graph: RoadGraph,
    node: NodeId,
    state: TurnState,
    scenario: Scenario,
) -> tuple[AllowedNext, ...]:
    """Legal continuations, translating strict diagnostics into a typed stop."""
    try:
        return graph.allowed_next(node, state, scenario)
    except UnsupportedRestrictionError as error:
        raise InconclusiveSearchError(
            relation_id=error.relation_id,
            reason=error.reason,
            detail=error.detail,
        ) from error


def _walk_service(
    graph: RoadGraph,
    scenario: Scenario,
    node: NodeId,
    state: TurnState,
    edges: Sequence[Edge],
) -> TurnState | None:
    """Follow ``edges`` from ``(node, state)``; return the end state or ``None``."""
    current = node
    for edge in edges:
        match = next(
            (
                item
                for item in _legal(graph, current, state, scenario)
                if item.edge.key == edge.key
            ),
            None,
        )
        if match is None:
            return None
        state = match.state
        current = match.edge.to_node
    return state


def _reconstruct_edges(
    labels: dict[_AdvanceKey, _AdvanceLabel], final_key: _AdvanceKey
) -> tuple[Edge, ...]:
    """Turn predecessor labels into the traversed edge sequence."""
    edges: list[Edge] = []
    cursor = final_key
    while True:
        label = labels[cursor]
        if label.edge is None:
            break
        edges.append(label.edge)
        if label.previous is None:  # pragma: no cover - internal invariant
            raise AssertionError("advance label has an edge but no predecessor")
        cursor = label.previous
    edges.reverse()
    return tuple(edges)


def _turn_aware_advance(
    graph: RoadGraph,
    scenario: Scenario,
    start_node: NodeId,
    start_state: TurnState,
    target_node: NodeId,
    service_edges: Sequence[Edge],
    *,
    limits: SolveLimits = SolveLimits(),
) -> tuple[tuple[Edge, ...], TurnState] | None:
    """Shortest transit to ``target_node`` that can then serve ``service_edges``.

    Unlike a plain open search, the arrival is only accepted when the turn from
    the final transit edge onto the whole service chain is legal. This is what
    lets a via-way or no-turn restriction force a different approach instead of
    rejecting an otherwise good HGS route at the transit/service seam.
    """
    start_key: _AdvanceKey = (start_node, start_state)
    labels: dict[_AdvanceKey, _AdvanceLabel] = {
        start_key: _AdvanceLabel(0, 0, None, None),
    }
    if len(labels) > limits.max_states:
        raise StateLimitExceeded(limit=limits.max_states)
    heap: list[tuple[int, int, int, _AdvanceKey]] = []
    sequence = count()
    heapq.heappush(heap, (0, 0, next(sequence), start_key))

    while heap:
        duration_us, distance_mm, _, key = heapq.heappop(heap)
        label = labels.get(key)
        if label is None or (label.duration_us, label.distance_mm) != (
            duration_us,
            distance_mm,
        ):
            continue
        node, state = key
        if node == target_node:
            end_state = _walk_service(graph, scenario, node, state, service_edges)
            if end_state is not None:
                return _reconstruct_edges(labels, key), end_state
        for item in _legal(graph, node, state, scenario):
            try:
                cost = graph.edge_cost(item.edge.key, TravelMode.TRANSIT, scenario)
            except EdgeUnavailableError:
                continue
            step_mm = quantize_mm(cost.distance_m)
            step_us = quantize_us(cost.duration_s)
            next_key: _AdvanceKey = (item.edge.to_node, item.state)
            next_duration = duration_us + step_us
            next_distance = distance_mm + step_mm
            existing = labels.get(next_key)
            if existing is not None and (
                existing.duration_us,
                existing.distance_mm,
            ) <= (next_duration, next_distance):
                continue
            labels[next_key] = _AdvanceLabel(
                next_duration, next_distance, key, item.edge
            )
            heapq.heappush(
                heap, (next_duration, next_distance, next(sequence), next_key)
            )
            if len(labels) > limits.max_states:
                raise StateLimitExceeded(limit=limits.max_states)

    return None


def _seam_block_relation(
    graph: RoadGraph,
    scenario: Scenario,
    start_node: NodeId,
    start_state: TurnState,
    target_node: NodeId,
    service_edges: Sequence[Edge],
) -> int | None:
    """Relation that forbids the final turn onto ``service_edges``, if any.

    A seam can fail either because the task start is unreachable (no relation to
    report) or because the approach exists but the last turn onto the service
    span is forbidden. In the latter case this returns the blocking relation id
    so the ``no_plan`` message can name it.
    """
    if not service_edges:
        return None
    probe = _turn_aware_advance(
        graph, scenario, start_node, start_state, target_node, ()
    )
    if probe is None:
        return None
    _, arrival_state = probe
    first = service_edges[0]
    allowed = _legal(graph, target_node, arrival_state, scenario)
    if any(item.edge.key == first.key for item in allowed):
        return None
    return graph.blocking_relation(target_node, arrival_state, first.key)


def span_round_trip_reachable(
    graph: RoadGraph,
    scenario: Scenario,
    depot_node: NodeId,
    span_ref: SpanRef,
    *,
    limits: SolveLimits = SolveLimits(),
) -> bool:
    """Whether ``span_ref`` can be entered from the depot and left back to it.

    This is a cheap pre-flight used to pick the legal direction of a two-way
    street before planning. It is not a routing proof for the whole cluster:
    the final plan is still expanded and validated step by step.
    """
    try:
        span = graph.resolve_span(
            span_ref.way_id, span_ref.from_vertex, span_ref.to_vertex
        )
    except (InvalidSpanError, ValueError):
        return False
    approach = _turn_aware_advance(
        graph,
        scenario,
        depot_node,
        TurnState(),
        span.from_node,
        span.edges,
        limits=limits,
    )
    if approach is None:
        return False
    _, end_state = approach
    return (
        _turn_aware_advance(
            graph,
            scenario,
            span.to_node,
            end_state,
            depot_node,
            (),
            limits=limits,
        )
        is not None
    )


def _expand_route(
    graph: RoadGraph,
    scenario: Scenario,
    vehicle: FleetVehicle,
    depot_node: NodeId,
    infos: tuple[_TaskInfo, ...],
    task_indices: Sequence[int],
) -> tuple[VehiclePlan | None, str, tuple[int, int] | None]:
    """Expand one HGS route into road edges, validate it and recompute costs.

    The whole route is advanced with one continuous turn state, so every
    transit/service seam is checked by the same engine that validates the final
    path. A seam that a via-way restriction blocks is retried with a legally
    different approach instead of invalidating the route outright.
    """
    segments: list[tuple[TravelMode, SpanRef, str | None]] = []
    task_ids: list[str] = []
    current_node = depot_node
    state = TurnState()

    def edge_ref(edge: Edge) -> SpanRef:
        key = edge.key
        return SpanRef(key.way_id, key.from_vertex, key.to_vertex)

    for position, index in enumerate(task_indices):
        info = infos[index]
        span = graph.resolve_span(
            info.task.span.way_id,
            info.task.span.from_vertex,
            info.task.span.to_vertex,
        )
        advance = _turn_aware_advance(
            graph, scenario, current_node, state, info.start_node, span.edges
        )
        if advance is None:
            if position == 0:
                arc = (0, index + 1)
                where = "the depot"
            else:
                arc = (task_indices[position - 1] + 1, index + 1)
                where = "the previous task"
            relation = _seam_block_relation(
                graph, scenario, current_node, state, info.start_node, span.edges
            )
            suffix = "" if relation is None else f" (relation {relation})"
            return (
                None,
                f"candidate trip is not drivable: no route from {where} "
                f"to task {info.task.task_id!r}{suffix}",
                arc,
            )
        transit_edges, state = advance
        segments.extend(
            (TravelMode.TRANSIT, edge_ref(edge), None) for edge in transit_edges
        )
        segments.append((TravelMode.SERVICE, info.task.span, info.task.task_id))
        task_ids.append(info.task.task_id)
        current_node = info.end_node

    advance = _turn_aware_advance(
        graph, scenario, current_node, state, depot_node, ()
    )
    if advance is None:
        return (
            None,
            "no road returns the vehicle to the depot",
            (task_indices[-1] + 1, 0),
        )
    transit_edges, state = advance
    segments.extend(
        (TravelMode.TRANSIT, edge_ref(edge), None) for edge in transit_edges
    )
    if not segments:
        return None, "the candidate route is empty", None

    refs = [ref for _, ref, _ in segments]
    try:
        flat = graph.validate_path(refs, scenario)
    except PathValidationError as error:  # pragma: no cover - advance proves it legal
        suffix = "" if error.relation_id is None else f" (relation {error.relation_id})"
        return None, f"candidate trip is not drivable: {error}{suffix}", None
    if not flat:
        return None, "the candidate route resolves to no road edges", None
    if flat[0].from_node != depot_node or flat[-1].to_node != depot_node:
        return None, "the candidate route does not start and end at the depot", None

    steps: list[VehiclePlanStep] = []
    distance_mm = 0
    duration_us = 0
    for mode, ref, task_id in segments:
        try:
            step_mm, step_us = _span_totals(graph, scenario, ref, mode)
        except EdgeUnavailableError as error:
            return None, f"candidate step {tuple(ref)!r} has no cost: {error}", None
        steps.append(VehiclePlanStep(mode, ref, task_id, step_mm, step_us))
        distance_mm += step_mm
        duration_us += step_us

    return (
        VehiclePlan(
            vehicle_id=vehicle.id,
            task_ids=tuple(task_ids),
            steps=tuple(steps),
            distance_mm=distance_mm,
            duration_us=duration_us,
        ),
        "",
        None,
    )


def plan_fleet(
    graph: RoadGraph,
    vehicles: Sequence[FleetVehicle],
    depot: VertexRef,
    tasks: Sequence[Task],
    *,
    budget: HgsBudget | None = None,
    seed: int = 0,
) -> FleetPlan:
    """Plan ``tasks`` between ``vehicles`` minimising the fleet makespan.

    The returned plan is always fully re-validated on ``graph``. If HGS cannot
    produce such a plan within ``budget`` the result is an explicit ``no_plan``
    with a readable ``message``; search errors of the graph itself
    (``InconclusiveSearchError``, ``StateLimitExceeded``) are never swallowed.
    """
    if not isinstance(graph, RoadGraph):
        raise InvalidSolverInputError(f"graph must be a RoadGraph, got {graph!r}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise InvalidSolverInputError(f"seed must be an integer, got {seed!r}")
    active_budget = HgsBudget() if budget is None else budget
    if not isinstance(active_budget, HgsBudget):
        raise InvalidSolverInputError(f"budget must be an HgsBudget, got {budget!r}")

    task_list = tuple(tasks)
    seen: set[str] = set()
    for task in task_list:
        if not isinstance(task, Task):
            raise InvalidSolverInputError(f"tasks must be Task instances, got {task!r}")
        if task.task_id in seen:
            raise InvalidSolverInputError(f"duplicate task id {task.task_id!r}")
        seen.add(task.task_id)

    vehicle_list = tuple(vehicles)
    for vehicle in vehicle_list:
        if not isinstance(vehicle, FleetVehicle):
            raise InvalidSolverInputError(
                f"vehicles must be FleetVehicle instances, got {vehicle!r}"
            )
        if vehicle.service_speed_kmh is None:
            raise InvalidSolverInputError(
                f"vehicle {vehicle.id!r} has no service speed and cannot clean roads"
            )

    depot_node = _resolve_depot(graph, depot)
    infos = _task_infos(graph, task_list)

    Model, pyvrp_version = _require_pyvrp()

    if not infos:
        return FleetPlan(
            status=FleetPlanStatus.COMPLETE,
            vehicles=(),
            makespan_us=0,
            seed=seed,
            budget=active_budget,
            message=None,
            pyvrp_version=pyvrp_version,
        )
    if not vehicle_list:
        raise InvalidSolverInputError("at least one vehicle is required to serve the tasks")

    scenarios: list[Scenario] = []
    matrices: list[dict[tuple[int, int], tuple[int, int]]] = []
    for vehicle in vehicle_list:
        scenario, arcs = _vehicle_arcs(graph, vehicle, depot_node, infos)
        scenarios.append(scenario)
        matrices.append(arcs)

    task_count = len(infos)
    for index, info in enumerate(infos):
        if not any(
            (0, index + 1) in arcs and (index + 1, 0) in arcs for arcs in matrices
        ):
            return FleetPlan(
                status=FleetPlanStatus.NO_PLAN,
                vehicles=(),
                makespan_us=None,
                seed=seed,
                budget=active_budget,
                message=(
                    f"task {info.task.task_id!r} cannot be reached from and returned "
                    "to the depot by any vehicle"
                ),
                pyvrp_version=pyvrp_version,
            )

    durations = [
        duration for arcs in matrices for (a, b), (_, duration) in arcs.items() if a != b
    ]
    if not durations:  # pragma: no cover - every task already proved reachable
        return FleetPlan(
            status=FleetPlanStatus.NO_PLAN,
            vehicles=(),
            makespan_us=None,
            seed=seed,
            budget=active_budget,
            message="no vehicle can traverse the requested tasks",
            pyvrp_version=pyvrp_version,
        )

    max_arc = max(durations)
    lower = 0
    for index in range(task_count):
        options = [
            arcs[(0, index + 1)][1] + arcs[(index + 1, 0)][1]
            for arcs in matrices
            if (0, index + 1) in arcs and (index + 1, 0) in arcs
        ]
        lower = max(lower, min(options))
    upper = (task_count + 1) * max_arc

    if lower > upper:  # pragma: no cover - lower bound never exceeds the upper bound
        return FleetPlan(
            status=FleetPlanStatus.NO_PLAN,
            vehicles=(),
            makespan_us=None,
            seed=seed,
            budget=active_budget,
            message="the tasks cannot be covered within the search bounds",
            pyvrp_version=pyvrp_version,
        )

    def probe(
        cap: int, forbidden: set[tuple[int, int]]
    ) -> tuple[tuple[VehiclePlan, ...] | None, str, tuple[int, int] | None]:
        model = Model()
        depot_location = model.add_depot(0.0, 0.0, name="depot")
        client_locations = [
            model.add_client(float(index + 1), 0.0, name=info.task.task_id)
            for index, info in enumerate(infos)
        ]
        locations = [depot_location, *client_locations]
        for vehicle_index, vehicle in enumerate(vehicle_list):
            profile = model.add_profile(name=vehicle.id)
            for (source, target), (distance_mm, duration_us) in matrices[
                vehicle_index
            ].items():
                if (source, target) in forbidden:
                    continue
                model.add_edge(
                    locations[source],
                    locations[target],
                    distance=distance_mm,
                    duration=duration_us,
                    profile=profile,
                )
            model.add_vehicle_type(
                num_available=1,
                profile=profile,
                unit_distance_cost=0,
                unit_duration_cost=1,
                shift_duration=cap,
                name=vehicle.id,
            )
        result = model.solve(
            stop=active_budget.stop(),
            seed=seed,
            collect_stats=False,
            display=False,
        )
        if not result.is_feasible():
            return None, "HGS found no feasible plan within the configured budget", None
        solution = result.best
        if not solution.is_complete():
            return None, "HGS did not cover every task within the configured budget", None

        assigned: list[int] = []
        routes: list[tuple[int, list[int]]] = []
        for route in solution.routes():
            if route.start_depot() != 0 or route.end_depot() != 0:
                return None, "an HGS route does not start and end at the depot", None
            visits = [visit - 1 for visit in route.visits()]
            if any(visit < 0 or visit >= task_count for visit in visits):
                return None, "an HGS route references an unknown task", None
            assigned.extend(visits)
            routes.append((route.vehicle_type(), visits))
        if sorted(assigned) != list(range(task_count)):
            return None, "the HGS plan does not cover every task exactly once", None

        plans: list[VehiclePlan] = []
        for vehicle_index, visits in routes:
            if not 0 <= vehicle_index < len(vehicle_list):
                return None, "an HGS route references an unknown vehicle", None
            expanded, reason, blocked = _expand_route(
                graph,
                scenarios[vehicle_index],
                vehicle_list[vehicle_index],
                depot_node,
                infos,
                visits,
            )
            if expanded is None:
                return None, reason, blocked
            plans.append(expanded)
        return tuple(plans), "", None

    best_plans: tuple[VehiclePlan, ...] | None = None
    best_makespan: int | None = None
    last_reason = "HGS found no verified plan within the configured budget"
    block_reason: str | None = None
    forbidden: set[tuple[int, int]] = set()
    retries = 0
    low, high = lower, upper
    while low <= high:
        cap = (low + high) // 2
        plans, reason, blocked = probe(cap, forbidden)
        if plans is None:
            if blocked is not None:
                # A turn restriction made this seam undrivable; remember why so
                # an unavoidable block reports the relation, not a generic miss.
                block_reason = reason
            if (
                blocked is not None
                and blocked not in forbidden
                and len(forbidden) < _MAX_FORBIDDEN_ARCS
                and retries < _MAX_RETRIES_PER_CAP
            ):
                # The turn engine proved this seam undrivable; make HGS avoid it.
                forbidden.add(blocked)
                retries += 1
                continue
            last_reason = reason
            low = cap + 1
            retries = 0
            continue
        makespan = max((plan.duration_us for plan in plans), default=0)
        if best_makespan is None or makespan < best_makespan:
            best_plans = plans
            best_makespan = makespan
        high = cap - 1
        retries = 0

    if best_plans is None or best_makespan is None:
        return FleetPlan(
            status=FleetPlanStatus.NO_PLAN,
            vehicles=(),
            makespan_us=None,
            seed=seed,
            budget=active_budget,
            message=block_reason or last_reason,
            pyvrp_version=pyvrp_version,
        )
    return FleetPlan(
        status=FleetPlanStatus.COMPLETE,
        vehicles=best_plans,
        makespan_us=best_makespan,
        seed=seed,
        budget=active_budget,
        message=None,
        pyvrp_version=pyvrp_version,
    )
