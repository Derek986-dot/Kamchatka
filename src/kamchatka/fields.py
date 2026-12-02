"""Minimal typed model of a snow-cleaning field (a polygon area).

A field is the guide's polygon entity: an area that carries a service priority,
an optional deadline and an optional expected snow depth. Stage 0-A introduces
the value object so that priority and deadline data has a canonical home.

Polygon import is deliberately **out of scope** here. :func:`kamchatka.loader.
load_map` still rejects ``Polygon`` geometry with ``unsupported_geometry``, and
nothing in the routing layers reads a :class:`Field` yet, so adding this model
cannot change a plan.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite

from .geometry import is_finite_coordinate
from .model import Coordinate

__all__ = ["Field"]


def _require_field_id(value: object) -> int | str:
    if isinstance(value, bool):
        raise ValueError("field_id must be a non-empty integer or string")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value:
        return value
    raise ValueError("field_id must be a non-empty integer or string")


def _require_geometry(value: object) -> tuple[Coordinate, ...]:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        raise ValueError("geometry must be a sequence of coordinates")
    vertices = tuple(value)
    if len(vertices) < 3:
        raise ValueError("geometry must have at least three vertices")
    for vertex in vertices:
        if not is_finite_coordinate(vertex):
            raise ValueError("geometry has an invalid coordinate")
    return tuple((float(vertex[0]), float(vertex[1])) for vertex in vertices)


@dataclass(frozen=True, slots=True)
class Field:
    """One immutable field polygon with its service attributes.

    ``priority`` is the service priority (1 is highest). ``deadline`` is a free
    form label kept as a string on purpose: the snapshot format does not pin a
    calendar encoding yet. ``snow_depth_cm`` is a non-negative depth or ``None``.
    """

    field_id: int | str
    name: str | None
    geometry: tuple[Coordinate, ...]
    priority: int = 2
    deadline: str | None = None
    snow_depth_cm: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "field_id", _require_field_id(self.field_id))
        if self.name is not None and not isinstance(self.name, str):
            raise ValueError("name must be a string or None")
        object.__setattr__(self, "geometry", _require_geometry(self.geometry))
        if isinstance(self.priority, bool) or not isinstance(self.priority, int):
            raise ValueError("priority must be an integer")
        if self.priority < 1:
            raise ValueError("priority must be at least 1")
        if self.deadline is not None and not isinstance(self.deadline, str):
            raise ValueError("deadline must be a string or None")
        depth = self.snow_depth_cm
        if depth is not None:
            if isinstance(depth, bool) or not isinstance(depth, int | float):
                raise ValueError("snow_depth_cm must be a number or None")
            if not isfinite(depth) or depth < 0:
                raise ValueError("snow_depth_cm must be a non-negative finite number or None")
            object.__setattr__(self, "snow_depth_cm", float(depth))
