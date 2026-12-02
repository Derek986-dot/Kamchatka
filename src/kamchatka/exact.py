"""Exact benchmark solver for one snow-cleaning vehicle.

The solver reuses the road graph and its turn engine; it never re-parses OSM
data and never re-implements restrictions. It searches the state space
``(node, turn_state, completed_task_mask)`` with Dijkstra's algorithm.

Why the state is sufficient
---------------------------
``TurnState`` contains the incoming edge and the progress of every active
via-way restriction, so it captures all history that can change which
continuations are legal. ``completed_task_mask`` records exactly which
mandatory passes were already serviced. The node plus those two values
therefore determine every legal successor. All edge increments are
non-negative and are quantized once per atomic transition, so lexicographic
Dijkstra can safely stop when a state is *popped*, not when it is first
discovered.

Objective (lexicographic, per the benchmark)
--------------------------------------------
1. minimize transit metres;
2. then minimize total service + transit duration.

Service distance is constant for a fixed task set, so it is reported in the
totals but does not take part in the comparison.

Quantization rule
-----------------
Non-negative values are rounded half up once per atomic transition::

    distance_mm = floor(distance_m * 1000 + 0.5)
    duration_us = floor(duration_s * 1_000_000 + 0.5)

Steps, totals and the reported cost are sums of those integers. They are only
converted to metres and seconds when a run document is built.
"""

from __future__ import annotations

import heapq
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import count
from math import floor, isfinite
from types import MappingProxyType
from typing import Final

from .errors import (
    DuplicateTaskError,
    EdgeUnavailableError,
    InconclusiveSearchError,
    InvalidDepotError,
    InvalidSolverInputError,
    InvalidSpanError,
    InvalidTaskError,
    PathValidationError,
    SolutionVerificationError,
    StateLimitExceeded,
    TaskLimitExceeded,
    UnknownWayError,
    UnsupportedRestrictionError,
)
from .graph import RoadGraph
from .model import Edge, EdgeKey, NodeId, SpanRef, TravelMode, VertexRef
from .scenario import EdgeCost, EdgeOverride, Scenario
from .turns import AllowedNext, TurnState

__all__ = [
    "ExactResult",
    "NoRouteBinding",
    "OpenRoute",
    "SearchStats",
    "SolutionStep",
    "SolveLimits",
    "SolveStatus",
    "Task",
    "Totals",
    "TripCost",
    "UnservedReason",
    "UnservedTask",
    "quantize_mm",
    "quantize_us",
    "solve_exact",
    "solve_open_route",
    "verify_no_route",
    "verify_no_route_binding",
    "verify_solution",
]

DEFAULT_MAX_TASKS: Final = 10
DEFAULT_MAX_STATES: Final = 100_000


def quantize_mm(distance_m: float) -> int:
    """Round a non-negative distance to integer millimetres, half up."""
    if isinstance(distance_m, bool) or not isfinite(distance_m) or distance_m < 0:
        raise InvalidSolverInputError(
            f"distance must be finite and non-negative, got {distance_m!r}"
        )
    return floor(distance_m * 1000 + 0.5)


def quantize_us(duration_s: float) -> int:
    """Round a non-negative duration to integer microseconds, half up."""
    if isinstance(duration_s, bool) or not isfinite(duration_s) or duration_s < 0:
        raise InvalidSolverInputError(
            f"duration must be finite and non-negative, got {duration_s!r}"
        )
    return floor(duration_s * 1_000_000 + 0.5)


class SolveStatus(StrEnum):
    """Outcome of an exact search."""

    COMPLETE = "complete"
    NO_ROUTE = "no_route"


class UnservedReason(StrEnum):
    """Why a task is missing from the accepted trip."""

    UNREACHABLE = "unreachable"
    SHIFT_LIMIT = "shift_limit"
    NOT_PLANNED = "not_planned"


@dataclass(frozen=True, slots=True)
class Task:
    """One mandatory directed pass with a unique identifier."""

    task_id: str
    span: SpanRef
    priority: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or not self.task_id:
            raise InvalidSolverInputError("task_id must be a non-empty string")
        if (
            isinstance(self.priority, bool)
            or not isinstance(self.priority, int)
            or self.priority < 1
        ):
            raise InvalidSolverInputError("priority must be an integer >= 1")
        try:
            span = self.span if isinstance(self.span, SpanRef) else SpanRef(*self.span)
        except (TypeError, ValueError) as error:
            raise InvalidSolverInputError(f"invalid span {self.span!r}") from error
        object.__setattr__(self, "span", span)


@dataclass(frozen=True, slots=True)
class SolveLimits:
    """Configurable guards for the exact search.

    The values are hard limits, not heuristics: exceeding one raises an error
    instead of silently returning an approximate trip.
    """

    max_tasks: int = DEFAULT_MAX_TASKS
    max_states: int = DEFAULT_MAX_STATES

    def __post_init__(self) -> None:
        for name, value, minimum in (
            ("max_tasks", self.max_tasks, 0),
            ("max_states", self.max_states, 0),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < minimum
            ):
                raise InvalidSolverInputError(
                    f"{name} must be an integer >= {minimum}, got {value!r}"
                )


