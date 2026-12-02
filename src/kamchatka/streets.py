"""Street-level clustering over the loaded road graph.

The map snapshot stores OSM ways, each carrying a street ``name``. A street in
Khabarovsk is usually split into many ways (one per block between junctions),
so "the whole of Lenin street" is a *set of ways sharing one exact name*.

This module indexes the graph by that exact name, exposes a handful of curated
clusters (presets) and turns a set of street names into the immutable
:class:`~kamchatka.exact.Task` objects the fleet planner consumes. It is pure:
it never mutates the graph and it does not need PyVRP.

Geometry note: the curated presets are *whole streets*, not geometric boxes.
The five modelled streets have non-overlapping longitude ranges, so "between X
and Y" cannot describe one block; every preset therefore selects complete
streets by their exact OSM name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from .exact import Task
from .geometry import haversine_m, length_m
from .graph import RoadGraph
from .model import Coordinate, Direction, SpanRef, VertexRef, Way

__all__ = [
    "PRESET_CLUSTERS",
    "ClusterSummary",
    "StreetIndex",
    "StreetInfo",
    "preset_clusters",
]

_BBox = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class StreetInfo:
    """Aggregate view of every way that carries one exact street name."""

    name: str
    way_count: int
    segment_count: int
    length_m: float
    bounds: _BBox

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "way_count": self.way_count,
            "segment_count": self.segment_count,
            "length_m": self.length_m,
            "bounds": list(self.bounds),
        }


@dataclass(frozen=True, slots=True)
class ClusterSummary:
    """What :meth:`StreetIndex.build_tasks` produced for one cluster request."""

    tasks: tuple[Task, ...]
    depot: VertexRef
    geometry: tuple[Coordinate, ...]
    segments: tuple[tuple[Coordinate, ...], ...]
    total_length_m: float

    @property
    def task_count(self) -> int:
        return len(self.tasks)


# Exact OSM names as they appear in ``data/input/khabarovsk.geojson``.
PRESET_CLUSTERS: Final[Mapping[str, tuple[str, ...]]] = {
    "lenina": ("улица Ленина",),
    "serysheva": ("улица Серышева",),
    "leningradskaya": ("Ленинградская улица",),
    "zaparina": ("улица Запарина",),
    "kalinina": ("улица Калинина",),
    "center": (
        "улица Ленина",
        "Ленинградская улица",
        "улица Серышева",
        "улица Запарина",
        "улица Калинина",
    ),
}


def preset_clusters() -> tuple[dict[str, object], ...]:
    """Curated clusters as JSON-ready records, ordered for stable display."""
    records: list[dict[str, object]] = []
    for cluster_id, streets in PRESET_CLUSTERS.items():
        records.append(
            {
                "cluster_id": cluster_id,
                "streets": list(streets),
                "label": _cluster_label(cluster_id),
            }
        )
    return tuple(records)


def _cluster_label(cluster_id: str) -> str:
    labels = {
        "lenina": "Ленина",
        "serysheva": "Серышева",
        "leningradskaya": "Ленинградская",
        "zaparina": "Запарина",
        "kalinina": "Калинина",
        "center": "Центр (5 улиц)",
    }
    return labels.get(cluster_id, cluster_id)


class StreetIndex:
    """Index of the loaded graph grouped by exact street name."""

    def __init__(self, graph: RoadGraph) -> None:
        self._graph = graph
        self._info: dict[str, StreetInfo] | None = None

    # ------------------------------------------------------------------ index

    def _street_info(self) -> dict[str, StreetInfo]:
        cached = self._info
        if cached is not None:
            return cached
        bounds: dict[str, list[float]] = {}
        way_count: dict[str, int] = {}
        segment_count: dict[str, int] = {}
        total: dict[str, float] = {}
        for way in self._graph.ways.values():
            name = way.name
            if not name:
                continue
            way_count[name] = way_count.get(name, 0) + 1
            segment_count[name] = segment_count.get(name, 0) + max(
                0, way.vertex_count - 1
            )
            total[name] = total.get(name, 0.0) + length_m(way.coordinates)
            west = bounds.get(name)
            for longitude, latitude in way.coordinates:
                if west is None:
                    bounds[name] = [longitude, latitude, longitude, latitude]
                    west = bounds[name]
                else:
                    if longitude < west[0]:
                        west[0] = longitude
                    if latitude < west[1]:
                        west[1] = latitude
                    if longitude > west[2]:
                        west[2] = longitude
                    if latitude > west[3]:
                        west[3] = latitude
        info: dict[str, StreetInfo] = {}
        for name in way_count:
            box = bounds[name]
            info[name] = StreetInfo(
                name=name,
                way_count=way_count[name],
                segment_count=segment_count[name],
                length_m=total[name],
                bounds=(box[0], box[1], box[2], box[3]),
            )
        self._info = info
        return info

    def list_streets(self) -> tuple[StreetInfo, ...]:
        """Every named street, sorted by name for stable output."""
        return tuple(self._street_info()[name] for name in sorted(self._street_info()))

    def known_names(self) -> frozenset[str]:
        return frozenset(self._street_info())

    def resolve_names(
        self,
        *,
        cluster_id: str | None = None,
        streets: Sequence[str] | None = None,
    ) -> tuple[str, ...]:
        """Validate a cluster request and return the exact street names.

        Either ``cluster_id`` (a preset key) or ``streets`` (explicit exact
        names) must be supplied. Unknown names raise :class:`KeyError` so the
        API layer can map them onto a ``400 invalid_cluster`` response.
        """
        if cluster_id is not None:
            if cluster_id not in PRESET_CLUSTERS:
                raise KeyError(cluster_id)
            return PRESET_CLUSTERS[cluster_id]
        if not streets:
            raise KeyError("empty")
        known = self._street_info()
        resolved: list[str] = []
        for name in streets:
            if name not in known:
                raise KeyError(name)
            if name not in resolved:
                resolved.append(name)
        return tuple(resolved)

    # ------------------------------------------------------------------ tasks

    def ways_for(
        self,
        streets: Sequence[str],
        bbox: _BBox | None = None,
    ) -> tuple[tuple[int, Way], ...]:
        """Ways whose exact name is in ``streets`` and, optionally, in ``bbox``.

        ``bbox`` is ``(west, south, east, north)`` and is inclusive; a way is
        kept when any of its vertices falls inside the box.
        """
        wanted = frozenset(streets)
        selected: list[tuple[int, Way]] = []
        for way_id, way in self._graph.ways.items():
            if not way.name or way.name not in wanted:
                continue
            if bbox is not None and not _way_touches_bbox(way, bbox):
                continue
            selected.append((way_id, way))
        return tuple(selected)

    def build_tasks(
        self,
        streets: Sequence[str],
        bbox: _BBox | None = None,
    ) -> ClusterSummary:
        """Turn a set of street names into fleet tasks plus a depot.

        One task is emitted per whole way when the directed span from one end to
        the other resolves; a way that cannot be traversed in one piece falls
        back to its individual adjacent segments. Ways with an unknown driving
        direction are skipped. The depot is the vertex nearest the centroid of
        every vertex in the cluster.
        """
        selected = self.ways_for(streets, bbox)
        tasks: list[Task] = []
        geometry: list[Coordinate] = []
        segments: list[tuple[Coordinate, ...]] = []
        total_length = 0.0
        for way_id, way in selected:
            span_refs = self._span_refs(way_id, way)
            for span_ref in span_refs:
                try:
                    span = self._graph.resolve_span(
                        span_ref.way_id, span_ref.from_vertex, span_ref.to_vertex
                    )
                except Exception:  # InvalidSpanError and friends: skip this piece
                    continue
                tasks.append(Task(task_id=f"task-{len(tasks) + 1}", span=span_ref))
                geometry.extend(span.geometry)
                segments.append(tuple(span.geometry))
                total_length += span.length_m
        depot = self._depot(selected)
        return ClusterSummary(
            tasks=tuple(tasks),
            depot=depot,
            geometry=tuple(geometry),
            segments=tuple(segments),
            total_length_m=total_length,
        )

    def _span_refs(self, way_id: int, way: Way) -> tuple[SpanRef, ...]:
        """Directed whole-way span first, adjacent-pair fallback second."""
        last = way.vertex_count - 1
        if last < 1:
            return ()
        if way.direction is Direction.UNKNOWN:
            return ()
        if way.direction is Direction.REVERSE:
            whole = SpanRef(way_id, last, 0)
            pairs = tuple(
                SpanRef(way_id, index, index - 1) for index in range(last, 0, -1)
            )
        else:  # FORWARD or BOTH
            whole = SpanRef(way_id, 0, last)
            pairs = tuple(SpanRef(way_id, index, index + 1) for index in range(last))
        if self._resolves(whole):
            return (whole,)
        return pairs

    def alternate_span_ref(self, span_ref: SpanRef) -> SpanRef | None:
        """The reverse direction of a two-way span, or ``None`` when impossible.

        One-way ways have exactly one legal direction, so they cannot be
        flipped. Two-way ways can, and the planner uses the alternative when
        the nominal direction cannot be entered from the depot because of a
        turn restriction.
        """
        try:
            way = self._graph.get_way(span_ref.way_id)
        except Exception:  # UnknownWayError: nothing to reverse
            return None
        if way.direction is not Direction.BOTH:
            return None
        reverse = SpanRef(span_ref.way_id, span_ref.to_vertex, span_ref.from_vertex)
        return reverse if self._resolves(reverse) else None

    def _resolves(self, span_ref: SpanRef) -> bool:
        try:
            self._graph.resolve_span(
                span_ref.way_id, span_ref.from_vertex, span_ref.to_vertex
            )
        except Exception:
            return False
        return True

    def _depot(self, selected: Sequence[tuple[int, Way]]) -> VertexRef:
        """Vertex closest to the cluster centroid, or the first vertex available."""
        vertices: list[tuple[int, int, Coordinate]] = []
        for way_id, way in selected:
            for index, coordinate in enumerate(way.coordinates):
                vertices.append((way_id, index, coordinate))
        if not vertices:
            raise ValueError("cluster contains no traversable vertices")
        lon = sum(c[0] for _, _, c in vertices) / len(vertices)
        lat = sum(c[1] for _, _, c in vertices) / len(vertices)
        centroid: Coordinate = (lon, lat)
        way_id, index, _ = min(
            vertices, key=lambda item: haversine_m(centroid, item[2])
        )
        return VertexRef(way_id, index)


def _way_touches_bbox(way: Way, bbox: _BBox) -> bool:
    west, south, east, north = bbox
    for longitude, latitude in way.coordinates:
        if west <= longitude <= east and south <= latitude <= north:
            return True
    return False
