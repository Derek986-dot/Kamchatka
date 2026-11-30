"""Immutable value objects shared by the loader, the graph and scenarios.

The module owns the canonical vocabulary of the package: node identity,
directed edge keys, map records, restriction records and diagnostics. Nothing
here touches the filesystem, so every value object is cheap to build in tests.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

Coordinate = tuple[float, float]
"""``(longitude, latitude)`` in degrees, WGS84."""

NodeId = int | str
"""Either an OSM node ID or a local key from :func:`local_node_id`."""


def local_node_id(way_id: int, vertex_index: int) -> str:
    """Return the stable local key of a vertex without an OSM identity."""
    return f"local:{way_id}:{vertex_index}"


class Direction(StrEnum):
    """How a road line may be traversed."""

    BOTH = "both"
    FORWARD = "forward"
    REVERSE = "reverse"
    UNKNOWN = "unknown"


class TravelMode(StrEnum):
    """Purpose of a traversal; speeds differ between the two modes."""

    SERVICE = "service"
    TRANSIT = "transit"


class Severity(StrEnum):
    """Importance of a load time diagnostic."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class EdgeKey(NamedTuple):
    """Stable directed atomic edge key inside one map version."""

    way_id: int
    from_vertex: int
    to_vertex: int


class SpanRef(NamedTuple):
    """A directed multi-vertex reference, as stored in run JSON files."""

    way_id: int
    from_vertex: int
    to_vertex: int


class VertexRef(NamedTuple):
    """One occurrence of a node inside a road line."""

    way_id: int
    vertex_index: int


def opposite_key(edge_key: EdgeKey) -> EdgeKey:
    """Return the key of the same segment travelled the other way."""
    return EdgeKey(edge_key.way_id, edge_key.to_vertex, edge_key.from_vertex)


@dataclass(frozen=True, slots=True)
class Way:
    """A road line exactly as it appears in the map snapshot."""

    way_id: int
    name: str | None
    direction: Direction
    width_m: float | None
    slope_pct: float | None
    coordinates: tuple[Coordinate, ...]
    osm_nodes: tuple[int | None, ...]
    node_ids: tuple[NodeId, ...]

    def __post_init__(self) -> None:
        expected = len(self.coordinates)
        if len(self.osm_nodes) != expected or len(self.node_ids) != expected:
            raise ValueError(f"way {self.way_id}: vertex arrays have different lengths")

    @property
    def vertex_count(self) -> int:
        return len(self.coordinates)

    @property
    def traversable(self) -> bool:
        """``False`` for ``unknown`` lines, which are view only in version 1."""
        return self.direction is not Direction.UNKNOWN

    def node_id(self, vertex_index: int) -> NodeId:
        """Return the network node occupying ``vertex_index``."""
        return self.node_ids[vertex_index]


@dataclass(frozen=True, slots=True)
class Node:
    """A network node: either an OSM node or a line local null vertex."""

    node_id: NodeId
    coordinates: Coordinate
    osm_node_id: int | None
    refs: tuple[VertexRef, ...] = ()

    @property
    def is_osm(self) -> bool:
        return self.osm_node_id is not None


@dataclass(frozen=True, slots=True)
class Edge:
    """One directed atomic transition between neighbouring vertices."""

    key: EdgeKey
    way_id: int
    from_node: NodeId
    to_node: NodeId
    geometry: tuple[Coordinate, ...]
    length_m: float
    name: str | None
    direction: Direction
    width_m: float | None
    road_slope_pct: float | None
    slope_pct: float | None

    @property
    def traversable(self) -> bool:
        return self.direction is not Direction.UNKNOWN

    def opposite(self) -> EdgeKey:
        """Key of the same segment travelled the other way."""
        return opposite_key(self.key)


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A non-fatal observation made while loading the map."""

    code: str
    message: str
    severity: Severity = Severity.WARNING
    feature_id: int | str | None = None
    relation_id: int | None = None


@dataclass(frozen=True, slots=True)
class Diagnostics:
    """Immutable, ordered collection of :class:`Diagnostic` records."""

    items: tuple[Diagnostic, ...] = ()

    def __iter__(self) -> Iterator[Diagnostic]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    def __bool__(self) -> bool:
        return bool(self.items)

    def __add__(self, other: Diagnostics) -> Diagnostics:
        return Diagnostics(self.items + other.items)

    def extend(self, *diagnostics: Diagnostic) -> Diagnostics:
        return Diagnostics(self.items + tuple(diagnostics))

    def by_severity(self, severity: Severity) -> tuple[Diagnostic, ...]:
        return tuple(item for item in self.items if item.severity is severity)

    @property
    def errors(self) -> tuple[Diagnostic, ...]:
        return self.by_severity(Severity.ERROR)

    @property
    def warnings(self) -> tuple[Diagnostic, ...]:
        return self.by_severity(Severity.WARNING)

    @property
    def infos(self) -> tuple[Diagnostic, ...]:
        return self.by_severity(Severity.INFO)

    def for_feature(self, feature_id: int | str) -> tuple[Diagnostic, ...]:
        return tuple(item for item in self.items if item.feature_id == feature_id)

    def for_relation(self, relation_id: int) -> tuple[Diagnostic, ...]:
        return tuple(item for item in self.items if item.relation_id == relation_id)

    def codes(self) -> dict[str, int]:
        """Count diagnostics per code, preserving first-seen order."""
        counts: dict[str, int] = {}
        for item in self.items:
            counts[item.code] = counts.get(item.code, 0) + 1
        return counts


@dataclass(frozen=True, slots=True)
class SignalRoad:
    """One road referenced by a traffic signal link."""

    osm_way_id: int


@dataclass(frozen=True, slots=True)
class SignalLink:
    """A node and the roads radiating from it for one signal."""

    osm_node_id: int
    roads: tuple[SignalRoad, ...] = ()


@dataclass(frozen=True, slots=True)
class SignalTiming:
    """One published observation; every field is optional by design."""

    movement: str | None = None
    green_s: float | None = None
    source_url: str | None = None
    status: str | None = None
    approach_way_id: int | None = None
    published_at: str | None = None


@dataclass(frozen=True, slots=True)
class Signal:
    """A traffic light record. It never affects cost in version 1."""

    object_id: str
    name: str | None
    kind: str | None
    coordinates: Coordinate
    links: tuple[SignalLink, ...] = ()
    timings: tuple[SignalTiming, ...] = ()

    def way_ids(self) -> frozenset[int]:
        """All road IDs referenced through this signal's links."""
        return frozenset(road.osm_way_id for link in self.links for road in link.roads)


