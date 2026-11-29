"""Tests for edge direction and signed slope handling."""

from __future__ import annotations

from pathlib import Path

from factories import line_feature, synthetic_map

from kamchatka.loader import load_map
from kamchatka.model import Direction, EdgeKey

COORDINATES = [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)]
WAY_ID = 1


def _load(tmp_path: Path, direction: str, slope_pct: float | None = None):
    feature = line_feature(
        WAY_ID, COORDINATES, direction=direction, slope_pct=slope_pct
    )
    return load_map(synthetic_map(tmp_path, [feature]))


def test_both_yields_two_directions(tmp_path: Path) -> None:
    data = _load(tmp_path, "both")

    keys = [key for key in data.edges if key.way_id == WAY_ID]
    assert len(keys) == 2 * (len(COORDINATES) - 1)
    assert data.edges[EdgeKey(WAY_ID, 0, 1)].direction is Direction.BOTH
    assert data.edges[EdgeKey(WAY_ID, 1, 0)].direction is Direction.BOTH


def test_forward_yields_one_direction(tmp_path: Path) -> None:
    data = _load(tmp_path, "forward")

    keys = [key for key in data.edges if key.way_id == WAY_ID]
    assert len(keys) == len(COORDINATES) - 1
    assert all(key.from_vertex < key.to_vertex for key in keys)
    assert all(
        data.edges[key].direction is Direction.FORWARD for key in keys
    )


def test_reverse_yields_one_direction_with_reversed_geometry(tmp_path: Path) -> None:
    data = _load(tmp_path, "reverse")

    keys = [key for key in data.edges if key.way_id == WAY_ID]
    assert len(keys) == len(COORDINATES) - 1
    assert all(key.from_vertex > key.to_vertex for key in keys)

    edge = data.edges[EdgeKey(WAY_ID, 1, 0)]
    assert edge.geometry == (COORDINATES[1], COORDINATES[0])
    assert edge.from_node == data.ways[WAY_ID].node_ids[1]
    assert edge.to_node == data.ways[WAY_ID].node_ids[0]
    assert edge.direction is Direction.REVERSE


def test_unknown_yields_both_directions_but_is_not_traversable(
    tmp_path: Path,
) -> None:
    data = _load(tmp_path, "unknown")

    keys = [key for key in data.edges if key.way_id == WAY_ID]
    assert len(keys) == 2 * (len(COORDINATES) - 1)
    assert all(data.edges[key].traversable is False for key in keys)
    assert all(
        data.edges[key].direction is Direction.UNKNOWN for key in keys
    )


def test_reverse_traversal_negates_slope(tmp_path: Path) -> None:
    data = _load(tmp_path, "both", slope_pct=5.0)

    forward = data.edges[EdgeKey(WAY_ID, 0, 1)]
    reverse = data.edges[EdgeKey(WAY_ID, 1, 0)]
    assert forward.slope_pct == 5.0
    assert reverse.slope_pct == -5.0
    assert forward.road_slope_pct == 5.0
    assert reverse.road_slope_pct == 5.0


def test_unknown_slope_stays_none(tmp_path: Path) -> None:
    data = _load(tmp_path, "both", slope_pct=None)

    assert all(edge.slope_pct is None for edge in data.edges.values())
    assert all(edge.road_slope_pct is None for edge in data.edges.values())


def test_reverse_only_line_negates_slope_but_keeps_road_slope(
    tmp_path: Path,
) -> None:
    data = _load(tmp_path, "reverse", slope_pct=3.0)

    assert data.edges
    for edge in data.edges.values():
        assert edge.slope_pct == -3.0
        assert edge.road_slope_pct == 3.0
