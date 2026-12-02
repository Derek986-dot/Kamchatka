"""Typed configuration for importing the GeoJSON map snapshot.

The loader reads one fixed GeoJSON shape. :class:`MapImportConfig` captures the
property names it looks for and the fallbacks it uses when a road line omits an
optional attribute, so a differently authored extract can be imported without
editing :mod:`kamchatka.loader`.

Scope note: only attributes the working snapshot actually carries affect
routing. ``default_lanes`` and ``default_priority`` are guide-schema
provisioning defaults. The snapshot has neither a ``lanes`` nor a road level
``priority`` key, and the loader neither stores them nor feeds them into any arc
cost. They exist so the import schema is complete for the guide and so later
priority work has a typed anchor, not because they change a plan today.

Importing polygon features (fields) is out of scope for this stage; see
:mod:`kamchatka.fields`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite

from .model import Direction

__all__ = [
    "MapImportConfig",
    "RoadPropertyMapping",
]


def _require_property_name(value: object, *, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be a non-empty string")
    return value


def _require_positive_int(value: object, *, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")
    if value < 1:
        raise ValueError(f"{field_name} must be at least 1")
    return value


@dataclass(frozen=True, slots=True)
class RoadPropertyMapping:
    """Names of the GeoJSON keys a road ``LineString`` feature is read from.

    Every value is a non-empty string. The defaults match the shipped
    ``data/input/khabarovsk.geojson`` snapshot. ``osm_nodes`` refers to the
    top-level feature key that carries one OSM node id (or ``null``) per vertex;
    the rest are keys of the feature's ``properties`` object.
    """

    id: str = "id"
    name: str = "name"
    direction: str = "direction"
    width: str = "width_m"
    slope: str = "slope_pct"
    osm_nodes: str = "osm_nodes"

    def __post_init__(self) -> None:
        for field_name in ("id", "name", "direction", "width", "slope", "osm_nodes"):
            object.__setattr__(
                self,
                field_name,
                _require_property_name(getattr(self, field_name), field_name=field_name),
            )


@dataclass(frozen=True, slots=True)
class MapImportConfig:
    """How the loader reads a map snapshot and which defaults it applies.

    ``mapping`` selects the input property names. ``default_direction`` and
    ``default_width_m`` are applied when a road line omits the corresponding
    attribute; a present but invalid value is still rejected. ``default_lanes``
    and ``default_priority`` document the guide schema but are not consumed by
    the loader today.
    """

    mapping: RoadPropertyMapping = field(default_factory=RoadPropertyMapping)
    default_direction: Direction = Direction.BOTH
    default_lanes: int = 1
    default_width_m: float | None = 3.5
    default_priority: int = 2

    def __post_init__(self) -> None:
        if not isinstance(self.mapping, RoadPropertyMapping):
            raise ValueError("mapping must be a RoadPropertyMapping")
        if not isinstance(self.default_direction, Direction):
            raise ValueError("default_direction must be a Direction")
        _require_positive_int(self.default_lanes, field_name="default_lanes")
        _require_positive_int(self.default_priority, field_name="default_priority")
        width = self.default_width_m
        if width is not None:
            if isinstance(width, bool) or not isinstance(width, int | float):
                raise ValueError("default_width_m must be a number or None")
            if not isfinite(width) or width <= 0:
                raise ValueError("default_width_m must be a positive finite number or None")
            object.__setattr__(self, "default_width_m", float(width))
