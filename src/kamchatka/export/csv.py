"""CSV export: one row per published route step.

The header is fixed by the task guide:

``vehicle,step,kind,start_time,end_time,length_m,edge_or_field_id``

Times are seconds measured from the start of the vehicle's route (the
``start_s`` argument of :func:`kamchatka.export.geojson.coerce_routes` and the
``RouteStep.start_s``/``end_s`` fields). ``format_hhmm`` converts them by
flooring to whole minutes and padding the hour to at least two digits. Hours
are **not** wrapped modulo 24: a route that runs past midnight keeps
``24:00``, ``25:30`` and so on, because the source data does not carry a
calendar date to wrap against. A route shorter than a day therefore always
prints ``HH:MM`` with two-digit hours.

The writers accept the same sources as the GeoJSON module: a ``RunDocument``,
a ``RunResult`` plus ``vehicle_id``, a bare sequence of ``RunStep`` /
``SolutionStep`` plus ``vehicle_id``, or already-normalized ``VehicleRoute``
objects. Geometry is never needed for CSV, so ``resolver`` is optional and
only matters when the caller chooses to supply it.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Final

from .geojson import ExportError, RouteSource, SpanRefResolver, coerce_routes

__all__ = [
    "CSV_HEADER",
    "format_hhmm",
    "to_csv_text",
    "write_csv",
]

CSV_HEADER: Final = (
    "vehicle",
    "step",
    "kind",
    "start_time",
    "end_time",
    "length_m",
    "edge_or_field_id",
)
"""Exact column order required by the export contract."""


def format_hhmm(seconds: float) -> str:
    """Format non-negative seconds as ``HH:MM`` without wrapping days."""
    if seconds < 0:
        raise ExportError(f"cannot format negative time {seconds!r} as HH:MM")
    total_minutes = int(seconds // 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"


def _format_meters(value: float) -> str:
    return f"{value:.3f}"


def to_csv_text(
    source: RouteSource,
    *,
    vehicle_id: str | None = None,
    resolver: SpanRefResolver | None = None,
    start_s: float = 0.0,
) -> str:
    """Render the route steps as CSV text with a trailing newline per row."""
    routes = coerce_routes(
        source, vehicle_id=vehicle_id, resolver=resolver, start_s=start_s
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for route in routes:
        for step in sorted(route.steps, key=lambda item: item.order):
            writer.writerow(
                (
                    step.vehicle,
                    step.order,
                    step.kind.value,
                    format_hhmm(step.start_s),
                    format_hhmm(step.end_s),
                    _format_meters(step.length_m),
                    step.edge_or_field_id,
                )
            )
    return buffer.getvalue()


def write_csv(
    source: RouteSource,
    path: str | Path,
    *,
    vehicle_id: str | None = None,
    resolver: SpanRefResolver | None = None,
    start_s: float = 0.0,
) -> Path:
    """Write the CSV text to ``path`` and return the resolved path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        to_csv_text(
            source, vehicle_id=vehicle_id, resolver=resolver, start_s=start_s
        ),
        encoding="utf-8",
    )
    return target
