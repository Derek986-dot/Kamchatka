"""Mode B ("snow removal") planning helpers.

Stage 5 of the guide adds dump trucks: piles of snow are cut into haulable
portions, portions are packed into trips that never exceed a truck's capacity,
and every trip ends at a dump point where the truck unloads.

Every calculation here is pure and uses only the standard library. Volumes are
canonicalised to **integer millilitres** (``1 m3 = 1_000_000 ml``) before a pile
is split or portions are packed. A split pile therefore sums back to exactly the
original volume, and float rounding can never push a portion or a trip above the
capacity. Public helpers still expose volumes in cubic metres as ``float``.

Nothing in this module knows about the road network: dump points are supplied by
the caller together with a travel-time source, so the module stays free of
hardcoded geography.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite
from typing import Final

from .geometry import is_finite_coordinate
from .model import Coordinate

__all__ = [
    "DEFAULT_COMPACTION_FACTOR",
    "DEFAULT_UNLOAD_SECONDS",
    "DumpPoint",
    "Portion",
    "TravelTimeSource",
    "Trip",
    "TripPlan",
    "assert_within_capacity",
    "choose_dump",
    "plan_trips",
    "snow_volume_m3",
    "split_pile",
]

_ML_PER_M3: Final = 1_000_000
"""Millilitres in one cubic metre; the unit of all internal volume maths."""

_CM_PER_M: Final = 100.0
"""Centimetres in one metre, used by the snow volume formula."""

DEFAULT_UNLOAD_SECONDS: Final = 300.0
"""Default time a truck spends unloading at a dump point (5 minutes)."""

DEFAULT_COMPACTION_FACTOR: Final = 1.0
"""Default compaction factor: loose snow at the stated depth, no compaction."""


def _require_identifier(value: object, *, field_name: str) -> int | str:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a non-empty integer or string")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value:
        return value
    raise ValueError(f"{field_name} must be a non-empty integer or string")


def _require_finite_number(value: object, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{field_name} must be a number")
    number = float(value)
    if not isfinite(number):
        raise ValueError(f"{field_name} must be a finite number")
    return number


def _require_non_negative(value: object, *, field_name: str) -> float:
    number = _require_finite_number(value, field_name=field_name)
    if number < 0:
        raise ValueError(f"{field_name} must be non-negative")
    return number


def _require_positive_ml(value: object, *, field_name: str) -> int:
    number = _require_finite_number(value, field_name=field_name)
    if number <= 0:
        raise ValueError(f"{field_name} must be positive")
    millilitres = int(
        (Decimal(repr(number)) * _ML_PER_M3).to_integral_value(rounding=ROUND_HALF_UP)
    )
    if millilitres <= 0:
        raise ValueError(f"{field_name} rounds to zero millilitres")
    return millilitres


def _ml_to_m3(millilitres: int) -> float:
    return millilitres / _ML_PER_M3


def _portion_id(pile_id: int | str, index: int) -> str:
    return f"{pile_id}#{index}"


@dataclass(frozen=True, slots=True)
class Portion:
    """One haulable chunk of a pile.

    The volume is stored as integer millilitres so that splitting and packing
    are exact. :attr:`volume_m3` exposes it in cubic metres for reporting.
    """

    portion_id: str
    pile_id: int | str
    index: int
    volume_ml: int

    def __post_init__(self) -> None:
        if not isinstance(self.portion_id, str) or not self.portion_id:
            raise ValueError("portion_id must be a non-empty string")
        object.__setattr__(
            self, "pile_id", _require_identifier(self.pile_id, field_name="pile_id")
        )
        if isinstance(self.index, bool) or not isinstance(self.index, int):
            raise ValueError("index must be an integer")
        if self.index < 0:
            raise ValueError("index must be non-negative")
        if isinstance(self.volume_ml, bool) or not isinstance(self.volume_ml, int):
            raise ValueError("volume_ml must be an integer")
        if self.volume_ml <= 0:
            raise ValueError("volume_ml must be positive")

    @property
    def volume_m3(self) -> float:
        """Portion volume in cubic metres."""
        return _ml_to_m3(self.volume_ml)

    @classmethod
    def from_m3(
        cls,
        *,
        pile_id: int | str,
        index: int,
        volume_m3: float,
        portion_id: str | None = None,
    ) -> Portion:
        """Build a portion from a cubic-metre volume, converted to millilitres."""
        return cls(
            portion_id=(
                portion_id if portion_id is not None else _portion_id(pile_id, index)
            ),
            pile_id=pile_id,
            index=index,
            volume_ml=_require_positive_ml(volume_m3, field_name="volume_m3"),
        )


@dataclass(frozen=True, slots=True)
class DumpPoint:
    """A place where a dump truck unloads its load.

    ``coordinates`` are optional so a caller can key dump points by identity
    only; when present they must be a finite ``(lon, lat)`` pair.
    """

    dump_id: int | str
    coordinates: Coordinate | None = None
    unload_seconds: float = DEFAULT_UNLOAD_SECONDS

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "dump_id", _require_identifier(self.dump_id, field_name="dump_id")
        )
        if self.coordinates is not None and not is_finite_coordinate(self.coordinates):
            raise ValueError("coordinates must be a finite (lon, lat) pair or None")
        if self.coordinates is not None:
            object.__setattr__(
                self,
                "coordinates",
                (float(self.coordinates[0]), float(self.coordinates[1])),
            )
        object.__setattr__(
            self,
            "unload_seconds",
            _require_non_negative(self.unload_seconds, field_name="unload_seconds"),
        )


TravelTimeSource = Mapping[int | str, float] | Callable[[DumpPoint], float]
"""Either a ``{dump_id: seconds}`` mapping or a ``DumpPoint -> seconds`` callable."""


@dataclass(frozen=True, slots=True)
class Trip:
    """One loaded trip from a set of portions to a dump point."""

    trip_id: str
    portion_ids: tuple[str, ...]
    load_ml: int
    unload_point: DumpPoint
    service_seconds: float

    def __post_init__(self) -> None:
        if not isinstance(self.trip_id, str) or not self.trip_id:
            raise ValueError("trip_id must be a non-empty string")
        portion_ids = tuple(self.portion_ids)
        if not portion_ids:
            raise ValueError("portion_ids must not be empty")
        for portion_id in portion_ids:
            if not isinstance(portion_id, str) or not portion_id:
                raise ValueError("portion_ids must contain non-empty strings")
        object.__setattr__(self, "portion_ids", portion_ids)
        if isinstance(self.load_ml, bool) or not isinstance(self.load_ml, int):
            raise ValueError("load_ml must be an integer")
        if self.load_ml <= 0:
            raise ValueError("load_ml must be positive")
        if not isinstance(self.unload_point, DumpPoint):
            raise ValueError("unload_point must be a DumpPoint")
        object.__setattr__(
            self,
            "service_seconds",
            _require_non_negative(self.service_seconds, field_name="service_seconds"),
        )

    @property
    def load_m3(self) -> float:
        """Trip load in cubic metres."""
        return _ml_to_m3(self.load_ml)


@dataclass(frozen=True, slots=True)
class TripPlan:
    """The result of packing portions into trips, with aggregate totals."""

    trips: tuple[Trip, ...] = ()

    def __post_init__(self) -> None:
        trips = tuple(self.trips)
        for trip in trips:
            if not isinstance(trip, Trip):
                raise ValueError("trips must contain Trip instances")
        object.__setattr__(self, "trips", trips)

    @property
    def trip_count(self) -> int:
        """Number of planned trips."""
        return len(self.trips)

    @property
    def total_loaded_ml(self) -> int:
        """Total loaded volume across all trips in integer millilitres."""
        return sum(trip.load_ml for trip in self.trips)

    @property
    def total_loaded_m3(self) -> float:
        """Total loaded volume across all trips in cubic metres."""
        return _ml_to_m3(self.total_loaded_ml)

    @property
    def total_service_seconds(self) -> float:
        """Total unload time across all trips."""
        return sum(trip.service_seconds for trip in self.trips)


def snow_volume_m3(
    area_m2: float,
    snow_depth_cm: float,
    compaction_factor: float = DEFAULT_COMPACTION_FACTOR,
) -> float:
    """Return the snow volume in cubic metres.

    ``area_m2 * snow_depth_cm / 100 * compaction_factor``. All three inputs
    must be finite and non-negative; ``snow_depth_cm`` is a depth, not a
    physical height, so compaction shrinks the hauled volume.
    """
    area = _require_non_negative(area_m2, field_name="area_m2")
    depth = _require_non_negative(snow_depth_cm, field_name="snow_depth_cm")
    factor = _require_non_negative(compaction_factor, field_name="compaction_factor")
    return area * depth / _CM_PER_M * factor


def split_pile(
    pile_id: int | str,
    volume_m3: float,
    min_capacity_m3: float,
) -> list[Portion]:
    """Cut one pile into portions no larger than ``min_capacity_m3``.

    The pile is filled greedily to the capacity, so ``50 m3`` with a ``20 m3``
    capacity yields portions of ``20, 20, 10``. The number of portions is
    ``ceil(volume / min_capacity_m3)`` because the last fill takes the
    remainder. Volumes are converted to integer millilitres first, so the
    portion volumes always sum back to exactly the original volume.

    Raises ``ValueError`` for a non-positive volume or capacity, and for a
    volume so small that it rounds to zero millilitres.
    """
    normalized_pile_id = _require_identifier(pile_id, field_name="pile_id")
    total_ml = _require_positive_ml(volume_m3, field_name="volume_m3")
    capacity_ml = _require_positive_ml(min_capacity_m3, field_name="min_capacity_m3")

    portions: list[Portion] = []
    remaining_ml = total_ml
    index = 0
    while remaining_ml > capacity_ml:
        portions.append(
            Portion(
                portion_id=_portion_id(normalized_pile_id, index),
                pile_id=normalized_pile_id,
                index=index,
                volume_ml=capacity_ml,
            )
        )
        remaining_ml -= capacity_ml
        index += 1
    portions.append(
        Portion(
            portion_id=_portion_id(normalized_pile_id, index),
            pile_id=normalized_pile_id,
            index=index,
            volume_ml=remaining_ml,
        )
    )
    return portions


def _require_dump_points(
    dump_points: Iterable[DumpPoint],
) -> tuple[DumpPoint, ...]:
    if isinstance(dump_points, str | bytes) or not isinstance(dump_points, Iterable):
        raise ValueError("dump_points must be an iterable of DumpPoint")
    points = tuple(dump_points)
    for point in points:
        if not isinstance(point, DumpPoint):
            raise ValueError("dump_points must contain DumpPoint instances")
    return points


def _travel_cost(source: TravelTimeSource, point: DumpPoint) -> float:
    if isinstance(source, Mapping):
        if point.dump_id in source:
            raw = source[point.dump_id]
        elif point in source:
            raw = source[point]
        else:
            raise ValueError(
                f"travel time mapping has no entry for dump point {point.dump_id!r}"
            )
    elif callable(source):
        raw = source(point)
    else:
        raise ValueError("travel_time must be a mapping or a callable")
    return _require_non_negative(
        raw, field_name=f"travel time for dump point {point.dump_id!r}"
    )


def choose_dump(
    dump_points: Iterable[DumpPoint],
    travel_time: TravelTimeSource,
) -> DumpPoint:
    """Return the dump point with the smallest supplied travel cost.

    ``travel_time`` is either a mapping keyed by ``DumpPoint.dump_id`` (or by the
    ``DumpPoint`` itself) or a callable taking a ``DumpPoint``. Ties keep the
    first point in input order. Raises ``ValueError`` when no point is supplied,
    a point has no entry, or a cost is negative or non-finite.
    """
    points = _require_dump_points(dump_points)
    if not points:
        raise ValueError("at least one dump point is required")

    best_point = points[0]
    best_cost = _travel_cost(travel_time, best_point)
    for point in points[1:]:
        cost = _travel_cost(travel_time, point)
        if cost < best_cost:
            best_point = point
            best_cost = cost
    return best_point


def _make_trip(
    number: int,
    portion_ids: list[str],
    load_ml: int,
    unload_point: DumpPoint,
    service_seconds: float,
) -> Trip:
    return Trip(
        trip_id=f"trip-{number + 1}",
        portion_ids=tuple(portion_ids),
        load_ml=load_ml,
        unload_point=unload_point,
        service_seconds=service_seconds,
    )


def _require_portions(portions: Iterable[Portion]) -> tuple[Portion, ...]:
    if isinstance(portions, str | bytes) or not isinstance(portions, Iterable):
        raise ValueError("portions must be an iterable of Portion")
    ordered = tuple(portions)
    for portion in ordered:
        if not isinstance(portion, Portion):
            raise ValueError("portions must contain Portion instances")
    return ordered


def plan_trips(
    portions: Iterable[Portion],
    capacity_m3: float,
    dump_points: Iterable[DumpPoint],
    travel_time: TravelTimeSource,
    unload_seconds: float | None = None,
) -> TripPlan:
    """Pack ``portions`` into capacity-limited trips, each ending at a dump.

    Portions are taken in the given order and packed greedily: a trip is closed
    as soon as the next portion would exceed ``capacity_m3``. Every trip is
    routed to one dump point, the one ``choose_dump`` selects; trip ids are
    one-based labels (``trip-1``, ``trip-2``, ...). ``unload_seconds`` defaults
    to ``None``, which uses the chosen dump point's own ``unload_seconds``
    (300 seconds unless the point overrides it).

    Raises ``ValueError`` for a non-positive capacity, a portion larger than the
    capacity (the guide requires each portion to fit the smallest truck), a
    missing dump point, or an invalid travel cost. Empty ``portions`` return an
    empty plan without consulting dump points or travel times.
    """
    capacity_ml = _require_positive_ml(capacity_m3, field_name="capacity_m3")
    ordered = _require_portions(portions)
    if not ordered:
        return TripPlan()

    for portion in ordered:
        if portion.volume_ml > capacity_ml:
            raise ValueError(
                f"portion {portion.portion_id!r} holds {portion.volume_m3} m3, "
                f"more than the capacity of {capacity_m3} m3"
            )

    unload_point = choose_dump(dump_points, travel_time)
    service_seconds = (
        unload_point.unload_seconds
        if unload_seconds is None
        else _require_non_negative(unload_seconds, field_name="unload_seconds")
    )

    trips: list[Trip] = []
    current_ids: list[str] = []
    current_ml = 0
    for portion in ordered:
        if current_ml + portion.volume_ml > capacity_ml:
            trips.append(
                _make_trip(
                    len(trips), current_ids, current_ml, unload_point, service_seconds
                )
            )
            current_ids = []
            current_ml = 0
        current_ids.append(portion.portion_id)
        current_ml += portion.volume_ml
    trips.append(
        _make_trip(len(trips), current_ids, current_ml, unload_point, service_seconds)
    )
    return TripPlan(tuple(trips))


def assert_within_capacity(trips: Iterable[Trip], capacity_m3: float) -> None:
    """Raise ``ValueError`` if any trip loads more than ``capacity_m3``.

    The function returns ``None`` when every trip fits, so it can be used as a
    post-condition check on :func:`plan_trips` output.
    """
    capacity_ml = _require_positive_ml(capacity_m3, field_name="capacity_m3")
    for trip in trips:
        if not isinstance(trip, Trip):
            raise ValueError("trips must contain Trip instances")
        if trip.load_ml > capacity_ml:
            raise ValueError(
                f"trip {trip.trip_id!r} loads {trip.load_m3} m3, "
                f"more than the capacity of {capacity_m3} m3"
            )
