"""Tests for :mod:`kamchatka.config` and its wiring into the loader."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest
from factories import line_feature, synthetic_map

from kamchatka.config import MapImportConfig, RoadPropertyMapping
from kamchatka.errors import MapLoadError
from kamchatka.loader import load_map
from kamchatka.model import Direction

REAL_MAP = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"
COORDINATES = [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)]


def _without(feature: dict, key: str) -> dict:
    del feature["properties"][key]
    return feature


def test_road_property_mapping_defaults() -> None:
    mapping = RoadPropertyMapping()

    assert mapping.id == "id"
    assert mapping.name == "name"
    assert mapping.direction == "direction"
    assert mapping.width == "width_m"
    assert mapping.slope == "slope_pct"
    assert mapping.osm_nodes == "osm_nodes"


def test_map_import_config_defaults() -> None:
    config = MapImportConfig()

    assert config.mapping == RoadPropertyMapping()
    assert config.default_direction is Direction.BOTH
    assert config.default_lanes == 1
    assert config.default_width_m == pytest.approx(3.5)
    assert config.default_priority == 2


@pytest.mark.parametrize(
    "kwargs", [{"id": ""}, {"name": ""}, {"direction": ""}, {"width": ""}, {"slope": ""},
               {"osm_nodes": ""}, {"id": None}, {"width": 7}],
)
def test_road_property_mapping_rejects_invalid_names(kwargs: dict) -> None:
    with pytest.raises(ValueError, match="non-empty string"):
        RoadPropertyMapping(**kwargs)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"mapping": "nope"}, "mapping"),
        ({"default_direction": "both"}, "default_direction"),
        ({"default_lanes": 0}, "default_lanes"),
        ({"default_lanes": True}, "default_lanes"),
        ({"default_priority": 0}, "default_priority"),
        ({"default_width_m": 0.0}, "default_width_m"),
        ({"default_width_m": float("nan")}, "default_width_m"),
        ({"default_width_m": "wide"}, "default_width_m"),
    ],
)
def test_map_import_config_rejects_invalid_values(kwargs: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        MapImportConfig(**kwargs)


def test_import_config_is_frozen() -> None:
    config = MapImportConfig()

    with pytest.raises(FrozenInstanceError):
        config.default_lanes = 4  # type: ignore[misc]


def test_absent_direction_uses_default(tmp_path: Path) -> None:
    feature = _without(line_feature(1, COORDINATES), "direction")

    data = load_map(synthetic_map(tmp_path, [feature]))

    assert data.ways[1].direction is Direction.BOTH
    assert data.edge_count == 2 * (len(COORDINATES) - 1)


def test_custom_default_direction_is_applied(tmp_path: Path) -> None:
    feature = _without(line_feature(2, COORDINATES), "direction")

    data = load_map(
        synthetic_map(tmp_path, [feature]),
        config=MapImportConfig(default_direction=Direction.FORWARD),
    )

    assert data.ways[2].direction is Direction.FORWARD
    assert data.edge_count == len(COORDINATES) - 1


def test_absent_width_uses_default(tmp_path: Path) -> None:
    feature = _without(line_feature(3, COORDINATES), "width_m")

    data = load_map(synthetic_map(tmp_path, [feature]))

    assert data.ways[3].width_m == pytest.approx(3.5)


def test_null_width_default_can_be_disabled(tmp_path: Path) -> None:
    feature = _without(line_feature(4, COORDINATES), "width_m")

    data = load_map(
        synthetic_map(tmp_path, [feature]),
        config=MapImportConfig(default_width_m=None),
    )

    assert data.ways[4].width_m is None


def test_custom_mapping_reads_renamed_keys(tmp_path: Path) -> None:
    feature = line_feature(
        101,
        COORDINATES,
        name="Ленина",
        direction="forward",
        width_m=4.0,
        slope_pct=1.5,
    )
    feature["ref"] = feature.pop("id")
    properties = feature["properties"]
    properties["road_name"] = properties.pop("name")
    properties["travel"] = properties.pop("direction")
    properties["road_width"] = properties.pop("width_m")
    properties["grade"] = properties.pop("slope_pct")
    feature["nodes"] = feature.pop("osm_nodes")
    mapping = RoadPropertyMapping(
        id="ref",
        name="road_name",
        direction="travel",
        width="road_width",
        slope="grade",
        osm_nodes="nodes",
    )

    data = load_map(synthetic_map(tmp_path, [feature]), config=MapImportConfig(mapping=mapping))

    way = data.ways[101]
    assert way.name == "Ленина"
    assert way.direction is Direction.FORWARD
    assert way.width_m == pytest.approx(4.0)
    assert way.slope_pct == pytest.approx(1.5)
    assert data.edge_count == len(COORDINATES) - 1


def test_invalid_direction_value_still_errors(tmp_path: Path) -> None:
    feature = line_feature(5, COORDINATES, direction="sideways")

    with pytest.raises(MapLoadError) as excinfo:
        load_map(synthetic_map(tmp_path, [feature]), config=MapImportConfig())

    assert excinfo.value.reason == "unknown_direction"
    assert excinfo.value.feature_id == 5


def test_non_positive_width_still_errors(tmp_path: Path) -> None:
    feature = line_feature(6, COORDINATES, width_m=0.0)

    with pytest.raises(MapLoadError) as excinfo:
        load_map(synthetic_map(tmp_path, [feature]), config=MapImportConfig())

    assert excinfo.value.reason == "invalid_width"
    assert excinfo.value.feature_id == 6


def test_polygon_is_still_unsupported(tmp_path: Path) -> None:
    feature = {
        "type": "Feature",
        "id": 900,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0.0, 0.0], [0.0, 1.0], [1.0, 1.0], [0.0, 0.0]]],
        },
        "properties": {},
    }

    with pytest.raises(MapLoadError) as excinfo:
        load_map(synthetic_map(tmp_path, [feature]))

    assert excinfo.value.reason == "unsupported_geometry"
    assert excinfo.value.feature_id == 900


def test_default_config_matches_standard_load() -> None:
    standard = load_map(REAL_MAP)
    configured = load_map(REAL_MAP, config=MapImportConfig())

    assert configured == standard
    assert configured.diagnostics.codes() == standard.diagnostics.codes()
    assert len(configured.ways) == 3764