@dataclass(frozen=True, slots=True, order=True)
class TripCost:
    """Lexicographic objective: transit millimetres, then total microseconds."""

    transit_mm: int
    duration_us: int

    @property
    def transit_m(self) -> float:
        return self.transit_mm / 1000.0

    @property
    def duration_s(self) -> float:
        return self.duration_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class Totals:
    """Integer sums of the accepted trip, in millimetres and microseconds."""

    service_distance_mm: int = 0
    transit_distance_mm: int = 0
    service_duration_us: int = 0
    transit_duration_us: int = 0

    @property
    def service_distance_m(self) -> float:
        return self.service_distance_mm / 1000.0

    @property
    def transit_distance_m(self) -> float:
        return self.transit_distance_mm / 1000.0

    @property
    def service_duration_s(self) -> float:
        return self.service_duration_us / 1_000_000.0

    @property
    def transit_duration_s(self) -> float:
        return self.transit_duration_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class SolutionStep:
    """One published step: a full service span or one atomic transit edge."""

    mode: TravelMode
    task_id: str | None
    ref: SpanRef
    distance_mm: int
    duration_us: int

    @property
    def distance_m(self) -> float:
        return self.distance_mm / 1000.0

    @property
    def duration_s(self) -> float:
        return self.duration_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class UnservedTask:
    """A task that is not part of the accepted trip."""

    task_id: str
    reason: UnservedReason


@dataclass(frozen=True, slots=True)
class SearchStats:
    """Search effort, useful for reports and limit checks."""

    expanded_states: int
    discovered_states: int
    task_count: int


@dataclass(frozen=True, slots=True)
class NoRouteBinding:
    """Immutable snapshot of the inputs that produced a ``no_route`` result.

    The edge table is kept by identity: only the very same ``graph.edges``
    object proves that the result was computed against this graph's geometry.
    Everything else is stored by value so a later mutation of the caller's
    containers cannot change the recorded inputs.
    """

    edges: Mapping[EdgeKey, Edge]
    strict_restrictions: bool
    service_speed_kmh: float
    transit_speed_kmh: float
    overrides: Mapping[EdgeKey, EdgeOverride]
    depot: VertexRef
    tasks: frozenset[Task]
    limits: SolveLimits


@dataclass(frozen=True, slots=True)
class ExactResult:
    """A complete optimum or a proven ``no_route`` outcome.

    ``limits`` records the exact search budget actually used. ``None`` means
    the budget is unknown, e.g. for a hand-built result; callers must not fill
    in the current defaults.
    """

    status: SolveStatus
    steps: tuple[SolutionStep, ...]
    unserved: tuple[UnservedTask, ...]
    totals: Totals
    cost: TripCost | None
    stats: SearchStats
    strict_restrictions: bool
    no_route_binding: NoRouteBinding | None = None
    limits: SolveLimits | None = None


@dataclass(frozen=True, slots=True)
class _TaskPlan:
    index: int
    task_id: str
    ref: SpanRef
    keys: tuple[EdgeKey, ...]
    start_node: NodeId
    end_node: NodeId
    service_distance_mm: int
    service_duration_us: int
    provably_unreachable: bool


@dataclass(frozen=True, slots=True)
class _TransitAction:
    key: EdgeKey
    distance_mm: int
    duration_us: int


@dataclass(frozen=True, slots=True)
class _ServiceAction:
    index: int


_StateKey = tuple[NodeId, TurnState, int]
_Action = _TransitAction | _ServiceAction


@dataclass(frozen=True, slots=True)
class _Label:
    transit_mm: int
    duration_us: int
    previous: _StateKey | None
    action: _Action | None


