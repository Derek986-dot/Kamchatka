"""Tests for the demonstration fleet catalog and its validated loader."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from kamchatka.fleet import (
    Fleet,
    FleetCatalogError,
    VehicleCapability,
    VehicleType,
    load_fleet,
)

DEMO_PATH = Path(__file__).resolve().parents[1] / "data" / "fleet" / "demo.json"


def _vehicle(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "id": "vehicle-01",
        "type": "tractor",
        "name": "Test vehicle",
        "capabilities": ["plow"],
        "transit_speed_kmh": 20.0,
        "service_speed_kmh": 5.0,
    }
    record.update(overrides)
    return record


def _write_catalog(tmp_path: Path, vehicles: object) -> Path:
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps({"vehicles": vehicles}), encoding="utf-8")
    return path


def test_demo_catalog_declares_three_unique_vehicles() -> None:
    fleet = load_fleet(DEMO_PATH)

    assert isinstance(fleet, Fleet)
    assert len(fleet) == 3
    assert [vehicle.id for vehicle in fleet] == ["tractor-01", "plow-01", "dump-01"]
    assert {vehicle.id for vehicle in fleet} == {"tractor-01", "plow-01", "dump-01"}

    by_id = {vehicle.id: vehicle for vehicle in fleet}

    tractor = by_id["tractor-01"]
    assert tractor.type is VehicleType.TRACTOR
    assert tractor.name == "Трактор с отвалом"  # noqa: RUF001
    assert tractor.capabilities == frozenset({VehicleCapability.PLOW})
    assert tractor.transit_speed_kmh == 25.0
    assert tractor.service_speed_kmh == 10.0

    plow = by_id["plow-01"]
    assert plow.type is VehicleType.SNOWPLOW
    assert plow.name == "Снегоуборщик"
    assert plow.capabilities == frozenset({VehicleCapability.PLOW})
    assert plow.transit_speed_kmh == 36.0
    assert plow.service_speed_kmh == 18.0

    dump = by_id["dump-01"]
    assert dump.type is VehicleType.DUMP_TRUCK
    assert dump.name == "Самосвал"
    assert dump.capabilities == frozenset({VehicleCapability.HAUL})
    assert dump.transit_speed_kmh == 45.0
    assert dump.service_speed_kmh is None


def test_select_vehicles_by_capability_preserves_catalog_order() -> None:
    fleet = load_fleet(DEMO_PATH)

    assert [vehicle.id for vehicle in fleet.with_capability(VehicleCapability.PLOW)] == [
        "tractor-01",
        "plow-01",
    ]
    assert [vehicle.id for vehicle in fleet.with_capability(VehicleCapability.HAUL)] == [
        "dump-01"
    ]


def test_fleet_and_vehicles_are_immutable() -> None:
    fleet = load_fleet(DEMO_PATH)
    vehicle = fleet.vehicles[0]

    assert isinstance(vehicle.capabilities, frozenset)
    with pytest.raises(dataclasses.FrozenInstanceError):
        vehicle.name = "changed"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        fleet.vehicles = ()  # type: ignore[misc]


def test_duplicate_vehicle_ids_are_rejected(tmp_path: Path) -> None:
    path = _write_catalog(
        tmp_path,
        [_vehicle(id="tractor-01"), _vehicle(id="tractor-01")],
    )

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.vehicle_id == "tractor-01"
    assert excinfo.value.reason == "duplicate_id"


@pytest.mark.parametrize("vehicle_type", ["tank", "", 7, None])
def test_unknown_vehicle_type_is_rejected(tmp_path: Path, vehicle_type: object) -> None:
    path = _write_catalog(tmp_path, [_vehicle(type=vehicle_type)])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "unknown_type"
    assert excinfo.value.vehicle_id == "vehicle-01"


@pytest.mark.parametrize("capabilities", [["salt"], [""], ["plow", 3], [None]])
def test_unknown_capability_is_rejected(tmp_path: Path, capabilities: object) -> None:
    path = _write_catalog(tmp_path, [_vehicle(capabilities=capabilities)])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "unknown_capability"


def test_capabilities_must_be_a_json_array(tmp_path: Path) -> None:
    path = _write_catalog(tmp_path, [_vehicle(capabilities="plow")])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_capabilities"


@pytest.mark.parametrize(
    "speed", [0, -5, float("nan"), float("inf"), float("-inf"), True, "20", None]
)
def test_invalid_transit_speed_is_rejected(tmp_path: Path, speed: object) -> None:
    path = _write_catalog(tmp_path, [_vehicle(transit_speed_kmh=speed)])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_transit_speed_kmh"


@pytest.mark.parametrize(
    "speed", [0, -1, float("nan"), float("inf"), float("-inf"), True, "10"]
)
def test_invalid_service_speed_is_rejected(tmp_path: Path, speed: object) -> None:
    path = _write_catalog(tmp_path, [_vehicle(service_speed_kmh=speed)])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_service_speed_kmh"


def test_plow_requires_a_declared_service_speed(tmp_path: Path) -> None:
    path = _write_catalog(
        tmp_path, [_vehicle(capabilities=["plow"], service_speed_kmh=None)]
    )

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "missing_service_speed"
    assert excinfo.value.vehicle_id == "vehicle-01"


def test_haul_vehicle_may_have_null_service_speed(tmp_path: Path) -> None:
    path = _write_catalog(
        tmp_path,
        [
            _vehicle(
                id="dump-01",
                type="dump_truck",
                name="Самосвал",
                capabilities=["haul"],
                transit_speed_kmh=45,
                service_speed_kmh=None,
            )
        ],
    )

    fleet = load_fleet(path)

    dump = fleet.vehicles[0]
    assert dump.type is VehicleType.DUMP_TRUCK
    assert dump.capabilities == frozenset({VehicleCapability.HAUL})
    assert dump.transit_speed_kmh == 45.0
    assert dump.service_speed_kmh is None


def test_top_level_catalog_must_be_an_object(tmp_path: Path) -> None:
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps([_vehicle()]), encoding="utf-8")

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_structure"


def test_missing_vehicles_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps({}), encoding="utf-8")

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "missing_field"


def test_unknown_catalog_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps({"vehicles": [], "extra": 1}), encoding="utf-8")

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "unknown_field"


def test_vehicles_must_be_an_array(tmp_path: Path) -> None:
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps({"vehicles": "nope"}), encoding="utf-8")

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_structure"


def test_vehicle_record_must_be_an_object(tmp_path: Path) -> None:
    path = _write_catalog(tmp_path, ["not-a-record"])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_structure"


def test_unknown_vehicle_key_is_rejected(tmp_path: Path) -> None:
    record = _vehicle()
    record["colour"] = "red"
    path = _write_catalog(tmp_path, [record])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "unknown_field"
    assert excinfo.value.vehicle_id == "vehicle-01"


def test_missing_vehicle_field_is_rejected(tmp_path: Path) -> None:
    record = _vehicle()
    del record["name"]
    path = _write_catalog(tmp_path, [record])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "missing_field"
    assert excinfo.value.vehicle_id == "vehicle-01"


def test_empty_vehicle_id_is_rejected(tmp_path: Path) -> None:
    path = _write_catalog(tmp_path, [_vehicle(id="")])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_id"


def test_empty_vehicle_name_is_rejected(tmp_path: Path) -> None:
    path = _write_catalog(tmp_path, [_vehicle(name="")])

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_name"
    assert excinfo.value.vehicle_id == "vehicle-01"


def test_invalid_json_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "fleet.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(path)

    assert excinfo.value.reason == "invalid_json"


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FleetCatalogError) as excinfo:
        load_fleet(tmp_path / "absent.json")

    assert excinfo.value.reason == "unreadable_catalog"
