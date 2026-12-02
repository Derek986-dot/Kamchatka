"""GeoJSON export and the shared, geometry-aware route model for exports.

The three exporters in :mod:`kamchatka.export` all publish the same accepted
trip, so this module also hosts the normalized model (``RouteStep`` and
``VehicleRoute``) that the CSV and GPX writers consume. It is defined here
because the export package is deliberately limited to four modules.

Accepted input
--------------
The repository's own run representation is used as the source of truth:

* ``RunDocument`` — preferred, because it carries both the vehicle id
  (``scenario.vehicle.vehicle_id``) and the ordered steps (``result.steps``);
* ``RunResult`` — accepted together with an explicit ``vehicle_id``;
* a bare ``Sequence[RunStep]`` or ``Sequence[SolutionStep]`` — accepted together
  with an explicit ``vehicle_id`` (a ``SolutionStep`` uses its ``SpanRef``).

All of them are normalized into ``VehicleRoute`` instances. ``RunStep`` and
``SolutionStep`` reference a directed span by ``(way_id, from_vertex,
to_vertex)`` but do not carry coordinates, so GeoJSON and GPX need a
``SpanRefResolver`` (for example a small wrapper around
``RoadGraph.resolve_span``). CSV never needs geometry.

Times are kept in seconds from the start of the vehicle's route (``start_s``,
default ``0.0``). GeoJSON does not publish them; the CSV writer formats them.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, TypeAlias

from ..exact import SolutionStep
from ..model import Coordinate, TravelMode
from ..run import RunDocument, RunResult, RunStep

__all__ = [
    "ExportError",
    "RouteSource",
    "RouteStep",
    "SpanRefResolver",
    "StepKind",
    "VehicleRoute",
    "coerce_routes",
    "to_feature_collection",
    "to_geojson_text",
    "write_geojson",
]


class ExportError(ValueError):
    """Raised when a route cannot be exported in the requested form."""


SpanRefResolver: TypeAlias = Callable[[int, int, int], Sequence[Coordinate]]
"""Resolve ``(way_id, from_vertex, to_vertex)`` into ordered ``(lon, lat)``."""


class StepKind(StrEnum):
    """CSV/GeoJSON vocabulary for a published route step."""

    WORK = "work"
    DEADHEAD = "deadhead"


@dataclass(frozen=True, slots=True)
class RouteStep:
    """One normalized, export-ready step of a single vehicle's route."""

    vehicle: str
    order: int
    kind: StepKind
    way_id: int
    from_vertex: int
    to_vertex: int
    length_m: float
    start_s: float
    end_s: float
    geometry: tuple[Coordinate, ...] = ()
    task_id: str | None = None

    @property
    def duration_s(self) -> float:
        """Wall-clock duration of the step in seconds."""
        return self.end_s - self.start_s

    @property
    def edge_or_field_id(self) -> str:
        """Field id for a work step, otherwise the directed span id."""
        if self.kind is StepKind.WORK and self.task_id is not None:
            return self.task_id
        return f"{self.way_id}:{self.from_vertex}:{self.to_vertex}"


@dataclass(frozen=True, slots=True)
class VehicleRoute:
    """The ordered steps of one vehicle, already normalized for export."""

    vehicle_id: str
    steps: tuple[RouteStep, ...]

    def coordinates(self) -> tuple[Coordinate, ...]:
        """Join every step geometry into one ordered track without duplicates."""
        points: list[Coordinate] = []
        for step in self.steps:
            if not step.geometry:
                raise ExportError(
                    f"step {step.order} of vehicle {step.vehicle!r} has no geometry; "
                    "pass a resolver to fill it"
                )
            if points and points[-1] == step.geometry[0]:
                points.extend(step.geometry[1:])
            else:
                points.extend(step.geometry)
        return tuple(points)


RouteSource: TypeAlias = (
    RunDocument
    | RunResult
    | Sequence[RunStep]
    | Sequence[SolutionStep]
    | Sequence[VehicleRoute]
    | VehicleRoute
)


@dataclass(frozen=True, slots=True)
class _StepFacts:
    kind: StepKind
    way_id: int
    from_vertex: int
    to_vertex: int
    task_id: str | None
    length_m: float
    duration_s: float


def _parse_mode(mode: TravelMode | str) -> TravelMode:
    try:
        return mode if isinstance(mode, TravelMode) else TravelMode(mode)
    except ValueError as error:
        raise ExportError(f"unknown travel mode {mode!r}") from error


def _describe_step(step: RunStep | SolutionStep) -> _StepFacts:
    if isinstance(step, RunStep):
        way_id, from_vertex, to_vertex = step.way_id, step.from_vertex, step.to_vertex
        mode = step.mode
        task_id = step.task_id
        length_m = float(step.distance_m)
        duration_s = float(step.duration_s)
    elif isinstance(step, SolutionStep):
        ref = step.ref
        way_id, from_vertex, to_vertex = ref.way_id, ref.from_vertex, ref.to_vertex
        mode = step.mode
        task_id = step.task_id
        length_m = float(step.distance_m)
        duration_s = float(step.duration_s)
    else:
        raise ExportError(f"unsupported route step {step!r}")

    parsed_mode = _parse_mode(mode)
    kind = StepKind.WORK if parsed_mode is TravelMode.SERVICE else StepKind.DEADHEAD
    return _StepFacts(
        kind=kind,
        way_id=way_id,
        from_vertex=from_vertex,
        to_vertex=to_vertex,
        task_id=task_id,
        length_m=length_m,
        duration_s=duration_s,
    )


