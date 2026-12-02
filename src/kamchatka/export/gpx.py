"""GPX 1.1 export: one track file per vehicle.

The guide asks for a navigation-ready file for each driver. Every file holds a
single ``<trk>`` named after the vehicle id and a single ``<trkseg>`` whose
``<trkpt>`` elements follow the route in travel order. Coordinates come from
:meth:`kamchatka.export.geojson.VehicleRoute.coordinates`, which joins the step
geometries without duplicating shared joints.

Only the standard library is used (``xml.etree.ElementTree``). The ``<trkpt>``
elements carry no timestamps because the route model stores seconds from the
start of the route rather than absolute calendar times.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .geojson import ExportError, RouteSource, VehicleRoute, coerce_routes

__all__ = [
    "GPX_NAMESPACE",
    "to_gpx_text",
    "write_gpx_files",
]

GPX_NAMESPACE = "http://www.topografix.com/GPX/1/1"
"""Official GPX 1.1 XML namespace."""

_CREATOR = "kamchatka"
_UNSAFE_FILENAME = re.compile(r"[^A-Za-z0-9._-]+")
_COORDINATE_PRECISION = 7


def _tag(name: str) -> str:
    return f"{{{GPX_NAMESPACE}}}{name}"


def _format_coordinate(value: float) -> str:
    return f"{value:.{_COORDINATE_PRECISION}f}"


def to_gpx_text(vehicle_route: VehicleRoute, *, creator: str = _CREATOR) -> str:
    """Render one vehicle route as a GPX 1.1 document."""
    points = vehicle_route.coordinates()
    if not points:
        raise ExportError(f"vehicle {vehicle_route.vehicle_id!r} has no track points")

    root = ET.Element(_tag("gpx"), {"version": "1.1", "creator": creator})
    track = ET.SubElement(root, _tag("trk"))
    ET.SubElement(track, _tag("name")).text = vehicle_route.vehicle_id
    segment = ET.SubElement(track, _tag("trkseg"))
    for lon, lat in points:
        ET.SubElement(
            segment,
            _tag("trkpt"),
            {"lat": _format_coordinate(lat), "lon": _format_coordinate(lon)},
        )

    ET.register_namespace("", GPX_NAMESPACE)
    body = ET.tostring(root, encoding="unicode")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{body}\n'


def _safe_stem(vehicle_id: str) -> str:
    stem = _UNSAFE_FILENAME.sub("_", vehicle_id).strip("._")
    return stem or "vehicle"


def write_gpx_files(
    routes: RouteSource,
    directory: str | Path,
    *,
    creator: str = _CREATOR,
) -> tuple[Path, ...]:
    """Write one ``<vehicle>.gpx`` file per vehicle and return their paths."""
    route_list = coerce_routes(routes)
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    used: set[str] = set()
    for route in route_list:
        stem = _safe_stem(route.vehicle_id)
        candidate = stem
        suffix = 1
        while candidate in used:
            candidate = f"{stem}-{suffix}"
            suffix += 1
        used.add(candidate)
        path = target / f"{candidate}.gpx"
        path.write_text(to_gpx_text(route, creator=creator), encoding="utf-8")
        written.append(path)
    return tuple(written)