def _allowed(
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


def _walk_keys(
    graph: RoadGraph,
    scenario: Scenario,
    keys: Sequence[EdgeKey],
    state: TurnState,
    start_node: NodeId,
) -> tuple[bool, TurnState]:
    """Try to follow ``keys`` from ``state`` at ``start_node``.

    The returned state is the state after the last edge. No history is reset
    between edges; a failure simply means this exact chain is not legal from
    the supplied approach.
    """
    current = start_node
    for key in keys:
        match = next(
            (item for item in _allowed(graph, current, state, scenario) if item.edge.key == key),
            None,
        )
        if match is None:
            return False, state
        state = match.state
        current = match.edge.to_node
    return True, state


def _edge_totals(
    graph: RoadGraph,
    scenario: Scenario,
    keys: Sequence[EdgeKey],
    mode: TravelMode,
) -> tuple[int, int]:
    """Quantized distance and duration of a legal atomic chain."""
    distance_mm = 0
    duration_us = 0
    for key in keys:
        cost: EdgeCost = graph.edge_cost(key, mode, scenario)
        distance_mm += quantize_mm(cost.distance_m)
        duration_us += quantize_us(cost.duration_s)
    return distance_mm, duration_us


def _resolve_depot(graph: RoadGraph, depot: VertexRef) -> NodeId:
    """Turn a vertex reference into its network node or raise a typed error."""
    try:
        ref = depot if isinstance(depot, VertexRef) else VertexRef(*depot)
    except (TypeError, ValueError) as error:
        raise InvalidDepotError(f"invalid depot {depot!r}", depot=depot) from error
    if (
        isinstance(ref.way_id, bool)
        or not isinstance(ref.way_id, int)
        or isinstance(ref.vertex_index, bool)
        or not isinstance(ref.vertex_index, int)
    ):
        raise InvalidDepotError(f"depot {ref!r} must use integer fields", depot=ref)
    try:
        way = graph.get_way(ref.way_id)
    except UnknownWayError as error:
        raise InvalidDepotError(
            f"depot way {ref.way_id!r} is not present in the graph", depot=ref
        ) from error
    if not 0 <= ref.vertex_index < way.vertex_count:
        raise InvalidDepotError(
            f"depot vertex {ref.vertex_index!r} is outside way {ref.way_id!r}",
            depot=ref,
        )
    return way.node_id(ref.vertex_index)


def _plan_task(
    graph: RoadGraph,
    scenario: Scenario,
    index: int,
    task: Task,
) -> _TaskPlan:
    """Resolve one task and prove the cheap individual-unreachable cases."""
    ref = task.span
    try:
        span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
    except InvalidSpanError as error:
        raise InvalidTaskError(
            f"task {task.task_id!r}: {error}", task_id=task.task_id, span=ref
        ) from error
    except ValueError as error:
        raise InvalidTaskError(
            f"task {task.task_id!r}: {error}", task_id=task.task_id, span=ref
        ) from error

    keys = span.keys()
    service_distance_mm = 0
    service_duration_us = 0
    provably_unreachable = False
    for key in keys:
        try:
            cost = graph.edge_cost(key, TravelMode.SERVICE, scenario)
        except EdgeUnavailableError:
            provably_unreachable = True
            break
        service_distance_mm += quantize_mm(cost.distance_m)
        service_duration_us += quantize_us(cost.duration_s)

    if not provably_unreachable:
        walked, _ = _walk_keys(graph, scenario, keys, TurnState(), span.from_node)
        provably_unreachable = not walked

    return _TaskPlan(
        index=index,
        task_id=task.task_id,
        ref=ref,
        keys=keys,
        start_node=span.from_node,
        end_node=span.to_node,
        service_distance_mm=service_distance_mm,
        service_duration_us=service_duration_us,
        provably_unreachable=provably_unreachable,
    )


def _edges_match(graph: RoadGraph, scenario: Scenario) -> bool:
    """Whether ``scenario`` was built from this exact graph edge table.

    ``Scenario`` excludes ``edges`` from equality, so two scenarios with the
    same speeds can compare equal while pointing at different geometry. Only
    identity proves that the graph and the scenario agree on edge lengths.
    """
    return getattr(scenario, "edges", None) is graph.edges


def _validate_speeds(scenario: Scenario) -> None:
    """The benchmark requires both static scenario speeds to be present."""
    for name, value in (
        ("service_speed_kmh", scenario.service_speed_kmh),
        ("transit_speed_kmh", scenario.transit_speed_kmh),
    ):
        if value is None or not isfinite(value) or value <= 0:
            raise InvalidSolverInputError(
                f"{name} must be finite and positive, got {value!r}"
            )


def _relax(
    labels: dict[_StateKey, _Label],
    heap: list[tuple[int, int, int, _StateKey]],
    sequence: count,
    key: _StateKey,
    transit_mm: int,
    duration_us: int,
    previous: _StateKey,
    action: _Action,
    max_states: int,
) -> None:
    """Keep the lexicographically best label for ``key`` and queue it."""
    existing = labels.get(key)
    if existing is not None and (
        existing.transit_mm,
        existing.duration_us,
    ) <= (transit_mm, duration_us):
        return
    labels[key] = _Label(transit_mm, duration_us, previous, action)
    heapq.heappush(heap, (transit_mm, duration_us, next(sequence), key))
    if len(labels) > max_states:
        raise StateLimitExceeded(limit=max_states)


def _no_route_binding(
    graph: RoadGraph,
    scenario: Scenario,
    depot: VertexRef,
    task_list: tuple[Task, ...],
    limits: SolveLimits,
) -> NoRouteBinding:
    """Snapshot the inputs of a ``no_route`` search.

    ``Scenario`` excludes ``edges`` from equality, so the binding keeps the
    graph's own edge table by identity instead of copying it.
    """
    service_speed = scenario.service_speed_kmh
    transit_speed = scenario.transit_speed_kmh
    if service_speed is None or transit_speed is None:  # pragma: no cover
        raise InvalidSolverInputError(
            "scenario must define both service_speed_kmh and transit_speed_kmh"
        )
    normalized_depot = depot if isinstance(depot, VertexRef) else VertexRef(*depot)
    return NoRouteBinding(
        edges=graph.edges,
        strict_restrictions=graph.strict_restrictions,
        service_speed_kmh=service_speed,
        transit_speed_kmh=transit_speed,
        overrides=MappingProxyType(dict(scenario.overrides)),
        depot=normalized_depot,
        tasks=frozenset(task_list),
        limits=limits,
    )


def _build_complete(
    plans: tuple[_TaskPlan, ...],
    labels: dict[_StateKey, _Label],
    final_key: _StateKey,
    expanded: int,
    strict: bool,
    limits: SolveLimits,
) -> ExactResult:
    """Turn predecessor actions into published steps and integer totals."""
    actions: list[_Action] = []
    cursor = final_key
    while True:
        label = labels[cursor]
        if label.action is None:
            break
        actions.append(label.action)
        if label.previous is None:  # pragma: no cover - internal invariant
            raise SolutionVerificationError(
                "search label has an action but no predecessor", check="reconstruct"
            )
        cursor = label.previous
    actions.reverse()

    steps: list[SolutionStep] = []
    service_mm = 0
    service_us = 0
    transit_mm = 0
    transit_us = 0
    for action in actions:
        if isinstance(action, _TransitAction):
            steps.append(
                SolutionStep(
                    mode=TravelMode.TRANSIT,
                    task_id=None,
                    ref=SpanRef(
                        action.key.way_id,
                        action.key.from_vertex,
                        action.key.to_vertex,
                    ),
                    distance_mm=action.distance_mm,
                    duration_us=action.duration_us,
                )
            )
            transit_mm += action.distance_mm
            transit_us += action.duration_us
        else:
            plan = plans[action.index]
            steps.append(
                SolutionStep(
                    mode=TravelMode.SERVICE,
                    task_id=plan.task_id,
                    ref=plan.ref,
                    distance_mm=plan.service_distance_mm,
                    duration_us=plan.service_duration_us,
                )
            )
            service_mm += plan.service_distance_mm
            service_us += plan.service_duration_us

    totals = Totals(service_mm, transit_mm, service_us, transit_us)
    cost = TripCost(transit_mm, service_us + transit_us)
    final = labels[final_key]
    if cost != TripCost(final.transit_mm, final.duration_us):  # pragma: no cover
        raise SolutionVerificationError(
            "reconstructed totals disagree with the search label", check="cost"
        )
    stats = SearchStats(expanded, len(labels), len(plans))
    return ExactResult(
        status=SolveStatus.COMPLETE,
        steps=tuple(steps),
        unserved=(),
        totals=totals,
        cost=cost,
        stats=stats,
        strict_restrictions=strict,
        limits=limits,
    )


def solve_exact(
    graph: RoadGraph,
    scenario: Scenario,
    depot: VertexRef,
    tasks: Sequence[Task],
    *,
    limits: SolveLimits = SolveLimits(),
) -> ExactResult:
    """Return the lexicographic optimum for one vehicle or a proven ``no_route``.

    ``StateLimitExceeded`` and ``InconclusiveSearchError`` are deliberately
    not translated into ``no_route``: neither proves that the tasks are
    unreachable.
    """
    if not isinstance(limits, SolveLimits):
        raise InvalidSolverInputError(f"limits must be SolveLimits, got {limits!r}")
    if not _edges_match(graph, scenario):
        raise InvalidSolverInputError(
            "graph and scenario are incompatible: scenario.edges is not graph.edges"
        )
    _validate_speeds(scenario)
    depot_node = _resolve_depot(graph, depot)

    task_list = tuple(tasks)
    for task in task_list:
        if not isinstance(task, Task):
            raise InvalidSolverInputError(
                f"tasks must contain Task values, got {task!r}"
            )
    if len(task_list) > limits.max_tasks:
        raise TaskLimitExceeded(limit=limits.max_tasks, count=len(task_list))

    seen: set[str] = set()
    for task in task_list:
        if task.task_id in seen:
            raise DuplicateTaskError(task.task_id)
        seen.add(task.task_id)

    if not task_list:
        return ExactResult(
            status=SolveStatus.COMPLETE,
            steps=(),
            unserved=(),
            totals=Totals(),
            cost=TripCost(0, 0),
            stats=SearchStats(0, 0, 0),
            strict_restrictions=graph.strict_restrictions,
            limits=limits,
        )

    plans = tuple(
        _plan_task(graph, scenario, index, task)
        for index, task in enumerate(task_list)
    )
    if any(plan.provably_unreachable for plan in plans):
        unserved = tuple(
            UnservedTask(
                task_id=plan.task_id,
                reason=(
                    UnservedReason.UNREACHABLE
                    if plan.provably_unreachable
                    else UnservedReason.NOT_PLANNED
                ),
            )
            for plan in plans
        )
        return ExactResult(
            status=SolveStatus.NO_ROUTE,
            steps=(),
            unserved=unserved,
            totals=Totals(),
            cost=None,
            stats=SearchStats(0, 0, len(plans)),
            strict_restrictions=graph.strict_restrictions,
            no_route_binding=_no_route_binding(
                graph, scenario, depot, task_list, limits
            ),
            limits=limits,
        )

    full_mask = (1 << len(plans)) - 1
    start_key: _StateKey = (depot_node, TurnState(), 0)
    labels: dict[_StateKey, _Label] = {
        start_key: _Label(0, 0, None, None),
    }
    if len(labels) > limits.max_states:
        raise StateLimitExceeded(limit=limits.max_states)

    heap: list[tuple[int, int, int, _StateKey]] = []
    sequence = count()
    heapq.heappush(heap, (0, 0, next(sequence), start_key))
    expanded = 0

    while heap:
        transit_mm, duration_us, _, key = heapq.heappop(heap)
        label = labels.get(key)
        if label is None or (label.transit_mm, label.duration_us) != (
            transit_mm,
            duration_us,
        ):
            continue
        expanded += 1
        node, state, mask = key

        if node == depot_node and mask == full_mask:
            return _build_complete(
                plans, labels, key, expanded, graph.strict_restrictions, limits
            )

        for item in _allowed(graph, node, state, scenario):
            cost = graph.edge_cost(item.edge.key, TravelMode.TRANSIT, scenario)
            step_mm = quantize_mm(cost.distance_m)
            step_us = quantize_us(cost.duration_s)
            _relax(
                labels,
                heap,
                sequence,
                (item.edge.to_node, item.state, mask),
                transit_mm + step_mm,
                duration_us + step_us,
                key,
                _TransitAction(item.edge.key, step_mm, step_us),
                limits.max_states,
            )

        for plan in plans:
            bit = 1 << plan.index
            if mask & bit or plan.start_node != node:
                continue
            walked, end_state = _walk_keys(
                graph, scenario, plan.keys, state, node
            )
            if not walked:
                continue
            _relax(
                labels,
                heap,
                sequence,
                (plan.end_node, end_state, mask | bit),
                transit_mm,
                duration_us + plan.service_duration_us,
                key,
                _ServiceAction(plan.index),
                limits.max_states,
            )

    unserved = tuple(
        UnservedTask(task_id=plan.task_id, reason=UnservedReason.NOT_PLANNED)
        for plan in plans
    )
    return ExactResult(
        status=SolveStatus.NO_ROUTE,
        steps=(),
        unserved=unserved,
        totals=Totals(),
        cost=None,
        stats=SearchStats(expanded, len(labels), len(plans)),
        strict_restrictions=graph.strict_restrictions,
        no_route_binding=_no_route_binding(graph, scenario, depot, task_list, limits),
        limits=limits,
    )


@dataclass(frozen=True, slots=True)
class OpenRoute:
    """Optimal open route from one vertex to another, without returning.

    ``status`` is ``complete`` when ``finish`` is reachable and ``no_route``
    otherwise. ``steps`` are directed transit steps in travel order: the trip
    starts at ``start`` and stops at ``finish``, so the start node is never
    visited again on purpose. ``distance_mm`` and ``duration_us`` are the
    integer sums of those steps, mirroring :class:`Totals`.
    """

    status: SolveStatus
    steps: tuple[SolutionStep, ...]
    distance_mm: int
    duration_us: int

    @property
    def distance_m(self) -> float:
        return self.distance_mm / 1000.0

    @property
    def duration_s(self) -> float:
        return self.duration_us / 1_000_000.0


_RouteKey = tuple[NodeId, TurnState]


@dataclass(frozen=True, slots=True)
class _RouteLabel:
    """Best known label of one ``(node, turn_state)`` during an open search."""

    duration_us: int
    distance_mm: int
    previous: _RouteKey | None
    edge: EdgeKey | None


def _resolve_vertex(graph: RoadGraph, ref: VertexRef, *, role: str) -> NodeId:
    """Resolve a start/finish vertex reference into its network node."""
    try:
        parsed = ref if isinstance(ref, VertexRef) else VertexRef(*ref)
    except (TypeError, ValueError) as error:
        raise InvalidSolverInputError(f"invalid {role} {ref!r}") from error
    if (
        isinstance(parsed.way_id, bool)
        or not isinstance(parsed.way_id, int)
        or isinstance(parsed.vertex_index, bool)
        or not isinstance(parsed.vertex_index, int)
    ):
        raise InvalidSolverInputError(f"{role} {parsed!r} must use integer fields")
    try:
        way = graph.get_way(parsed.way_id)
    except UnknownWayError as error:
        raise InvalidSolverInputError(
            f"{role} way {parsed.way_id!r} is not present in the graph"
        ) from error
    if not 0 <= parsed.vertex_index < way.vertex_count:
        raise InvalidSolverInputError(
            f"{role} vertex {parsed.vertex_index!r} is outside way {parsed.way_id!r}"
        )
    return way.node_id(parsed.vertex_index)


def _build_open_route(
    graph: RoadGraph,
    scenario: Scenario,
    labels: dict[_RouteKey, _RouteLabel],
    final_key: _RouteKey,
) -> OpenRoute:
    """Turn predecessor edges into published steps and integer totals."""
    keys: list[EdgeKey] = []
    cursor = final_key
    while True:
        label = labels[cursor]
        if label.edge is None:
            break
        keys.append(label.edge)
        if label.previous is None:  # pragma: no cover - internal invariant
            raise SolutionVerificationError(
                "route label has an edge but no predecessor", check="reconstruct"
            )
        cursor = label.previous
    keys.reverse()

    steps: list[SolutionStep] = []
    distance_mm = 0
    duration_us = 0
    for key in keys:
        cost = graph.edge_cost(key, TravelMode.TRANSIT, scenario)
        step_mm = quantize_mm(cost.distance_m)
        step_us = quantize_us(cost.duration_s)
        steps.append(
            SolutionStep(
                mode=TravelMode.TRANSIT,
                task_id=None,
                ref=SpanRef(key.way_id, key.from_vertex, key.to_vertex),
                distance_mm=step_mm,
                duration_us=step_us,
            )
        )
        distance_mm += step_mm
        duration_us += step_us

    final = labels[final_key]
    if (duration_us, distance_mm) != (final.duration_us, final.distance_mm):
        raise SolutionVerificationError(  # pragma: no cover - internal invariant
            "reconstructed route disagrees with the search label", check="cost"
        )
    return OpenRoute(
        status=SolveStatus.COMPLETE,
        steps=tuple(steps),
        distance_mm=distance_mm,
        duration_us=duration_us,
    )


def solve_open_route(
    graph: RoadGraph,
    scenario: Scenario,
    start: VertexRef,
    finish: VertexRef,
    *,
    limits: SolveLimits = SolveLimits(),
) -> OpenRoute:
    """Return the minimum-transit-time route from ``start`` to ``finish``.

    The trip is open: it stops at ``finish`` and never returns to ``start``.
    Every transition reuses :meth:`RoadGraph.allowed_next`, so node and via-way
    turn restrictions, their progress and the start convention are honoured
    exactly as in the cleaning solver.

    ``StateLimitExceeded`` and ``InconclusiveSearchError`` are deliberately not
    translated into ``no_route``: neither proves that ``finish`` is
    unreachable. The objective is lexicographic ``(duration, distance)`` so a
    tie in travel time is broken by fewer metres and stays deterministic.
    """
    if not isinstance(limits, SolveLimits):
        raise InvalidSolverInputError(f"limits must be SolveLimits, got {limits!r}")
    if not _edges_match(graph, scenario):
        raise InvalidSolverInputError(
            "graph and scenario are incompatible: scenario.edges is not graph.edges"
        )
    _validate_speeds(scenario)
    start_node = _resolve_vertex(graph, start, role="start")
    finish_node = _resolve_vertex(graph, finish, role="finish")

    if start_node == finish_node:
        return OpenRoute(
            status=SolveStatus.COMPLETE,
            steps=(),
            distance_mm=0,
            duration_us=0,
        )

    start_key: _RouteKey = (start_node, TurnState())
    labels: dict[_RouteKey, _RouteLabel] = {
        start_key: _RouteLabel(0, 0, None, None),
    }
    if len(labels) > limits.max_states:
        raise StateLimitExceeded(limit=limits.max_states)

    heap: list[tuple[int, int, int, _RouteKey]] = []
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
        if node == finish_node:
            return _build_open_route(graph, scenario, labels, key)

        for item in _allowed(graph, node, state, scenario):
            cost = graph.edge_cost(item.edge.key, TravelMode.TRANSIT, scenario)
            step_mm = quantize_mm(cost.distance_m)
            step_us = quantize_us(cost.duration_s)
            next_key: _RouteKey = (item.edge.to_node, item.state)
            next_duration = duration_us + step_us
            next_distance = distance_mm + step_mm
            existing = labels.get(next_key)
            if existing is not None and (
                existing.duration_us,
                existing.distance_mm,
            ) <= (next_duration, next_distance):
                continue
            labels[next_key] = _RouteLabel(
                next_duration, next_distance, key, item.edge.key
            )
            heapq.heappush(
                heap, (next_duration, next_distance, next(sequence), next_key)
            )
            if len(labels) > limits.max_states:
                raise StateLimitExceeded(limit=limits.max_states)

    return OpenRoute(
        status=SolveStatus.NO_ROUTE,
        steps=(),
        distance_mm=0,
        duration_us=0,
    )


def _span_cost_checked(
    graph: RoadGraph,
    scenario: Scenario,
    ref: SpanRef,
    mode: TravelMode,
) -> tuple[int, int]:
    """Recompute one step from the graph, raising a verifier error on failure."""
    try:
        span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
        return _edge_totals(graph, scenario, span.keys(), mode)
    except (ValueError, EdgeUnavailableError) as error:
        raise SolutionVerificationError(
            f"span {tuple(ref)!r} cannot be costed in {mode.value} mode: {error}",
            check="step_cost",
        ) from error


def _verify_no_route(
    result: ExactResult,
    by_id: dict[str, Task],
) -> None:
    if not by_id:
        raise SolutionVerificationError(
            "no_route must name at least one task", check="status"
        )
    if result.steps:
        raise SolutionVerificationError(
            "no_route must not contain steps", check="no_route_steps"
        )
    if result.cost is not None:
        raise SolutionVerificationError(
            "no_route must not claim a cost", check="no_route_cost"
        )
    if result.totals != Totals():
        raise SolutionVerificationError(
            "no_route totals must be zero", check="no_route_totals"
        )
    ids = [item.task_id for item in result.unserved]
    if len(ids) != len(set(ids)):
        raise SolutionVerificationError(
            "a task appears more than once in unserved", check="unserved"
        )
    if set(ids) != set(by_id):
        raise SolutionVerificationError(
            "unserved must list every task exactly once", check="unserved"
        )
    allowed = {
        UnservedReason.UNREACHABLE,
        UnservedReason.SHIFT_LIMIT,
        UnservedReason.NOT_PLANNED,
    }
    for item in result.unserved:
        if item.reason not in allowed:
            raise SolutionVerificationError(
                f"unknown unserved reason {item.reason!r}", check="unserved"
            )


def _verify_complete(
    graph: RoadGraph,
    scenario: Scenario,
    depot_node: NodeId,
    by_id: dict[str, Task],
    result: ExactResult,
) -> None:
    if result.unserved:
        raise SolutionVerificationError(
            "complete must not contain unserved tasks", check="status"
        )
    if result.cost is None:
        raise SolutionVerificationError(
            "complete must report a cost", check="status"
        )

    service_ids: list[str] = []
    refs: list[SpanRef] = []
    service_mm = 0
    service_us = 0
    transit_mm = 0
    transit_us = 0

    for index, step in enumerate(result.steps):
        if not isinstance(step, SolutionStep):
            raise SolutionVerificationError(
                f"step {index} is not a SolutionStep", check="step_type"
            )
        if step.mode not in (TravelMode.SERVICE, TravelMode.TRANSIT):
            raise SolutionVerificationError(
                f"step {index} has unknown mode {step.mode!r}", check="step_mode"
            )
        if step.distance_mm < 0 or step.duration_us < 0:
            raise SolutionVerificationError(
                f"step {index} has a negative metric", check="step_metric"
            )
        refs.append(step.ref)

        if step.mode is TravelMode.SERVICE:
            if step.task_id is None or step.task_id not in by_id:
                raise SolutionVerificationError(
                    f"service step {index} has no known task", check="service_task"
                )
            task = by_id[step.task_id]
            if step.ref != task.span:
                raise SolutionVerificationError(
                    f"service step {index} does not match task {task.task_id!r}",
                    check="service_span",
                )
            expected = _span_cost_checked(
                graph, scenario, task.span, TravelMode.SERVICE
            )
            if (step.distance_mm, step.duration_us) != expected:
                raise SolutionVerificationError(
                    f"service step {index} metrics are not the graph sums",
                    check="service_cost",
                )
            service_ids.append(step.task_id)
            service_mm += step.distance_mm
            service_us += step.duration_us
            continue

        if step.task_id is not None:
            raise SolutionVerificationError(
                f"transit step {index} must not name a task", check="transit_task"
            )
        key = EdgeKey(step.ref.way_id, step.ref.from_vertex, step.ref.to_vertex)
        if key not in graph.edges:
            raise SolutionVerificationError(
                f"transit step {index} is not an edge of the map", check="transit_edge"
            )
        if abs(key.from_vertex - key.to_vertex) != 1:
            raise SolutionVerificationError(
                f"transit step {index} is not atomic", check="transit_atomic"
            )
        expected = _span_cost_checked(graph, scenario, step.ref, TravelMode.TRANSIT)
        if (step.distance_mm, step.duration_us) != expected:
            raise SolutionVerificationError(
                f"transit step {index} metrics are not the graph sums",
                check="transit_cost",
            )
        transit_mm += step.distance_mm
        transit_us += step.duration_us

    if len(service_ids) != len(set(service_ids)):
        raise SolutionVerificationError(
            "a task is serviced more than once", check="service_once"
        )
    if set(service_ids) != set(by_id):
        raise SolutionVerificationError(
            "every task must be serviced exactly once", check="service_once"
        )

    expected_totals = Totals(service_mm, transit_mm, service_us, transit_us)
    if result.totals != expected_totals:
        raise SolutionVerificationError(
            f"totals {result.totals!r} are not the step sums {expected_totals!r}",
            check="totals",
        )
    expected_cost = TripCost(transit_mm, service_us + transit_us)
    if result.cost != expected_cost:
        raise SolutionVerificationError(
            f"cost {result.cost!r} is not {expected_cost!r}", check="cost"
        )

    if not result.steps:
        return

    try:
        edges = graph.validate_path(refs, scenario)
    except (PathValidationError, UnsupportedRestrictionError) as error:
        raise SolutionVerificationError(
            f"published path is not drivable: {error}", check="validate_path"
        ) from error
    if not edges:
        raise SolutionVerificationError(
            "published path resolved to no edges", check="validate_path"
        )
    if edges[0].from_node != depot_node:
        raise SolutionVerificationError(
            "trip does not start at the depot", check="starts_at_depot"
        )
    if edges[-1].to_node != depot_node:
        raise SolutionVerificationError(
            "trip does not end at the depot", check="ends_at_depot"
        )


def verify_solution(
    graph: RoadGraph,
    scenario: Scenario,
    depot: VertexRef,
    tasks: Sequence[Task],
    result: ExactResult,
) -> None:
    """Replay a claimed solution independently of the search internals.

    The verifier never reads the queue or the predecessor labels. It rebuilds
    every step from the graph, checks the mode/task contract, validates the
    whole chain with :meth:`RoadGraph.validate_path`, and recomputes the
    integer totals and the lexicographic cost. It proves consistency, not
    optimality. For NO_ROUTE it checks structure only. Use verify_no_route
    to independently repeat the exact search.
    """
    if not isinstance(result, ExactResult):
        raise SolutionVerificationError(
            f"unexpected result type {type(result)!r}", check="result"
        )
    if not _edges_match(graph, scenario):
        raise SolutionVerificationError(
            "graph and scenario are incompatible: scenario.edges is not graph.edges",
            check="scenario",
        )
    try:
        depot_node = _resolve_depot(graph, depot)
    except InvalidDepotError as error:
        raise SolutionVerificationError(
            f"invalid depot: {error}", check="depot"
        ) from error

    by_id: dict[str, Task] = {}
    for task in tasks:
        if not isinstance(task, Task):
            raise SolutionVerificationError(
                f"unexpected task value {task!r}", check="tasks"
            )
        if task.task_id in by_id:
            raise SolutionVerificationError(
                f"duplicate task id {task.task_id!r}", check="tasks"
            )
        by_id[task.task_id] = task

    if result.strict_restrictions != graph.strict_restrictions:
        raise SolutionVerificationError(
            "result strictness differs from the graph", check="strict"
        )
    if result.stats.task_count != len(by_id):
        raise SolutionVerificationError(
            "statistics task count differs from the task set", check="stats"
        )

    if result.status is SolveStatus.NO_ROUTE:
        _verify_no_route(result, by_id)
        return
    if result.status is not SolveStatus.COMPLETE:
        raise SolutionVerificationError(
            f"unknown solve status {result.status!r}", check="status"
        )
    _verify_complete(graph, scenario, depot_node, by_id, result)


def verify_no_route(
    graph: RoadGraph,
    scenario: Scenario,
    depot: VertexRef,
    tasks: Sequence[Task],
    result: ExactResult,
    *,
    limits: SolveLimits = SolveLimits(),
) -> None:
    """Confirm a no-route claim by repeating exact search under the given limits."""
    if result.status is not SolveStatus.NO_ROUTE:
        raise SolutionVerificationError("expected a no_route claim", check="status")
    verify_solution(graph, scenario, depot, tasks, result)
    if solve_exact(graph, scenario, depot, tasks, limits=limits).status is not SolveStatus.NO_ROUTE:
        raise SolutionVerificationError("a complete route exists", check="no_route")


def verify_no_route_binding(
    graph: RoadGraph,
    scenario: Scenario,
    depot: VertexRef,
    tasks: Sequence[Task],
    result: ExactResult,
) -> None:
    """Reject a ``no_route`` result that was not produced for these inputs.

    This is an in-memory provenance check: it compares the snapshot recorded by
    :func:`solve_exact` against the supplied inputs and never repeats the
    search, so it cannot issue a second solver call. Non-``no_route`` results
    are accepted unchanged. A ``no_route`` result must also report the same
    search budget as its binding; a missing or altered budget is rejected.
    """
    if not isinstance(result, ExactResult):
        raise SolutionVerificationError(
            f"unexpected result type {type(result)!r}", check="result"
        )
    if result.status is not SolveStatus.NO_ROUTE:
        return
    binding = result.no_route_binding
    if binding is None:
        raise SolutionVerificationError(
            "no_route result is not bound to its solver inputs",
            check="no_route_binding",
        )
    # The binding is the provenance of the original search, so its budget is
    # authoritative. A result that reports a different budget, or hides a known
    # one, contradicts the proof and must not be serialised.
    if result.limits is None:
        raise SolutionVerificationError(
            "no_route budget is missing although the binding records one",
            check="no_route_binding",
        )
    if result.limits != binding.limits:
        raise SolutionVerificationError(
            "no_route budget differs from the binding of the original search",
            check="no_route_binding",
        )
    if binding.edges is not graph.edges:
        raise SolutionVerificationError(
            "no_route result was produced for a different graph edge table",
            check="no_route_binding",
        )
    if binding.strict_restrictions != graph.strict_restrictions:
        raise SolutionVerificationError(
            "no_route restriction mode differs from the graph",
            check="no_route_binding",
        )
    if (binding.service_speed_kmh, binding.transit_speed_kmh) != (
        scenario.service_speed_kmh,
        scenario.transit_speed_kmh,
    ):
        raise SolutionVerificationError(
            "no_route speeds differ from the scenario",
            check="no_route_binding",
        )
    if dict(binding.overrides) != dict(scenario.overrides):
        raise SolutionVerificationError(
            "no_route edge overrides differ from the scenario",
            check="no_route_binding",
        )
    try:
        normalized_depot = depot if isinstance(depot, VertexRef) else VertexRef(*depot)
    except (TypeError, ValueError) as error:
        raise SolutionVerificationError(
            f"invalid depot: {error}", check="no_route_binding"
        ) from error
    if binding.depot != normalized_depot:
        raise SolutionVerificationError(
            "no_route depot differs from the supplied depot",
            check="no_route_binding",
        )
    task_items = tuple(tasks)
    for task in task_items:
        if not isinstance(task, Task):
            raise SolutionVerificationError(
                f"unexpected task value {task!r}", check="no_route_binding"
            )
    if frozenset(task_items) != binding.tasks:
        raise SolutionVerificationError(
            "no_route task set differs from the solver inputs",
            check="no_route_binding",
        )
