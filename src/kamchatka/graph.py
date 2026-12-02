"""Road graph over one immutable, validated map snapshot.

The graph owns the topology indexes that the rest of the planner reads:

* ``EdgeKey -> Edge``, the atomic directed transitions of the map;
* outgoing and incoming edges per node, sorted by :class:`EdgeKey`;
* signals per referenced road, sorted by signal id.

Neighbour queries only touch those local tuples, so they never scan the whole
map. Turn restrictions live in :mod:`kamchatka.turns`; this module compiles the
engine once, exposes legal continuations and validates whole candidate paths,
reporting the step, the reason and, where relevant, the relation that blocked
the transition.

The map itself is never modified. Time dependent tweaks live in a separate
:class:`Scenario` value which callers create through :meth:`RoadGraph.new_scenario`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .errors import (
    InvalidSpanError,
    PathProblem,
    PathValidationError,
    SpanProblem,
    UnknownEdgeError,
    UnknownNodeError,
    UnknownSignalError,
    UnknownWayError,
)
from .model import (
    Coordinate,
    Diagnostics,
    Direction,
    Edge,
    EdgeKey,
    MapData,
    Node,
    NodeId,
    Restriction,
    RestrictionReport,
    Signal,
    SpanRef,
    Way,
)
from .scenario import EdgeCost, EdgePatch, Scenario, TravelMode
from .turns import AllowedNext, TurnRules, TurnState

__all__ = ["RoadGraph", "Span", "load_graph"]


@dataclass(frozen=True, slots=True)
class Span:
    """A directed multi-vertex reference resolved into atomic edges.

    ``edges`` are in travel order. ``geometry`` joins them without duplicating
    the shared joint coordinates, so it can be written straight into GeoJSON.
    """

    ref: SpanRef
    edges: tuple[Edge, ...]

    def keys(self) -> tuple[EdgeKey, ...]:
        """Directed atomic keys in travel order."""
        return tuple(edge.key for edge in self.edges)

    @property
    def length_m(self) -> float:
        """Sum of the atomic lengths in metres."""
        return sum(edge.length_m for edge in self.edges)

    @property
    def geometry(self) -> tuple[Coordinate, ...]:
        """Directed line without duplicated joints."""
        if not self.edges:
            return ()
        points: list[Coordinate] = list(self.edges[0].geometry)
        for edge in self.edges[1:]:
            points.extend(edge.geometry[1:])
        return tuple(points)

    @property
    def from_node(self) -> NodeId:
        return self.edges[0].from_node

    @property
    def to_node(self) -> NodeId:
        return self.edges[-1].to_node


class RoadGraph:
    """Immutable topology plus a compiled turn engine for one map snapshot."""

    def __init__(self, data: MapData, *, strict_restrictions: bool = False) -> None:
        self._data = data
        self._ways = data.ways
        self._nodes = data.nodes
        self._edges = data.edges
        self._signals = data.signals
        self._validate_edges()
        self._outgoing = self._index_edges(lambda edge: edge.from_node)
        self._incoming = self._index_edges(lambda edge: edge.to_node)
        self._signals_by_way = self._index_signals()
        self._strict_restrictions = strict_restrictions
        self._turns = TurnRules(data, strict=strict_restrictions)
        self._diagnostics = data.diagnostics + self._turns.diagnostics
        self._base_scenario = Scenario.new(data.edges)

    # ------------------------------------------------------------- properties

    @property
    def data(self) -> MapData:
        return self._data

    @property
    def map_sha256(self) -> str:
        return self._data.sha256

    @property
    def strict_restrictions(self) -> bool:
        """Whether unproven restrictions raise instead of being ignored."""
        return self._strict_restrictions

    @property
    def ways(self) -> Mapping[int, Way]:
        return self._ways

    @property
    def nodes(self) -> Mapping[NodeId, Node]:
        return self._nodes

    @property
    def edges(self) -> Mapping[EdgeKey, Edge]:
        return self._edges

    @property
    def signals(self) -> Mapping[str, Signal]:
        return self._signals

    @property
    def restrictions(self) -> tuple[Restriction, ...]:
        return self._data.restrictions

    @property
    def diagnostics(self) -> Diagnostics:
        """Load diagnostics followed by turn compilation diagnostics."""
        return self._diagnostics

    @property
    def restriction_report(self) -> RestrictionReport:
        return self._data.restriction_report

    # ---------------------------------------------------------------- lookups

    def get_node(self, node_id: NodeId) -> Node:
        node = self._nodes.get(node_id)
        if node is None:
            raise UnknownNodeError(node_id)
        return node

    def get_edge(self, edge_key: EdgeKey) -> Edge:
        edge = self._edges.get(edge_key)
        if edge is None:
            raise UnknownEdgeError(edge_key)
        return edge

    def get_way(self, way_id: int) -> Way:
        way = self._ways.get(way_id)
        if way is None:
            raise UnknownWayError(way_id)
        return way

    def get_signal(self, object_id: str) -> Signal:
        signal = self._signals.get(object_id)
        if signal is None:
            raise UnknownSignalError(object_id)
        return signal

    def incoming(self, node_id: NodeId) -> tuple[Edge, ...]:
        """Edges ending at ``node_id`` in stable :class:`EdgeKey` order."""
        if node_id not in self._nodes:
            raise UnknownNodeError(node_id)
        return self._incoming.get(node_id, ())

    def outgoing(self, node_id: NodeId) -> tuple[Edge, ...]:
        """Edges starting at ``node_id`` in stable :class:`EdgeKey` order."""
        if node_id not in self._nodes:
            raise UnknownNodeError(node_id)
        return self._outgoing.get(node_id, ())

    def signals_for_way(self, way_id: int) -> tuple[Signal, ...]:
        if way_id not in self._ways:
            raise UnknownWayError(way_id)
        return self._signals_by_way.get(way_id, ())

    # ------------------------------------------------------------------ spans

    def resolve_span(self, way_id: int, from_vertex: int, to_vertex: int) -> Span:
        """Expand a directed line range into atomic edges in travel order."""
        ref = SpanRef(way_id, from_vertex, to_vertex)
        way = self._ways.get(way_id)
        if way is None:
            raise InvalidSpanError(
                f"way {way_id!r} is not present in the graph",
                span=ref,
                problem=SpanProblem.UNKNOWN_WAY,
            )
        last = way.vertex_count - 1
        if not 0 <= from_vertex <= last or not 0 <= to_vertex <= last:
            raise InvalidSpanError(
                f"span {tuple(ref)!r} is outside the {way.vertex_count} vertices "
                f"of way {way_id!r}",
                span=ref,
                problem=SpanProblem.VERTEX_OUT_OF_RANGE,
            )
        if from_vertex == to_vertex:
            raise InvalidSpanError(
                f"span {tuple(ref)!r} starts and ends at the same vertex",
                span=ref,
                problem=SpanProblem.SAME_VERTEX,
            )

        if from_vertex < to_vertex:
            if way.direction is Direction.REVERSE:
                raise InvalidSpanError(
                    f"way {way_id!r} may only be traversed against vertex order",
                    span=ref,
                    problem=SpanProblem.FORBIDDEN_DIRECTION,
                )
            keys = tuple(
                EdgeKey(way_id, index, index + 1)
                for index in range(from_vertex, to_vertex)
            )
        else:
            if way.direction is Direction.FORWARD:
                raise InvalidSpanError(
                    f"way {way_id!r} may only be traversed with vertex order",
                    span=ref,
                    problem=SpanProblem.FORBIDDEN_DIRECTION,
                )
            keys = tuple(
                EdgeKey(way_id, index, index - 1)
                for index in range(from_vertex, to_vertex, -1)
            )

        missing = [key for key in keys if key not in self._edges]
        if missing:
            raise ValueError(
                f"map snapshot is missing edge {tuple(missing[0])!r} of way {way_id!r}"
            )
        return Span(ref=ref, edges=tuple(self._edges[key] for key in keys))

    # ------------------------------------------------------------- traversal

    def allowed_next(
        self,
        node_id: NodeId,
        turn_state: TurnState,
        scenario: Scenario | None = None,
    ) -> tuple[AllowedNext, ...]:
        """Legal continuations of ``turn_state`` from ``node_id``."""
        if turn_state.incoming is not None:
            incoming = self._edges.get(turn_state.incoming)
            if incoming is None:
                raise UnknownEdgeError(turn_state.incoming)
            if incoming.to_node != node_id:
                raise ValueError(
                    f"incoming edge {tuple(incoming.key)!r} ends at "
                    f"{incoming.to_node!r}, not at {node_id!r}"
                )
        active = scenario if scenario is not None else self._base_scenario
        return self._turns.allowed_next(node_id, turn_state, active)

    def blocking_relation(
        self,
        node_id: NodeId,
        turn_state: TurnState,
        edge_key: EdgeKey,
    ) -> int | None:
        """Relation id that forbids ``edge_key`` after ``turn_state``, if any."""
        return self._turns.blocking_relation(node_id, turn_state, edge_key)

    def validate_path(
        self,
        spans: Sequence[SpanRef | EdgeKey | Span],
        scenario: Scenario | None = None,
    ) -> tuple[Edge, ...]:
        """Return the flat edges of a drivable chain or raise with the reason."""
        active = scenario if scenario is not None else self._base_scenario
        resolved = [
            (index, *self._coerce_span(index, item)) for index, item in enumerate(spans)
        ]

        flat: list[Edge] = []
        previous: Edge | None = None
        state = TurnState()
        for index, ref, edges in resolved:
            if not edges:
                raise PathValidationError(
                    f"span {tuple(ref)!r} resolves to no edges",
                    step_index=index,
                    problem=PathProblem.UNKNOWN_SPAN,
                    span=ref,
                )
            if previous is not None and edges[0].from_node != previous.to_node:
                raise PathValidationError(
                    f"span {tuple(ref)!r} starts at {edges[0].from_node!r} but the "
                    f"previous edge ends at {previous.to_node!r}",
                    step_index=index,
                    problem=PathProblem.DISCONNECTED,
                    span=ref,
                )
            for edge in edges:
                if edge.direction is Direction.UNKNOWN:
                    raise PathValidationError(
                        f"edge {tuple(edge.key)!r} has unknown direction and cannot be "
                        "traversed",
                        step_index=index,
                        problem=PathProblem.UNKNOWN_DIRECTION,
                        span=ref,
                        edge_key=edge.key,
                    )
                if active.is_closed(edge.key):
                    raise PathValidationError(
                        f"edge {tuple(edge.key)!r} is closed in the scenario",
                        step_index=index,
                        problem=PathProblem.CLOSED,
                        span=ref,
                        edge_key=edge.key,
                    )
                next_state = state
                if state.incoming is not None:
                    allowed = self._turns.allowed_next(edge.from_node, state, active)
                    match = next(
                        (item for item in allowed if item.edge.key == edge.key),
                        None,
                    )
                    if match is None:
                        relation_id = self._turns.blocking_relation(
                            edge.from_node, state, edge.key
                        )
                        raise PathValidationError(
                            f"turn onto edge {tuple(edge.key)!r} is not allowed",
                            step_index=index,
                            problem=PathProblem.TURN_RESTRICTED,
                            span=ref,
                            edge_key=edge.key,
                            relation_id=relation_id,
                        )
                    next_state = match.state
                else:
                    next_state = TurnState(incoming=edge.key)
                state = next_state
                previous = edge
                flat.append(edge)
        return tuple(flat)

    # -------------------------------------------------------------- scenarios

    def new_scenario(
        self,
        *,
        service_speed_kmh: float | None = None,
        transit_speed_kmh: float | None = None,
    ) -> Scenario:
        """Base scenario without overrides, optionally with vehicle speeds."""
        return Scenario.new(
            self._edges,
            service_speed_kmh=service_speed_kmh,
            transit_speed_kmh=transit_speed_kmh,
        )

    def with_override(
        self,
        scenario: Scenario,
        edge_key: EdgeKey,
        patch: EdgePatch,
    ) -> Scenario:
        return scenario.with_override(edge_key, patch)

    def without_override(self, scenario: Scenario, edge_key: EdgeKey) -> Scenario:
        return scenario.without_override(edge_key)

    def edge_cost(
        self,
        edge_key: EdgeKey,
        mode: TravelMode,
        scenario: Scenario,
    ) -> EdgeCost:
        """Distance and time of one edge, or an explicit unavailability reason."""
        return scenario.cost(edge_key, mode)

    # --------------------------------------------------------------- internals

    def _index_edges(
        self,
        key_of: Callable[[Edge], NodeId],
    ) -> dict[NodeId, tuple[Edge, ...]]:
        index: dict[NodeId, list[Edge]] = {}
        for edge in self._edges.values():
            index.setdefault(key_of(edge), []).append(edge)
        return {
            node: tuple(sorted(edges, key=lambda item: item.key))
            for node, edges in index.items()
        }

    def _index_signals(self) -> dict[int, tuple[Signal, ...]]:
        index: dict[int, list[Signal]] = {}
        for signal in self._signals.values():
            for way_id in signal.way_ids():
                index.setdefault(way_id, []).append(signal)
        return {
            way_id: tuple(sorted(items, key=lambda item: item.object_id))
            for way_id, items in index.items()
        }

    def _validate_edges(self) -> None:
        for key, edge in self._edges.items():
            way = self._ways.get(key.way_id)
            if way is None:
                raise ValueError(f"edge {tuple(key)!r} references missing way {key.way_id!r}")
            if edge.way_id != key.way_id:
                raise ValueError(
                    f"edge {tuple(key)!r} declares way {edge.way_id!r}"
                )
            if key.from_vertex == key.to_vertex:
                raise ValueError(f"edge {tuple(key)!r} has identical vertex indices")
            last = way.vertex_count - 1
            if (
                not 0 <= key.from_vertex <= last
                or not 0 <= key.to_vertex <= last
            ):
                raise ValueError(f"edge {tuple(key)!r} is outside way {way.way_id!r}")
            if way.node_id(key.from_vertex) != edge.from_node:
                raise ValueError(
                    f"edge {tuple(key)!r} from_node does not match way vertex"
                )
            if way.node_id(key.to_vertex) != edge.to_node:
                raise ValueError(
                    f"edge {tuple(key)!r} to_node does not match way vertex"
                )
            if edge.from_node not in self._nodes or edge.to_node not in self._nodes:
                raise ValueError(
                    f"edge {tuple(key)!r} references a node missing from the graph"
                )

    def _coerce_span(
        self,
        step_index: int,
        item: SpanRef | EdgeKey | Span,
    ) -> tuple[SpanRef, tuple[Edge, ...]]:
        if isinstance(item, Span):
            return item.ref, item.edges
        if isinstance(item, (SpanRef, EdgeKey)):
            ref = SpanRef(item.way_id, item.from_vertex, item.to_vertex)
        else:
            try:
                ref = SpanRef(*item)
            except (TypeError, ValueError) as error:
                raise PathValidationError(
                    f"unsupported span reference {item!r}",
                    step_index=step_index,
                    problem=PathProblem.UNKNOWN_SPAN,
                ) from error
        try:
            span = self.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
        except InvalidSpanError as error:
            problem = (
                PathProblem.FORBIDDEN_DIRECTION
                if error.problem is SpanProblem.FORBIDDEN_DIRECTION
                else PathProblem.UNKNOWN_SPAN
            )
            raise PathValidationError(
                f"span {tuple(ref)!r} cannot be resolved: {error.problem.value}",
                step_index=step_index,
                problem=problem,
                span=ref,
            ) from error
        return ref, span.edges


def load_graph(path: str | Path, *, strict_restrictions: bool = False) -> RoadGraph:
    """Load a map snapshot from ``path`` and compile its road graph."""
    from .loader import load_map

    return RoadGraph(load_map(path), strict_restrictions=strict_restrictions)
