"""Declarative ``MapData`` builders for routing tests.

The real loader is deliberately not used here: every test states which lines,
nodes, edges and restrictions exist, and this module turns that description
into a consistent :class:`MapData` snapshot. That keeps the routing tests
independent from GeoJSON parsing and from the loader's diagnostics.

Conventions mirror the loader for one map version:

* ``osm_nodes`` default to ``None`` for every vertex, so each vertex becomes a
  local node keyed by ``local_node_id(way_id, vertex_index)`` and stays joined
  only to its own line. Pass explicit OSM IDs to build intersections.
* ``forward`` lines get one directed edge per segment in coordinate order,
  ``reverse`` lines get the opposite direction, ``both`` and ``unknown`` get
  both directions. ``unknown`` edges exist for viewing but are not traversable.
* ``road_slope_pct`` is inherited from the line for every atomic edge and
  ``slope_pct`` is signed by the travel direction; ``None`` stays ``None``.
* Two ways that mention the same OSM ID share one node. Reusing an OSM ID on a
  different coordinate is rejected, because the loader would not build a
  connection from conflicting positions.

``build()`` wraps the mappings in :class:`MappingProxyType` and uses a synthetic
path and a placeholder hash, so nothing here touches the real map snapshot.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType

from kamchatka.geometry import haversine_m
from kamchatka.model import (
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

SYNTHETIC_PATH = Path("synthetic.geojson")
SYNTHETIC_SHA256 = "0" * 64


def _direction(value: Direction | str) -> Direction:
    return value if isinstance(value, Direction) else Direction(value)


class MapBuilder:
    """Small mutable builder that produces one immutable ``MapData``."""

    def __init__(self) -> None:
        self._ways: dict[int, Way] = {}
        self._nodes: dict[NodeId, Node] = {}
        self._edges: dict[EdgeKey, Edge] = {}
        self._signals: dict[str, Signal] = {}
        self._restrictions: list[Restriction] = []
        self._diagnostics: list[Diagnostic] = []

    # ---------------------------------------------------------------- content

    def way(
        self,
        way_id: int,
        coordinates: Sequence[Coordinate],
        *,
        direction: Direction | str = Direction.BOTH,
        osm_nodes: Sequence[int | None] | None = None,
        name: str | None = None,
        width_m: float | None = 6.0,
        slope_pct: float | None = None,
    ) -> MapBuilder:
        """Add a road line and every directed edge its direction implies."""
        direction = _direction(direction)
        coords = tuple((float(lon), float(lat)) for lon, lat in coordinates)
        if osm_nodes is None:
            osm_nodes = (None,) * len(coords)
        elif len(osm_nodes) != len(coords):
            raise ValueError(f"way {way_id}: osm_nodes and coordinates differ in length")

        node_ids: list[NodeId] = []
        for index, osm_node in enumerate(osm_nodes):
            node_id: NodeId = (
                local_node_id(way_id, index) if osm_node is None else int(osm_node)
            )
            node_ids.append(node_id)
            self._add_node(node_id, osm_node, coords[index], VertexRef(way_id, index))

        way = Way(
            way_id=way_id,
            name=name,
            direction=direction,
            width_m=width_m,
            slope_pct=slope_pct,
            coordinates=coords,
            osm_nodes=tuple(osm_nodes),
            node_ids=tuple(node_ids),
        )
        if way_id in self._ways:
            raise ValueError(f"way {way_id} already exists")
        self._ways[way_id] = way

        for index in range(len(coords) - 1):
            segment = (coords[index], coords[index + 1])
            length = haversine_m(segment[0], segment[1])
            if direction in (Direction.BOTH, Direction.FORWARD, Direction.UNKNOWN):
                self._add_edge(
                    way=way,
                    key=EdgeKey(way_id, index, index + 1),
                    start=node_ids[index],
                    end=node_ids[index + 1],
                    geometry=segment,
                    length=length,
                    slope=slope_pct,
                )
            if direction in (Direction.BOTH, Direction.REVERSE, Direction.UNKNOWN):
                self._add_edge(
                    way=way,
                    key=EdgeKey(way_id, index + 1, index),
                    start=node_ids[index + 1],
                    end=node_ids[index],
                    geometry=(segment[1], segment[0]),
                    length=length,
                    slope=None if slope_pct is None else -slope_pct,
                )
        return self

    def signal(
        self,
        object_id: str,
        coordinates: Coordinate,
        *,
        name: str | None = None,
        kind: str | None = "intersection",
        links: Sequence[SignalLink] = (),
        timings: Sequence[SignalTiming] = (),
    ) -> MapBuilder:
        """Add a traffic signal record; it never affects routing cost."""
        if object_id in self._signals:
            raise ValueError(f"signal {object_id!r} already exists")
        self._signals[object_id] = Signal(
            object_id=object_id,
            name=name,
            kind=kind,
            coordinates=(float(coordinates[0]), float(coordinates[1])),
            links=tuple(links),
            timings=tuple(timings),
        )
        return self

    def restriction(
        self,
        relation_id: int,
        restriction: str | None,
        *,
        from_way: int | None = None,
        to_way: int | None = None,
        via_node: int | None = None,
        via_way: int | None = None,
        kind: RestrictionKind | None = None,
        status: RestrictionStatus = RestrictionStatus.APPLIED,
        reason: str | None = None,
    ) -> MapBuilder:
        """Add a turn restriction record with an explicit loading outcome."""
        if kind is None and restriction is not None:
            if restriction.startswith("no_"):
                kind = RestrictionKind.NO
            elif restriction.startswith("only_"):
                kind = RestrictionKind.ONLY
        self._restrictions.append(
            Restriction(
                relation_id=relation_id,
                kind=kind,
                restriction=restriction,
                from_way_id=from_way,
                to_way_id=to_way,
                via_node_id=via_node,
                via_way_id=via_way,
                status=status,
                reason=reason,
            )
        )
        return self

    def diagnostic(
        self,
        code: str,
        message: str,
        *,
        severity: Severity = Severity.WARNING,
        feature_id: int | str | None = None,
        relation_id: int | None = None,
    ) -> MapBuilder:
        """Record one loader-style diagnostic on the snapshot."""
        self._diagnostics.append(
            Diagnostic(
                code=code,
                message=message,
                severity=severity,
                feature_id=feature_id,
                relation_id=relation_id,
            )
        )
        return self

    def build(self) -> MapData:
        """Return the immutable snapshot; call once at the end of a fixture."""
        return MapData(
            source_path=SYNTHETIC_PATH,
            sha256=SYNTHETIC_SHA256,
            ways=MappingProxyType(dict(self._ways)),
            nodes=MappingProxyType(dict(self._nodes)),
            edges=MappingProxyType(dict(self._edges)),
            signals=MappingProxyType(dict(self._signals)),
            restrictions=tuple(self._restrictions),
            diagnostics=Diagnostics(tuple(self._diagnostics)),
        )

    # --------------------------------------------------------------- internals

    def _add_node(
        self,
        node_id: NodeId,
        osm_node: int | None,
        coordinate: Coordinate,
        ref: VertexRef,
    ) -> None:
        existing = self._nodes.get(node_id)
        if existing is None:
            self._nodes[node_id] = Node(
                node_id=node_id,
                coordinates=coordinate,
                osm_node_id=osm_node,
                refs=(ref,),
            )
            return
        if existing.coordinates != coordinate:
            raise ValueError(
                f"node {node_id!r} appears at {existing.coordinates!r} and "
                f"{coordinate!r}; conflicting OSM coordinates are not connected"
            )
        if ref not in existing.refs:
            self._nodes[node_id] = Node(
                node_id=existing.node_id,
                coordinates=existing.coordinates,
                osm_node_id=existing.osm_node_id,
                refs=(*existing.refs, ref),
            )

    def _add_edge(
        self,
        *,
        way: Way,
        key: EdgeKey,
        start: NodeId,
        end: NodeId,
        geometry: tuple[Coordinate, Coordinate],
        length: float,
        slope: float | None,
    ) -> None:
        if key in self._edges:
            raise ValueError(f"edge {tuple(key)!r} already exists")
        self._edges[key] = Edge(
            key=key,
            way_id=way.way_id,
            from_node=start,
            to_node=end,
            geometry=geometry,
            length_m=length,
            name=way.name,
            direction=way.direction,
            width_m=way.width_m,
            road_slope_pct=way.slope_pct,
            slope_pct=slope,
        )


def signal_link(osm_node_id: int, way_ids: Sequence[int]) -> SignalLink:
    """Build one signal link referencing ``way_ids`` from one OSM node."""
    return SignalLink(
        osm_node_id=osm_node_id,
        roads=tuple(SignalRoad(osm_way_id=way_id) for way_id in way_ids),
    )


def timing(**fields: object) -> SignalTiming:
    """Build a partial signal timing; every field stays optional."""
    return SignalTiming(**fields)  # type: ignore[arg-type]


def simple_map() -> tuple[MapData, Mapping[int, Way]]:
    """A cross of two ``both`` lines sharing OSM node ``2`` in the centre.

    ``way 1`` runs west to east through nodes ``1-2-3``; ``way 2`` runs south
    to north through nodes ``4-2-5``. The centre node is ``2``.
    """
    builder = (
        MapBuilder()
        .way(
            1,
            [(0.000, 0.000), (0.001, 0.000), (0.002, 0.000)],
            osm_nodes=(1, 2, 3),
        )
        .way(
            2,
            [(0.001, -0.001), (0.001, 0.000), (0.001, 0.001)],
            osm_nodes=(4, 2, 5),
        )
    )
    data = builder.build()
    return data, dict(data.ways)


__all__ = [
    "SYNTHETIC_PATH",
    "SYNTHETIC_SHA256",
    "MapBuilder",
    "signal_link",
    "simple_map",
    "timing",
]
