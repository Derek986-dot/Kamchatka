"""Tests for the GeoJSON loader in :mod:`kamchatka.loader`."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
from factories import line_feature, point_feature, synthetic_map, write_geojson

from kamchatka.errors import MapLoadError
from kamchatka.loader import load_map
from kamchatka.model import EdgeKey, Severity, local_node_id

HASH_PATTERN = re.compile(r"[0-9a-f]{64}")
REAL_MAP = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"


def _load_error(path: Path) -> MapLoadError:
    with pytest.raises(MapLoadError) as excinfo:
        load_map(path)
    return excinfo.value


def test_valid_map_loads_with_independent_hash(tmp_path: Path) -> None:
    path = synthetic_map(tmp_path, [line_feature(1, [(0.0, 0.0), (0.001, 0.0)])])

    data = load_map(path)

    assert data.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert HASH_PATTERN.fullmatch(data.sha256)
    assert data.source_path == Path(path)
    assert list(data.ways) == [1]
    assert data.edge_count == 2


def test_wrong_collection_type(tmp_path: Path) -> None:
    path = write_geojson(
        tmp_path / "not-a-collection.geojson",
        {"type": "Feature", "features": []},
    )

    error = _load_error(path)

    assert error.reason == "invalid_collection"


def test_duplicate_way_id(tmp_path: Path) -> None:
    features = [
        line_feature(7, [(0.0, 0.0), (0.001, 0.0)]),
        line_feature(7, [(0.0, 1.0), (0.001, 1.0)]),
    ]

    error = _load_error(synthetic_map(tmp_path, features))

    assert error.reason == "duplicate_way_id"
    assert error.feature_id == 7


def test_invalid_coordinate(tmp_path: Path) -> None:
    feature = line_feature(3, [(0.0, 0.0), (0.001, 0.0)])
    feature["geometry"]["coordinates"][1] = [0.001]

    error = _load_error(synthetic_map(tmp_path, [feature]))

    assert error.reason == "invalid_coordinate"
    assert error.feature_id == 3


def test_osm_nodes_length_mismatch(tmp_path: Path) -> None:
    feature = line_feature(4, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=[100])

    error = _load_error(synthetic_map(tmp_path, [feature]))

    assert error.reason == "osm_nodes_length_mismatch"
    assert error.feature_id == 4


def test_unknown_direction_value(tmp_path: Path) -> None:
    feature = line_feature(5, [(0.0, 0.0), (0.001, 0.0)], direction="sideways")

    error = _load_error(synthetic_map(tmp_path, [feature]))

    assert error.reason == "unknown_direction"
    assert error.feature_id == 5


def test_non_positive_width(tmp_path: Path) -> None:
    feature = line_feature(6, [(0.0, 0.0), (0.001, 0.0)], width_m=0.0)

    error = _load_error(synthetic_map(tmp_path, [feature]))

    assert error.reason == "invalid_width"
    assert error.feature_id == 6


def test_point_creates_signal_but_no_road(tmp_path: Path) -> None:
    feature = point_feature("light-1", (0.0, 0.0))

    data = load_map(synthetic_map(tmp_path, [feature]))

    assert list(data.signals) == ["light-1"]
    assert data.ways == {}
    assert data.edges == {}
    assert data.nodes == {}


def test_repeated_loads_are_equal(tmp_path: Path) -> None:
    path = synthetic_map(
        tmp_path,
        [line_feature(1, [(0.0, 0.0), (0.001, 0.0)], slope_pct=2.0)],
    )

    assert load_map(path) == load_map(path)


def test_degenerate_segment_keeps_indices_and_zero_length(tmp_path: Path) -> None:
    coordinates = [(0.0, 0.0), (0.001, 0.0), (0.001, 0.0), (0.002, 0.0)]
    feature = line_feature(8, coordinates)

    data = load_map(synthetic_map(tmp_path, [feature]))

    way = data.ways[8]
    assert len(way.node_ids) == len(coordinates)
    assert [data.nodes[node_id].coordinates for node_id in way.node_ids] == coordinates
    assert set(way.node_ids) == {local_node_id(8, index) for index in range(4)}

    degenerate = [
        diagnostic
        for diagnostic in data.diagnostics.warnings
        if diagnostic.code == "degenerate_segment"
    ]
    assert len(degenerate) == 1
    assert degenerate[0].severity is Severity.WARNING
    assert degenerate[0].feature_id == 8

    expected_keys = {
        EdgeKey(8, index, index + 1) for index in range(3)
    } | {
        EdgeKey(8, index + 1, index) for index in range(3)
    }
    assert set(data.edges) == expected_keys
    assert data.edges[EdgeKey(8, 1, 2)].length_m == 0.0
    assert data.edges[EdgeKey(8, 2, 1)].length_m == 0.0
    assert data.edges[EdgeKey(8, 0, 1)].length_m > 0.0


def test_real_map_invariants() -> None:
    data = load_map(REAL_MAP)

    assert len(data.ways) == 3764
    assert len(data.signals) == 186
    assert sum(
        1 for way in data.ways.values() for osm_node in way.osm_nodes if osm_node is None
    ) == 1
    for way in data.ways.values():
        assert len(way.osm_nodes) == len(way.coordinates)
    assert data.diagnostics.errors == ()
    assert "inconsistent_node_coordinates" not in data.diagnostics.codes()