def _resolve_geometry(
    facts: _StepFacts,
    resolver: SpanRefResolver | None,
) -> tuple[Coordinate, ...]:
    if resolver is None:
        return ()
    try:
        resolved = resolver(facts.way_id, facts.from_vertex, facts.to_vertex)
    except Exception as error:
        raise ExportError(
            f"resolver failed for span "
            f"({facts.way_id}, {facts.from_vertex}, {facts.to_vertex})"
        ) from error
    return tuple((float(lon), float(lat)) for lon, lat in resolved)


def _steps_from_named_steps(
    steps: Sequence[RunStep | SolutionStep],
    *,
    vehicle_id: str,
    resolver: SpanRefResolver | None,
    start_s: float,
) -> tuple[RouteStep, ...]:
    clock = float(start_s)
    result: list[RouteStep] = []
    for order, step in enumerate(steps, start=1):
        facts = _describe_step(step)
        end_s = clock + facts.duration_s
        result.append(
            RouteStep(
                vehicle=vehicle_id,
                order=order,
                kind=facts.kind,
                way_id=facts.way_id,
                from_vertex=facts.from_vertex,
                to_vertex=facts.to_vertex,
                length_m=facts.length_m,
                start_s=clock,
                end_s=end_s,
                geometry=_resolve_geometry(facts, resolver),
                task_id=facts.task_id,
            )
        )
        clock = end_s
    return tuple(result)


def coerce_routes(
    source: RouteSource,
    *,
    vehicle_id: str | None = None,
    resolver: SpanRefResolver | None = None,
    start_s: float = 0.0,
) -> tuple[VehicleRoute, ...]:
    """Normalize any supported source into one or more ``VehicleRoute`` objects."""
    if isinstance(source, VehicleRoute):
        return (source,)
    if isinstance(source, RunDocument):
        name = source.scenario.vehicle.vehicle_id
        return (
            VehicleRoute(
                vehicle_id=name,
                steps=_steps_from_named_steps(
                    source.result.steps, vehicle_id=name, resolver=resolver, start_s=start_s
                ),
            ),
        )
    if isinstance(source, RunResult):
        if vehicle_id is None:
            raise ExportError("vehicle_id is required to export a bare RunResult")
        return (
            VehicleRoute(
                vehicle_id=vehicle_id,
                steps=_steps_from_named_steps(
                    source.steps, vehicle_id=vehicle_id, resolver=resolver, start_s=start_s
                ),
            ),
        )

    if isinstance(source, Iterable) and not isinstance(source, (str, bytes, bytearray, Mapping)):
        items = tuple(source)
        if not items:
            if vehicle_id is None:
                return ()
            return (VehicleRoute(vehicle_id=vehicle_id, steps=()),)
        if all(isinstance(item, VehicleRoute) for item in items):
            return tuple(items)
        if all(isinstance(item, (RunStep, SolutionStep)) for item in items):
            if vehicle_id is None:
                raise ExportError("vehicle_id is required to export a bare sequence of steps")
            return (
                VehicleRoute(
                    vehicle_id=vehicle_id,
                    steps=_steps_from_named_steps(
                        items, vehicle_id=vehicle_id, resolver=resolver, start_s=start_s
                    ),
                ),
            )
        raise ExportError(
            "unsupported route source; pass a RunDocument, RunResult, VehicleRoute, "
            "or a sequence of RunStep/SolutionStep"
        )

    raise ExportError(f"unsupported route source {type(source).__name__!r}")


def _step_feature(step: RouteStep) -> dict[str, Any]:
    if not step.geometry:
        raise ExportError(
            f"step {step.order} of vehicle {step.vehicle!r} has no geometry; "
            "pass a resolver to build a LineString"
        )
    return {
        "type": "Feature",
        "id": f"{step.vehicle}:{step.order}",
        "geometry": {
            "type": "LineString",
            "coordinates": [[lon, lat] for lon, lat in step.geometry],
        },
        "properties": {
            "vehicle": step.vehicle,
            "kind": step.kind.value,
            "order": step.order,
            "length_m": step.length_m,
            "way_id": step.way_id,
            "from_vertex": step.from_vertex,
            "to_vertex": step.to_vertex,
            "edge_or_field_id": step.edge_or_field_id,
            "task_id": step.task_id,
        },
    }


def to_feature_collection(
    source: RouteSource,
    *,
    vehicle_id: str | None = None,
    resolver: SpanRefResolver | None = None,
    start_s: float = 0.0,
) -> dict[str, Any]:
    """Build a JSON-ready GeoJSON ``FeatureCollection`` from a run or route."""
    routes = coerce_routes(
        source, vehicle_id=vehicle_id, resolver=resolver, start_s=start_s
    )
    features = [
        _step_feature(step)
        for route in routes
        for step in sorted(route.steps, key=lambda item: item.order)
    ]
    return {"type": "FeatureCollection", "features": features}


def to_geojson_text(
    source: RouteSource,
    *,
    vehicle_id: str | None = None,
    resolver: SpanRefResolver | None = None,
    start_s: float = 0.0,
    indent: int | None = None,
) -> str:
    """Serialize the feature collection to GeoJSON text."""
    collection = to_feature_collection(
        source, vehicle_id=vehicle_id, resolver=resolver, start_s=start_s
    )
    return json.dumps(collection, ensure_ascii=False, indent=indent)


def write_geojson(
    source: RouteSource,
    path: str | Path,
    *,
    vehicle_id: str | None = None,
    resolver: SpanRefResolver | None = None,
    start_s: float = 0.0,
    indent: int | None = None,
) -> Path:
    """Write GeoJSON text to ``path`` and return the resolved path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        to_geojson_text(
            source,
            vehicle_id=vehicle_id,
            resolver=resolver,
            start_s=start_s,
            indent=indent,
        ),
        encoding="utf-8",
    )
    return target