class RestrictionKind(StrEnum):
    """OSM ``restriction`` families understood by the graph."""

    NO = "no"
    ONLY = "only"


class RestrictionStatus(StrEnum):
    """How far a relation got during loading."""

    APPLIED = "applied"
    UNSUPPORTED = "unsupported"
    UNBOUND = "unbound"
    AMBIGUOUS = "ambiguous"
    IGNORED = "ignored"


@dataclass(frozen=True, slots=True)
class Restriction:
    """A parsed turn restriction with its loading outcome."""

    relation_id: int
    kind: RestrictionKind | None
    restriction: str | None
    from_way_id: int | None
    to_way_id: int | None
    via_node_id: int | None = None
    via_way_id: int | None = None
    status: RestrictionStatus = RestrictionStatus.APPLIED
    reason: str | None = None

    @property
    def applied(self) -> bool:
        return self.status is RestrictionStatus.APPLIED

    @property
    def via_way(self) -> bool:
        return self.via_way_id is not None


@dataclass(frozen=True, slots=True)
class RestrictionReport:
    """Load time accounting of every turn restriction relation."""

    restrictions: tuple[Restriction, ...] = ()

    def __iter__(self) -> Iterator[Restriction]:
        return iter(self.restrictions)

    def __len__(self) -> int:
        return len(self.restrictions)

    @property
    def total(self) -> int:
        return len(self.restrictions)

    def with_status(self, status: RestrictionStatus) -> tuple[Restriction, ...]:
        return tuple(item for item in self.restrictions if item.status is status)

    @property
    def applied(self) -> tuple[Restriction, ...]:
        return self.with_status(RestrictionStatus.APPLIED)

    @property
    def unsupported(self) -> tuple[Restriction, ...]:
        return self.with_status(RestrictionStatus.UNSUPPORTED)

    @property
    def unbound(self) -> tuple[Restriction, ...]:
        return self.with_status(RestrictionStatus.UNBOUND)

    @property
    def ambiguous(self) -> tuple[Restriction, ...]:
        return self.with_status(RestrictionStatus.AMBIGUOUS)

    @property
    def ignored(self) -> tuple[Restriction, ...]:
        return self.with_status(RestrictionStatus.IGNORED)

    @property
    def via_way(self) -> tuple[Restriction, ...]:
        return tuple(item for item in self.restrictions if item.via_way)

    @property
    def relation_ids(self) -> frozenset[int]:
        return frozenset(item.relation_id for item in self.restrictions)

    def counts(self) -> dict[RestrictionStatus, int]:
        """Count relations per status in a fixed status order."""
        counts = dict.fromkeys(RestrictionStatus, 0)
        for item in self.restrictions:
            counts[item.status] += 1
        return counts


@dataclass(frozen=True, slots=True)
class MapData:
    """One immutable, validated map snapshot.

    The loader builds it; the graph and scenarios only read it. Mappings are
    expected to be wrapped in ``MappingProxyType`` so that a snapshot cannot be
    mutated after loading.
    """

    source_path: Path
    sha256: str
    ways: Mapping[int, Way]
    nodes: Mapping[NodeId, Node]
    edges: Mapping[EdgeKey, Edge]
    signals: Mapping[str, Signal]
    restrictions: tuple[Restriction, ...]
    diagnostics: Diagnostics = Diagnostics()

    @property
    def restriction_report(self) -> RestrictionReport:
        return RestrictionReport(self.restrictions)

    @property
    def edge_count(self) -> int:
        return len(self.edges)