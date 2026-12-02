"""Typed exceptions and machine readable reason codes.

Every public failure mode is an instance of :class:`KamchatkaError`, so callers
can catch one base class and still branch on the concrete subclass. Reason
codes are stable strings suitable for logs and JSON payloads.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - imported for type checkers only
    from .model import EdgeKey, NodeId, SpanRef, VertexRef


class KamchatkaError(Exception):
    """Base class for every error raised by the package."""


class MapLoadError(KamchatkaError):
    """The map snapshot cannot be trusted and must not be used."""

    def __init__(
        self,
        message: str,
        *,
        feature_id: int | str | None = None,
        reason: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.feature_id = feature_id
        self.reason = reason

    def __str__(self) -> str:
        parts = [self.message]
        if self.feature_id is not None:
            parts.append(f"feature_id={self.feature_id!r}")
        if self.reason is not None:
            parts.append(f"reason={self.reason!r}")
        return " ".join(parts)


class FleetCatalogError(KamchatkaError, ValueError):
    """The fleet catalog cannot be trusted and must not be used."""

    def __init__(
        self,
        message: str,
        *,
        vehicle_id: str | None = None,
        reason: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.vehicle_id = vehicle_id
        self.reason = reason

    def __str__(self) -> str:
        parts = [self.message]
        if self.vehicle_id is not None:
            parts.append(f"vehicle_id={self.vehicle_id!r}")
        if self.reason is not None:
            parts.append(f"reason={self.reason!r}")
        return " ".join(parts)


class UnknownEntityError(KamchatkaError):
    """A lookup referenced an entity that is not present in the graph."""

    def __init__(self, message: str, *, entity: str, identifier: object) -> None:
        super().__init__(message)
        self.entity = entity
        self.identifier = identifier


class UnknownNodeError(UnknownEntityError):
    def __init__(self, node_id: NodeId) -> None:
        super().__init__(
            f"node {node_id!r} is not present in the graph",
            entity="node",
            identifier=node_id,
        )
        self.node_id = node_id


class UnknownEdgeError(UnknownEntityError):
    def __init__(self, edge_key: EdgeKey) -> None:
        super().__init__(
            f"edge {tuple(edge_key)!r} is not present in the graph",
            entity="edge",
            identifier=edge_key,
        )
        self.edge_key = edge_key


class UnknownWayError(UnknownEntityError):
    def __init__(self, way_id: int) -> None:
        super().__init__(
            f"way {way_id!r} is not present in the graph",
            entity="way",
            identifier=way_id,
        )
        self.way_id = way_id


class UnknownSignalError(UnknownEntityError):
    def __init__(self, object_id: str) -> None:
        super().__init__(
            f"signal {object_id!r} is not present in the graph",
            entity="signal",
            identifier=object_id,
        )
        self.object_id = object_id


class SpanProblem(StrEnum):
    """Why a ``(way_id, from_vertex, to_vertex)`` reference is invalid."""

    UNKNOWN_WAY = "unknown_way"
    VERTEX_OUT_OF_RANGE = "vertex_out_of_range"
    SAME_VERTEX = "same_vertex"
    FORBIDDEN_DIRECTION = "forbidden_direction"


class InvalidSpanError(KamchatkaError, ValueError):
    """A span cannot be resolved into directed atomic edges."""

    def __init__(self, message: str, *, span: SpanRef, problem: SpanProblem) -> None:
        super().__init__(message)
        self.span = span
        self.problem = problem


class ScenarioError(KamchatkaError, ValueError):
    """A scenario patch is invalid or refers to an unknown edge."""

    def __init__(
        self,
        message: str,
        *,
        edge_key: EdgeKey | None = None,
        field: str | None = None,
        value: object = None,
    ) -> None:
        super().__init__(message)
        self.edge_key = edge_key
        self.field = field
        self.value = value


class UnavailableReason(StrEnum):
    """Why an edge cannot be traversed in the requested mode."""

    CLOSED = "closed"
    UNKNOWN_DIRECTION = "unknown_direction"
    MISSING_SPEED = "missing_speed"


class EdgeUnavailableError(KamchatkaError):
    """An edge has no finite cost in the requested mode."""

    def __init__(
        self,
        *,
        edge_key: EdgeKey,
        reason: UnavailableReason,
        detail: str | None = None,
    ) -> None:
        message = f"edge {tuple(edge_key)!r} is unavailable: {reason.value}"
        if detail:
            message = f"{message} ({detail})"
        super().__init__(message)
        self.edge_key = edge_key
        self.reason = reason
        self.detail = detail


class PathProblem(StrEnum):
    """Why a chain of spans violates the graph contract."""

    UNKNOWN_SPAN = "unknown_span"
    DISCONNECTED = "disconnected"
    FORBIDDEN_DIRECTION = "forbidden_direction"
    UNKNOWN_DIRECTION = "unknown_direction"
    CLOSED = "closed"
    TURN_RESTRICTED = "turn_restricted"


class PathValidationError(KamchatkaError):
    """A candidate trip chain is not physically or legally drivable."""

    def __init__(
        self,
        message: str,
        *,
        step_index: int,
        problem: PathProblem,
        span: SpanRef | None = None,
        edge_key: EdgeKey | None = None,
        relation_id: int | None = None,
    ) -> None:
        super().__init__(message)
        self.step_index = step_index
        self.problem = problem
        self.span = span
        self.edge_key = edge_key
        self.relation_id = relation_id


class UnsupportedRestrictionError(KamchatkaError):
    """Strict mode met a relation whose applicability is unproven."""

    def __init__(
        self,
        *,
        relation_id: int,
        reason: str,
        detail: str | None = None,
    ) -> None:
        message = f"turn restriction {relation_id} cannot be applied: {reason}"
        if detail:
            message = f"{message} ({detail})"
        super().__init__(message)
        self.relation_id = relation_id
        self.reason = reason
        self.detail = detail


class SolverError(KamchatkaError):
    """Base class for exact-solver and saved-run failures."""


class InvalidSolverInputError(SolverError, ValueError):
    """The solver or run builder was given input outside its contract."""


class InvalidDepotError(InvalidSolverInputError):
    """The depot does not name an existing vertex of the map."""

    def __init__(self, message: str, *, depot: VertexRef | None = None) -> None:
        super().__init__(message)
        self.depot = depot


class InvalidTaskError(InvalidSolverInputError):
    """A task reference cannot be resolved into directed atomic edges."""

    def __init__(
        self,
        message: str,
        *,
        task_id: str,
        span: SpanRef | None = None,
    ) -> None:
        super().__init__(message)
        self.task_id = task_id
        self.span = span


class DuplicateTaskError(InvalidSolverInputError):
    """Two tasks share one ``task_id``."""

    def __init__(self, task_id: str) -> None:
        super().__init__(f"task id {task_id!r} is used more than once")
        self.task_id = task_id


class TaskLimitExceeded(InvalidSolverInputError):
    """The caller asked for more tasks than the configured search allows."""

    def __init__(self, *, limit: int, count: int) -> None:
        super().__init__(
            f"{count} tasks exceed the exact-search limit of {limit}"
        )
        self.limit = limit
        self.count = count


class StateLimitExceeded(SolverError):
    """The exact search discovered more states than the configured limit.

    This is not a proof of unreachability: the same task may still be solvable
    with a larger ``SolveLimits.max_states``.
    """

    def __init__(self, *, limit: int) -> None:
        super().__init__(f"exact search exceeded the state limit of {limit}")
        self.limit = limit


class InconclusiveSearchError(SolverError):
    """Strict mode met an unproven restriction and cannot prove optimality.

    Callers must not translate this into ``no_route``; it is a diagnostic
    outcome that means the graph itself is inconclusive for this query.
    """

    def __init__(
        self,
        *,
        relation_id: int,
        reason: str,
        detail: str | None = None,
    ) -> None:
        message = f"strict search stopped at restriction {relation_id}: {reason}"
        if detail:
            message = f"{message} ({detail})"
        super().__init__(message)
        self.relation_id = relation_id
        self.reason = reason
        self.detail = detail


class SolutionVerificationError(SolverError):
    """An independent replay rejected a claimed solution."""

    def __init__(self, message: str, *, check: str | None = None) -> None:
        super().__init__(message)
        self.check = check


class RunFormatError(KamchatkaError, ValueError):
    """A saved run document does not follow ``data/runs/README.md``."""


class UnsupportedShiftLimitError(InvalidSolverInputError):
    """Shift limits are outside the exact-benchmark contract."""

    def __init__(self, max_shift_s: float) -> None:
        super().__init__(
            f"max_shift_s={max_shift_s!r} is not supported by the exact solver"
        )
        self.max_shift_s = max_shift_s