"""Immutable demonstration fleet catalog and its validated JSON loader.

The catalog is a deliberately small, dependency free data file used by the
MVP to describe a handful of vehicles. A catalog is a JSON object with a
single ``vehicles`` array; every record is validated on load so an invalid
catalog can never leak into the routing layer.

Speeds are stored in km/h. ``service_speed_kmh`` may be ``null`` for a
vehicle that cannot service the road, but any vehicle carrying the ``plow``
capability must declare a positive service speed.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from pathlib import Path
from typing import Any, Final

from .errors import FleetCatalogError

__all__ = [
    "Fleet",
    "FleetCatalogError",
    "FleetVehicle",
    "VehicleCapability",
    "VehicleType",
    "load_fleet",
]

_VEHICLE_KEYS: Final = frozenset(
    {"id", "type", "name", "capabilities", "transit_speed_kmh", "service_speed_kmh"}
)
_CATALOG_KEYS: Final = frozenset({"vehicles"})


class VehicleType(StrEnum):
    """Vehicle kinds accepted by the demonstration catalog."""

    TRACTOR = "tractor"
    SNOWPLOW = "snowplow"
    DUMP_TRUCK = "dump_truck"


class VehicleCapability(StrEnum):
    """What a vehicle can do for the snow-cleaning plan."""

    PLOW = "plow"
    HAUL = "haul"


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return isfinite(value)
    except OverflowError:  # pragma: no cover - only reachable for huge ints
        return False


@dataclass(frozen=True, slots=True)
class FleetVehicle:
    """One immutable vehicle of the demonstration catalog."""

    id: str
    type: VehicleType
    name: str
    capabilities: frozenset[VehicleCapability]
    transit_speed_kmh: float
    service_speed_kmh: float | None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise FleetCatalogError("id must be a non-empty string", reason="invalid_id")
        vehicle_id = self.id
        if not isinstance(self.name, str) or not self.name:
            raise FleetCatalogError(
                "name must be a non-empty string", vehicle_id=vehicle_id, reason="invalid_name"
            )
        if not isinstance(self.type, VehicleType):
            raise FleetCatalogError(
                f"unknown vehicle type {self.type!r}",
                vehicle_id=vehicle_id,
                reason="unknown_type",
            )

        capabilities = self.capabilities
        if isinstance(capabilities, str) or not isinstance(
            capabilities, (frozenset, set, tuple, list)
        ):
            raise FleetCatalogError(
                "capabilities must be a collection of vehicle capabilities",
                vehicle_id=vehicle_id,
                reason="invalid_capabilities",
            )
        normalized: frozenset[VehicleCapability] = frozenset(capabilities)
        for capability in normalized:
            if not isinstance(capability, VehicleCapability):
                raise FleetCatalogError(
                    f"unknown capability {capability!r}",
                    vehicle_id=vehicle_id,
                    reason="unknown_capability",
                )
        object.__setattr__(self, "capabilities", normalized)

        if not _is_finite_number(self.transit_speed_kmh) or float(self.transit_speed_kmh) <= 0:
            raise FleetCatalogError(
                "transit_speed_kmh must be a finite positive number",
                vehicle_id=vehicle_id,
                reason="invalid_transit_speed",
            )
        object.__setattr__(self, "transit_speed_kmh", float(self.transit_speed_kmh))

        if self.service_speed_kmh is not None:
            if (
                not _is_finite_number(self.service_speed_kmh)
                or float(self.service_speed_kmh) <= 0
            ):
                raise FleetCatalogError(
                    "service_speed_kmh must be a finite positive number or null",
                    vehicle_id=vehicle_id,
                    reason="invalid_service_speed",
                )
            object.__setattr__(self, "service_speed_kmh", float(self.service_speed_kmh))

        if VehicleCapability.PLOW in normalized and self.service_speed_kmh is None:
            raise FleetCatalogError(
                "a vehicle with the plow capability must declare a positive service_speed_kmh",
                vehicle_id=vehicle_id,
                reason="missing_service_speed",
            )


@dataclass(frozen=True, slots=True)
class Fleet:
    """An immutable, order preserving collection of catalog vehicles."""

    vehicles: tuple[FleetVehicle, ...]

    def __post_init__(self) -> None:
        vehicles = tuple(self.vehicles)
        seen: set[str] = set()
        for vehicle in vehicles:
            if not isinstance(vehicle, FleetVehicle):
                raise FleetCatalogError(
                    "fleet entries must be FleetVehicle instances", reason="invalid_structure"
                )
            if vehicle.id in seen:
                raise FleetCatalogError(
                    f"duplicate vehicle id {vehicle.id!r}",
                    vehicle_id=vehicle.id,
                    reason="duplicate_id",
                )
            seen.add(vehicle.id)
        object.__setattr__(self, "vehicles", vehicles)

    def __iter__(self) -> Iterator[FleetVehicle]:
        return iter(self.vehicles)

    def __len__(self) -> int:
        return len(self.vehicles)

    def with_capability(self, capability: VehicleCapability) -> tuple[FleetVehicle, ...]:
        """Return vehicles that declare ``capability`` in catalog order."""
        if not isinstance(capability, VehicleCapability):
            raise FleetCatalogError(
                f"unknown capability {capability!r}", reason="unknown_capability"
            )
        return tuple(vehicle for vehicle in self.vehicles if capability in vehicle.capabilities)


def _require_mapping(
    value: Any, *, context: str, vehicle_id: str | None = None
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise FleetCatalogError(
            f"{context} must be a JSON object",
            vehicle_id=vehicle_id,
            reason="invalid_structure",
        )
    return value


def _require_string(value: Any, *, field_name: str, vehicle_id: str | None) -> str:
    if not isinstance(value, str) or not value:
        raise FleetCatalogError(
            f"{field_name} must be a non-empty string",
            vehicle_id=vehicle_id,
            reason=f"invalid_{field_name}",
        )
    return value


def _parse_type(value: Any, *, vehicle_id: str) -> VehicleType:
    if not isinstance(value, str):
        raise FleetCatalogError(
            f"unknown vehicle type {value!r}", vehicle_id=vehicle_id, reason="unknown_type"
        )
    try:
        return VehicleType(value)
    except ValueError:
        raise FleetCatalogError(
            f"unknown vehicle type {value!r}", vehicle_id=vehicle_id, reason="unknown_type"
        ) from None


def _parse_capabilities(value: Any, *, vehicle_id: str) -> frozenset[VehicleCapability]:
    if not isinstance(value, list):
        raise FleetCatalogError(
            "capabilities must be a JSON array",
            vehicle_id=vehicle_id,
            reason="invalid_capabilities",
        )
    capabilities: set[VehicleCapability] = set()
    for item in value:
        if not isinstance(item, str):
            raise FleetCatalogError(
                f"unknown capability {item!r}", vehicle_id=vehicle_id, reason="unknown_capability"
            )
        try:
            capabilities.add(VehicleCapability(item))
        except ValueError:
            raise FleetCatalogError(
                f"unknown capability {item!r}", vehicle_id=vehicle_id, reason="unknown_capability"
            ) from None
    return frozenset(capabilities)


def _require_speed(value: Any, *, field_name: str, vehicle_id: str) -> float:
    if not _is_finite_number(value):
        raise FleetCatalogError(
            f"{field_name} must be a finite number",
            vehicle_id=vehicle_id,
            reason=f"invalid_{field_name}",
        )
    result = float(value)
    if result <= 0:
        raise FleetCatalogError(
            f"{field_name} must be positive",
            vehicle_id=vehicle_id,
            reason=f"invalid_{field_name}",
        )
    return result


def _load_vehicle(raw: Any, index: int) -> FleetVehicle:
    if not isinstance(raw, Mapping):
        raise FleetCatalogError(
            f"vehicle[{index}] must be a JSON object", reason="invalid_structure"
        )
    raw_id = raw.get("id")
    record_id = raw_id if isinstance(raw_id, str) else None

    missing = _VEHICLE_KEYS - set(raw)
    extra = set(raw) - _VEHICLE_KEYS
    if missing:
        raise FleetCatalogError(
            f"vehicle[{index}] is missing keys: {sorted(missing)!r}",
            vehicle_id=record_id,
            reason="missing_field",
        )
    if extra:
        raise FleetCatalogError(
            f"vehicle[{index}] has unknown keys: {sorted(extra)!r}",
            vehicle_id=record_id,
            reason="unknown_field",
        )

    vehicle_id = _require_string(raw["id"], field_name="id", vehicle_id=record_id)
    name = _require_string(raw["name"], field_name="name", vehicle_id=vehicle_id)
    vehicle_type = _parse_type(raw["type"], vehicle_id=vehicle_id)
    capabilities = _parse_capabilities(raw["capabilities"], vehicle_id=vehicle_id)
    transit_speed = _require_speed(
        raw["transit_speed_kmh"], field_name="transit_speed_kmh", vehicle_id=vehicle_id
    )
    raw_service = raw["service_speed_kmh"]
    service_speed = (
        None
        if raw_service is None
        else _require_speed(raw_service, field_name="service_speed_kmh", vehicle_id=vehicle_id)
    )
    return FleetVehicle(
        id=vehicle_id,
        type=vehicle_type,
        name=name,
        capabilities=capabilities,
        transit_speed_kmh=transit_speed,
        service_speed_kmh=service_speed,
    )


def load_fleet(path: str | Path) -> Fleet:
    """Load and validate a fleet catalog from ``path``.

    Raises :class:`FleetCatalogError` with a readable reason, and the vehicle
    id where one is available, when the file or any record is invalid.
    """
    catalog_path = Path(path)
    try:
        text = catalog_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise FleetCatalogError(
            f"cannot read fleet catalog {catalog_path}: {exc}",
            reason="unreadable_catalog",
        ) from exc
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FleetCatalogError(
            f"fleet catalog {catalog_path} is not valid JSON: {exc}",
            reason="invalid_json",
        ) from exc

    mapping = _require_mapping(payload, context="fleet catalog")
    missing = _CATALOG_KEYS - set(mapping)
    extra = set(mapping) - _CATALOG_KEYS
    if missing:
        raise FleetCatalogError(
            f"fleet catalog is missing keys: {sorted(missing)!r}", reason="missing_field"
        )
    if extra:
        raise FleetCatalogError(
            f"fleet catalog has unknown keys: {sorted(extra)!r}", reason="unknown_field"
        )

    raw_vehicles = mapping["vehicles"]
    if not isinstance(raw_vehicles, list):
        raise FleetCatalogError(
            "'vehicles' must be a JSON array", reason="invalid_structure"
        )
    vehicles = tuple(_load_vehicle(raw, index) for index, raw in enumerate(raw_vehicles))
    return Fleet(vehicles=vehicles)
