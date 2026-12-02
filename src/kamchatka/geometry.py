"""Dependency free geometry helpers on WGS84 coordinates.

Lengths use the haversine formula on a spherical earth. The error against a
proper ellipsoid is well below the accuracy of the OSM source data and keeps
costs reproducible on every platform.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from math import asin, cos, isfinite, radians, sin, sqrt

Coordinate = tuple[float, float]
"""``(longitude, latitude)`` in degrees."""

EARTH_RADIUS_M = 6_371_008.8


def haversine_m(start: Coordinate, end: Coordinate) -> float:
    """Great-circle distance between two coordinates in metres."""
    lon1, lat1 = radians(start[0]), radians(start[1])
    lon2, lat2 = radians(end[0]), radians(end[1])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    h = sin(dlat / 2.0) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_M * asin(min(1.0, sqrt(h)))


def length_m(coordinates: Sequence[Coordinate]) -> float:
    """Sum of the great-circle lengths of consecutive segments.

    Fewer than two coordinates form a degenerate (zero length) line.
    """
    return sum(haversine_m(start, end) for start, end in pairwise(coordinates))


def is_finite_number(value: object) -> bool:
    """Return ``True`` for real, finite numbers excluding booleans."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return isfinite(value)


def is_finite_coordinate(value: object) -> bool:
    """Return ``True`` for a ``(lon, lat)`` pair of finite numbers."""
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return False
    return is_finite_number(value[0]) and is_finite_number(value[1])