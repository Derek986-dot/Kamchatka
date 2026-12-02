"""Load the GeoJSON map snapshot into an immutable :class:`MapData`.

This module owns every read of the input map. It validates the raw bytes,
resolves vertex identity into network nodes, builds directed atomic edges and
binds turn restriction relations, returning a snapshot that later layers only
read.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final, TypeGuard

from .config import MapImportConfig
from .errors import MapLoadError
from .geometry import haversine_m, is_finite_coordinate, is_finite_number
from .model import (
    Coordinate,
    Diagnostic,
    Diagnostics,
    Direction,
    Edge,
    EdgeKey,
    MapData,
    Node,
    NodeId,
    Restriction,
    RestrictionKind,
    RestrictionStatus,
    Severity,
    Signal,
    SignalLink,
    SignalRoad,
    SignalTiming,
    VertexRef,
    Way,
    local_node_id,
)

_DIRECTIONS: Final[Mapping[str, Direction]] = {
    direction.value: direction for direction in Direction
}

_MISSING: Final = object()
"""Sentinel distinguishing an absent property from a present ``null``."""

_RESTRICTION_DIAGNOSTIC_CODES: Final[Mapping[RestrictionStatus, str]] = {
    RestrictionStatus.UNBOUND: "restriction_unbound",
    RestrictionStatus.UNSUPPORTED: "restriction_unsupported",
    RestrictionStatus.AMBIGUOUS: "restriction_ambiguous",
    RestrictionStatus.IGNORED: "restriction_ignored",
}


def _is_int(value: object) -> TypeGuard[int]:
    """Narrow ``value`` to a real integer, excluding booleans."""
    return isinstance(value, int) and not isinstance(value, bool)


def _finite_number(value: object) -> TypeGuard[int | float]:
    """Narrow ``value`` to a finite real number, excluding booleans."""
    return is_finite_number(value)


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _optional_finite(value: object) -> float | None:
    return float(value) if _finite_number(value) else None


def _feature_identifier(feature: Mapping[str, Any], key: str = "id") -> int | str | None:
    value = feature.get(key)
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, str)):
        return value
    return None


def _properties(feature: Mapping[str, Any]) -> Mapping[str, Any]:
    value = feature.get("properties")
    return value if isinstance(value, dict) else {}


@dataclass(slots=True)
class _NodeRecord:
    """Mutable accumulator used only while loading one snapshot."""

    coordinates: Coordinate
    osm_node_id: int | None
    refs: list[VertexRef] = field(default_factory=list)


@dataclass(slots=True)
class _MemberResolution:
    """Outcome of reading ``from``/``to``/``via`` members of one relation."""

    from_way_id: int | None = None
    to_way_id: int | None = None
    via_node_id: int | None = None
    via_way_id: int | None = None
    status: RestrictionStatus | None = None
    reason: str | None = None


class _Loader:
    """Single use builder for one immutable :class:`MapData` snapshot."""

    def __init__(self, config: MapImportConfig | None = None) -> None:
        self._config = config if config is not None else MapImportConfig()
        self._mapping = self._config.mapping
        self._ways: dict[int, Way] = {}
        self._nodes: dict[NodeId, _NodeRecord] = {}
        self._edges: dict[EdgeKey, Edge] = {}
        self._signals: dict[str, Signal] = {}
        self._restrictions: list[Restriction] = []
        self._diagnostics: list[Diagnostic] = []
        self._osm_coordinates: dict[int, Coordinate] = {}
        self._seen_way_ids: set[int] = set()
        self._seen_signal_ids: set[str] = set()
        self._seen_relation_ids: set[int] = set()

    def load(self, path: str | Path) -> MapData:
        raw = Path(path).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        collection = _parse_json(raw)
        self._load_collection(collection)
        return MapData(
            source_path=Path(path),
            sha256=digest,
            ways=MappingProxyType(self._ways),
            nodes=MappingProxyType(self._build_nodes()),
            edges=MappingProxyType(self._edges),
            signals=MappingProxyType(self._signals),
            restrictions=tuple(self._restrictions),
            diagnostics=Diagnostics(tuple(self._diagnostics)),
        )

    def _load_collection(self, collection: object) -> None:
        if not isinstance(collection, dict) or collection.get("type") != "FeatureCollection":
            raise MapLoadError(
                "top level value is not a FeatureCollection", reason="invalid_collection"
            )
        features = collection.get("features")
        if not isinstance(features, list):
            raise MapLoadError("features must be a list", reason="invalid_collection")
        relations = collection.get("turn_restrictions", [])
        if not isinstance(relations, list):
            raise MapLoadError(
                "turn_restrictions must be a list", reason="invalid_collection"
            )
        for feature in features:
            self._load_feature(feature)
        for relation in relations:
            self._load_restriction(relation)

    def _load_feature(self, feature: object) -> None:
        if not isinstance(feature, dict):
            raise MapLoadError("feature must be an object", reason="invalid_feature")
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict):
            raise MapLoadError(
                "feature geometry must be an object",
                feature_id=_feature_identifier(feature),
                reason="unsupported_geometry",
            )
        geometry_type = geometry.get("type")
        if geometry_type == "LineString":
            self._load_way(feature, geometry)
        elif geometry_type == "Point":
            self._load_signal(feature, geometry)
        else:
            raise MapLoadError(
                f"unsupported geometry type {geometry_type!r}",
                feature_id=_feature_identifier(feature),
                reason="unsupported_geometry",
            )

    def _load_way(self, feature: Mapping[str, Any], geometry: Mapping[str, Any]) -> None:
        way_id = feature.get(self._mapping.id)
        if not _is_int(way_id):
            raise MapLoadError(
                "way id must be an integer",
                feature_id=_feature_identifier(feature, self._mapping.id),
                reason="invalid_way_id",
            )
        if way_id in self._seen_way_ids:
            raise MapLoadError(
                f"duplicate way id {way_id}", feature_id=way_id, reason="duplicate_way_id"
            )
        coordinates = self._parse_coordinates(geometry, way_id)
        osm_nodes = self._parse_osm_nodes(feature, way_id, len(coordinates))
        properties = _properties(feature)
        direction = self._parse_direction(properties, way_id)
        name = self._parse_name(properties, way_id)
        width_m = self._parse_width(properties, way_id)
        slope_pct = self._parse_slope(properties, way_id)
        node_ids = self._resolve_nodes(way_id, coordinates, osm_nodes)
        for index in range(len(coordinates) - 1):
            if coordinates[index] == coordinates[index + 1]:
                self._diagnostics.append(
                    Diagnostic(
                        code="degenerate_segment",
                        message=f"way {way_id} has identical vertices {index} and {index + 1}",
                        severity=Severity.WARNING,
                        feature_id=way_id,
                    )
                )
        way = Way(
            way_id=way_id,
            name=name,
            direction=direction,
            width_m=width_m,
            slope_pct=slope_pct,
            coordinates=coordinates,
            osm_nodes=osm_nodes,
            node_ids=node_ids,
        )
        self._ways[way_id] = way
        self._seen_way_ids.add(way_id)
        self._add_edges(way)
        if direction is Direction.UNKNOWN:
            self._diagnostics.append(
                Diagnostic(
                    code="unknown_direction_way",
                    message=f"way {way_id} has unknown direction and is view only",
                    severity=Severity.INFO,
                    feature_id=way_id,
                )
            )

    def _parse_coordinates(
        self, geometry: Mapping[str, Any], way_id: int
    ) -> tuple[Coordinate, ...]:
        raw = geometry.get("coordinates")
        if not isinstance(raw, list) or len(raw) < 2:
            raise MapLoadError(
                f"way {way_id} must have at least two vertices",
                feature_id=way_id,
                reason="invalid_geometry",
            )
        coordinates: list[Coordinate] = []
        for vertex in raw:
            if not is_finite_coordinate(vertex):
                raise MapLoadError(
                    f"way {way_id} has an invalid coordinate",
                    feature_id=way_id,
                    reason="invalid_coordinate",
                )
        coordinates.extend((float(vertex[0]), float(vertex[1])) for vertex in raw)
        return tuple(coordinates)

    def _parse_osm_nodes(
        self, feature: Mapping[str, Any], way_id: int, vertex_count: int
    ) -> tuple[int | None, ...]:
        raw = feature.get(self._mapping.osm_nodes)
        if not isinstance(raw, list):
            raise MapLoadError(
                f"way {way_id} osm_nodes must be a list",
                feature_id=way_id,
                reason="invalid_osm_nodes",
            )
        if len(raw) != vertex_count:
            raise MapLoadError(
                f"way {way_id} osm_nodes length does not match coordinates",
                feature_id=way_id,
                reason="osm_nodes_length_mismatch",
            )
        for item in raw:
            if item is not None and not _is_int(item):
                raise MapLoadError(
                    f"way {way_id} osm_nodes entry must be int or null",
                    feature_id=way_id,
                    reason="invalid_osm_nodes",
                )
        return tuple(raw)

    def _parse_direction(
        self, properties: Mapping[str, Any], way_id: int
    ) -> Direction:
        raw = properties.get(self._mapping.direction, _MISSING)
        if raw is _MISSING:
            return self._config.default_direction
        if not isinstance(raw, str) or raw not in _DIRECTIONS:
            raise MapLoadError(
                f"way {way_id} has an unknown direction {raw!r}",
                feature_id=way_id,
                reason="unknown_direction",
            )
        return _DIRECTIONS[raw]

    def _parse_name(self, properties: Mapping[str, Any], way_id: int) -> str | None:
        raw = properties.get(self._mapping.name)
        if raw is not None and not isinstance(raw, str):
            raise MapLoadError(
                f"way {way_id} name must be a string or null",
                feature_id=way_id,
                reason="invalid_name",
            )
        return raw

    def _parse_width(self, properties: Mapping[str, Any], way_id: int) -> float | None:
        raw = properties.get(self._mapping.width)
        if raw is None:
            return self._config.default_width_m
        if not _finite_number(raw) or raw <= 0:
            raise MapLoadError(
                f"way {way_id} width_m must be a positive finite number",
                feature_id=way_id,
                reason="invalid_width",
            )
        return float(raw)

    def _parse_slope(self, properties: Mapping[str, Any], way_id: int) -> float | None:
        raw = properties.get(self._mapping.slope)
        if raw is None:
            return None
        if not _finite_number(raw):
            raise MapLoadError(
                f"way {way_id} slope_pct must be a finite number",
                feature_id=way_id,
                reason="invalid_slope",
            )
        return float(raw)

    def _resolve_nodes(
        self,
        way_id: int,
        coordinates: tuple[Coordinate, ...],
        osm_nodes: tuple[int | None, ...],
    ) -> tuple[NodeId, ...]:
        node_ids: list[NodeId] = []
        for index, coordinate in enumerate(coordinates):
            osm_id = osm_nodes[index]
            if osm_id is None:
                node_id: NodeId = local_node_id(way_id, index)
                self._register_node(node_id, coordinate, None, way_id, index)
            else:
                first = self._osm_coordinates.get(osm_id)
                if first is None:
                    self._osm_coordinates[osm_id] = coordinate
                    node_id = osm_id
                    self._register_node(node_id, coordinate, osm_id, way_id, index)
                elif first == coordinate:
                    node_id = osm_id
                    self._register_node(node_id, coordinate, osm_id, way_id, index)
                else:
                    node_id = local_node_id(way_id, index)
                    self._diagnostics.append(
                        Diagnostic(
                            code="inconsistent_node_coordinates",
                            message=(
                                f"OSM node {osm_id} appears at conflicting coordinates; "
                                f"way {way_id} vertex {index} stays local"
                            ),
                            severity=Severity.ERROR,
                            feature_id=way_id,
                        )
                    )
                    self._register_node(node_id, coordinate, None, way_id, index)
            node_ids.append(node_id)
        return tuple(node_ids)

    def _register_node(
        self,
        node_id: NodeId,
        coordinate: Coordinate,
        osm_node_id: int | None,
        way_id: int,
        vertex_index: int,
    ) -> None:
        record = self._nodes.get(node_id)
        if record is None:
            record = _NodeRecord(coordinate, osm_node_id)
            self._nodes[node_id] = record
        record.refs.append(VertexRef(way_id, vertex_index))

    def _build_nodes(self) -> dict[NodeId, Node]:
        return {
            node_id: Node(
                node_id=node_id,
                coordinates=record.coordinates,
                osm_node_id=record.osm_node_id,
                refs=tuple(record.refs),
            )
            for node_id, record in self._nodes.items()
        }

    def _add_edges(self, way: Way) -> None:
        for index in range(way.vertex_count - 1):
            start = way.coordinates[index]
            end = way.coordinates[index + 1]
            length = haversine_m(start, end)
            forward = Edge(
                key=EdgeKey(way.way_id, index, index + 1),
                way_id=way.way_id,
                from_node=way.node_ids[index],
                to_node=way.node_ids[index + 1],
                geometry=(start, end),
                length_m=length,
                name=way.name,
                direction=way.direction,
                width_m=way.width_m,
                road_slope_pct=way.slope_pct,
                slope_pct=way.slope_pct,
            )
            reverse = Edge(
                key=EdgeKey(way.way_id, index + 1, index),
                way_id=way.way_id,
                from_node=way.node_ids[index + 1],
                to_node=way.node_ids[index],
                geometry=(end, start),
                length_m=length,
                name=way.name,
                direction=way.direction,
                width_m=way.width_m,
                road_slope_pct=way.slope_pct,
                slope_pct=None if way.slope_pct is None else -way.slope_pct,
            )
            if way.direction is Direction.BOTH or way.direction is Direction.UNKNOWN:
                candidates = (forward, reverse)
            elif way.direction is Direction.FORWARD:
                candidates = (forward,)
            else:
                candidates = (reverse,)
            for edge in candidates:
                if edge.key in self._edges:
                    raise MapLoadError(
                        f"duplicate edge {tuple(edge.key)!r}",
                        feature_id=way.way_id,
                        reason="duplicate_edge",
                    )
                self._edges[edge.key] = edge

    def _load_signal(self, feature: Mapping[str, Any], geometry: Mapping[str, Any]) -> None:
        properties = _properties(feature)
        object_id = properties.get("object_id")
        if not isinstance(object_id, str) or not object_id:
            raise MapLoadError(
                "signal object_id must be a non-empty string",
                feature_id=_feature_identifier(feature),
                reason="invalid_object_id",
            )
        if object_id in self._seen_signal_ids:
            raise MapLoadError(
                f"duplicate signal id {object_id!r}",
                feature_id=object_id,
                reason="duplicate_signal_id",
            )
        raw_coordinates = geometry.get("coordinates")
        if not isinstance(raw_coordinates, (list, tuple)) or not is_finite_coordinate(
            raw_coordinates
        ):
            raise MapLoadError(
                f"signal {object_id!r} has an invalid coordinate",
                feature_id=object_id,
                reason="invalid_coordinate",
            )
        coordinate: Coordinate = (
            float(raw_coordinates[0]),
            float(raw_coordinates[1]),
        )
        self._signals[object_id] = Signal(
            object_id=object_id,
            name=_optional_str(properties.get("name")),
            kind=_optional_str(properties.get("kind")),
            coordinates=coordinate,
            links=self._parse_links(properties.get("links"), object_id),
            timings=self._parse_timings(properties.get("timings"), object_id),
        )
        self._seen_signal_ids.add(object_id)

    def _parse_links(self, raw: object, object_id: str) -> tuple[SignalLink, ...]:
        if raw is None:
            return ()
        if not isinstance(raw, list):
            raise MapLoadError(
                f"signal {object_id!r} links must be a list",
                feature_id=object_id,
                reason="invalid_signal_link",
            )
        links: list[SignalLink] = []
        for entry in raw:
            if not isinstance(entry, dict):
                raise MapLoadError(
                    f"signal {object_id!r} link must be an object",
                    feature_id=object_id,
                    reason="invalid_signal_link",
                )
            osm_node_id = entry.get("osm_node_id")
            if not _is_int(osm_node_id):
                raise MapLoadError(
                    f"signal {object_id!r} link osm_node_id must be an integer",
                    feature_id=object_id,
                    reason="invalid_signal_link",
                )
            raw_roads = entry.get("roads")
            if not isinstance(raw_roads, list):
                raise MapLoadError(
                    f"signal {object_id!r} link roads must be a list",
                    feature_id=object_id,
                    reason="invalid_signal_link",
                )
            roads: list[SignalRoad] = []
            for road in raw_roads:
                if not isinstance(road, dict):
                    raise MapLoadError(
                        f"signal {object_id!r} road must be an object",
                        feature_id=object_id,
                        reason="invalid_signal_link",
                    )
                osm_way_id = road.get("osm_way_id")
                if not _is_int(osm_way_id):
                    raise MapLoadError(
                        f"signal {object_id!r} road osm_way_id must be an integer",
                        feature_id=object_id,
                        reason="invalid_signal_link",
                    )
                roads.append(SignalRoad(osm_way_id=osm_way_id))
            links.append(SignalLink(osm_node_id=osm_node_id, roads=tuple(roads)))
        return tuple(links)

    def _parse_timings(self, raw: object, object_id: str) -> tuple[SignalTiming, ...]:
        if raw is None:
            return ()
        if not isinstance(raw, list):
            raise MapLoadError(
                f"signal {object_id!r} timings must be a list",
                feature_id=object_id,
                reason="invalid_signal_timing",
            )
        timings: list[SignalTiming] = []
        for entry in raw:
            if not isinstance(entry, dict):
                raise MapLoadError(
                    f"signal {object_id!r} timing must be an object",
                    feature_id=object_id,
                    reason="invalid_signal_timing",
                )
            approach_way_id = entry.get("approach_way_id")
            timings.append(
                SignalTiming(
                    movement=_optional_str(entry.get("movement")),
                    green_s=_optional_finite(entry.get("green_s")),
                    source_url=_optional_str(entry.get("source_url")),
                    status=_optional_str(entry.get("status")),
                    approach_way_id=approach_way_id if _is_int(approach_way_id) else None,
                    published_at=_optional_str(entry.get("published_at")),
                )
            )
        return tuple(timings)

    def _load_restriction(self, relation: object) -> None:
        if not isinstance(relation, dict):
            self._diagnostics.append(
                Diagnostic(
                    code="invalid_relation",
                    message="turn restriction entry is not an object",
                    severity=Severity.WARNING,
                )
            )
            return
        relation_id = relation.get("id")
        if not _is_int(relation_id):
            self._diagnostics.append(
                Diagnostic(
                    code="invalid_relation_id",
                    message="turn restriction id must be an integer",
                    severity=Severity.WARNING,
                )
            )
            return
        if relation_id in self._seen_relation_ids:
            self._diagnostics.append(
                Diagnostic(
                    code="duplicate_relation_id",
                    message=f"duplicate turn restriction relation {relation_id}",
                    severity=Severity.WARNING,
                    relation_id=relation_id,
                )
            )
            return
        self._seen_relation_ids.add(relation_id)
        restriction = self._parse_restriction(relation_id, relation)
        self._restrictions.append(restriction)
        if restriction.status is not RestrictionStatus.APPLIED:
            code = _RESTRICTION_DIAGNOSTIC_CODES[restriction.status]
            self._diagnostics.append(
                Diagnostic(
                    code=code,
                    message=(
                        f"turn restriction {relation_id} {restriction.status.value}: "
                        f"{restriction.reason}"
                    ),
                    severity=Severity.WARNING,
                    relation_id=relation_id,
                )
            )

    def _parse_restriction(
        self, relation_id: int, relation: Mapping[str, Any]
    ) -> Restriction:
        tags = relation.get("tags")
        tags = tags if isinstance(tags, dict) else {}
        resolution = self._resolve_members(relation.get("members"))
        kind, restriction_text, tag_problem = _restriction_kind(tags)
        status = resolution.status
        reason = resolution.reason
        if status is None:
            if tag_problem is not None:
                status = RestrictionStatus.IGNORED
                reason = tag_problem
            else:
                status, reason = self._bind(resolution)
        return Restriction(
            relation_id=relation_id,
            kind=kind,
            restriction=restriction_text,
            from_way_id=resolution.from_way_id,
            to_way_id=resolution.to_way_id,
            via_node_id=resolution.via_node_id,
            via_way_id=resolution.via_way_id,
            status=status,
            reason=reason,
        )

    def _resolve_members(self, members: object) -> _MemberResolution:
        if not isinstance(members, list):
            return _MemberResolution(
                status=RestrictionStatus.UNSUPPORTED, reason="unsupported_members"
            )
        from_refs: list[int] = []
        from_types: list[int] = []
        to_refs: list[int] = []
        to_types: list[int] = []
        via_refs: list[int] = []
        via_types: list[int] = []
        for member in members:
            if not isinstance(member, (list, tuple)) or len(member) != 3:
                return _MemberResolution(
                    status=RestrictionStatus.UNSUPPORTED, reason="unsupported_members"
                )
            role, ref, member_type = member
            if not isinstance(role, str) or not _is_int(ref) or not _is_int(member_type):
                return _MemberResolution(
                    status=RestrictionStatus.UNSUPPORTED, reason="unsupported_members"
                )
            if role == "from":
                from_refs.append(ref)
                from_types.append(member_type)
            elif role == "to":
                to_refs.append(ref)
                to_types.append(member_type)
            elif role == "via":
                via_refs.append(ref)
                via_types.append(member_type)
        resolution = _MemberResolution(
            from_way_id=(
                from_refs[0] if len(from_refs) == 1 and from_types[0] == 1 else None
            ),
            to_way_id=to_refs[0] if len(to_refs) == 1 and to_types[0] == 1 else None,
        )
        if len(via_refs) == 1 and via_types[0] in (0, 1):
            if via_types[0] == 0:
                resolution.via_node_id = via_refs[0]
            else:
                resolution.via_way_id = via_refs[0]
        if not from_refs or not to_refs:
            resolution.status = RestrictionStatus.UNSUPPORTED
            resolution.reason = "missing_from_or_to"
            return resolution
        if len(via_refs) > 1:
            resolution.status = RestrictionStatus.AMBIGUOUS
            resolution.reason = "multiple_via"
            return resolution
        if not via_refs:
            resolution.status = RestrictionStatus.UNSUPPORTED
            resolution.reason = "missing_via"
            return resolution
        if len(from_refs) > 1 or len(to_refs) > 1:
            resolution.status = RestrictionStatus.AMBIGUOUS
            resolution.reason = "ambiguous_members"
            return resolution
        if from_types[0] != 1 or to_types[0] != 1 or via_types[0] not in (0, 1):
            resolution.status = RestrictionStatus.UNSUPPORTED
            resolution.reason = "unsupported_members"
            return resolution
        return resolution

    def _bind(self, resolution: _MemberResolution) -> tuple[RestrictionStatus, str | None]:
        if resolution.from_way_id not in self._ways:
            return RestrictionStatus.UNBOUND, "from_way_missing"
        if resolution.to_way_id not in self._ways:
            return RestrictionStatus.UNBOUND, "to_way_missing"
        if resolution.via_node_id is not None:
            record = self._nodes.get(resolution.via_node_id)
            if record is None or record.osm_node_id is None:
                return RestrictionStatus.UNBOUND, "via_node_missing"
        if resolution.via_way_id is not None and resolution.via_way_id not in self._ways:
            return RestrictionStatus.UNBOUND, "via_way_missing"
        return RestrictionStatus.APPLIED, None


def _parse_json(raw: bytes) -> object:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise MapLoadError("map file is not valid UTF-8", reason="invalid_encoding") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise MapLoadError("map file is not valid JSON", reason="invalid_json") from None


def _restriction_kind(
    tags: Mapping[str, Any],
) -> tuple[RestrictionKind | None, str | None, str | None]:
    raw = tags.get("restriction")
    if not isinstance(raw, str):
        return None, None, "missing_restriction_tag"
    if raw.startswith("no_"):
        return RestrictionKind.NO, raw, None
    if raw.startswith("only_"):
        return RestrictionKind.ONLY, raw, None
    return None, raw, "unknown_restriction"


def load_map(
    path: str | Path, *, config: MapImportConfig | None = None
) -> MapData:
    """Load and validate the GeoJSON snapshot stored at ``path``.

    The file bytes are read once, hashed with SHA-256 and decoded as UTF-8.
    Validation failures raise :class:`MapLoadError` with a stable ``reason`` and,
    where applicable, the offending ``feature_id``. Non-fatal observations are
    returned in :attr:`MapData.diagnostics`.

    Passing ``config`` overrides the property names and the fallback values used
    for absent road attributes; omitting it keeps the historical behaviour.
    """
    return _Loader(config).load(path)
