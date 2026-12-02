"""Route export to GeoJSON, CSV and GPX.

The package turns a calculated run into driver-facing artefacts without adding
runtime dependencies. ``geojson`` also hosts the shared normalized route model,
``csv`` renders the per-step table and ``gpx`` writes one navigation track per
vehicle.

Typical entry point::

    from kamchatka.export import to_csv_text, to_feature_collection, to_gpx_text

    collection = to_feature_collection(document, resolver=resolve_span)
    table = to_csv_text(document)
    track = to_gpx_text(vehicle_route)
"""

from __future__ import annotations

from .csv import CSV_HEADER, format_hhmm, to_csv_text, write_csv
from .geojson import (
    ExportError,
    RouteSource,
    RouteStep,
    SpanRefResolver,
    StepKind,
    VehicleRoute,
    coerce_routes,
    to_feature_collection,
    to_geojson_text,
    write_geojson,
)
from .gpx import GPX_NAMESPACE, to_gpx_text, write_gpx_files

__all__ = [
    "CSV_HEADER",
    "GPX_NAMESPACE",
    "ExportError",
    "RouteSource",
    "RouteStep",
    "SpanRefResolver",
    "StepKind",
    "VehicleRoute",
    "coerce_routes",
    "format_hhmm",
    "to_csv_text",
    "to_feature_collection",
    "to_geojson_text",
    "to_gpx_text",
    "write_csv",
    "write_geojson",
    "write_gpx_files",
]
