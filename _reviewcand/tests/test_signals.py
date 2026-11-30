"""Tests for traffic signal records and their isolation from the graph."""

from __future__ import annotations

from pathlib import Path

from factories import line_feature, point_feature, signal_link, synthetic_map, timing

from kamchatka.loader import load_map
from kamchatka.model import TravelMode
from kamchatka.scenario import Scenario


def test_signal_lookup_and_links(tmp_path: Path) -> None:
    feature = point_feature(
        "light-1",
        (0.0, 0.0),
        links=[signal_link(2000, [100, 101])],
    )

    data = load_map(synthetic_map(tmp_path, [feature]))

    signal = data.signals["light-1"]
    assert signal.object_id == "light-1"
    assert signal.links[0].osm_node_id == 2000
    assert signal.links[0].roads[0].osm_way_id == 100
    assert signal.way_ids() == frozenset({100, 101})


def test_partial_timing_is_preserved(tmp_path: Path) -> None:
    feature = point_feature("light-2", (0.0, 0.0), timings=[timing(green_s=30)])

    data = load_map(synthetic_map(tmp_path, [feature]))

    timings = data.signals["light-2"].timings
    assert len(timings) == 1
    assert timings[0].green_s == 30
    assert timings[0].movement is None
    assert timings[0].source_url is None
    assert timings[0].status is None
    assert timings[0].approach_way_id is None
    assert timings[0].published_at is None


def test_absent_timings_yield_empty_tuple(tmp_path: Path) -> None:
    feature = point_feature("light-3", (0.0, 0.0))

    data = load_map(synthetic_map(tmp_path, [feature]))

    assert data.signals["light-3"].timings == ()


def test_signal_does_not_change_edges_or_costs(tmp_path: Path) -> None:
    line = line_feature(1, [(0.0, 0.0), (0.001, 0.0)], width_m=6.0)
    without_signal = load_map(
        synthetic_map(tmp_path, [line], name="without-signal.geojson")
    )
    signal = point_feature("light-4", (0.0, 0.0), links=[signal_link(2000, [1])])
    with_signal = load_map(
        synthetic_map(tmp_path, [line, signal], name="with-signal.geojson")
    )

    assert with_signal.edge_count == without_signal.edge_count
    assert set(with_signal.edges) == set(without_signal.edges)
    assert with_signal.edges == without_signal.edges

    first = Scenario.new(
        without_signal.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0
    )
    second = Scenario.new(
        with_signal.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0
    )
    for key in without_signal.edges:
        for mode in (TravelMode.SERVICE, TravelMode.TRANSIT):
            assert first.cost(key, mode) == second.cost(key, mode)
