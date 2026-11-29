"""Tests for the immutable scenario layer built on loaded edges."""

from __future__ import annotations

from pathlib import Path

import pytest
from factories import line_feature, synthetic_map

from kamchatka.errors import EdgeUnavailableError, UnavailableReason, UnknownEdgeError
from kamchatka.loader import load_map
from kamchatka.model import EdgeKey, TravelMode
from kamchatka.scenario import EdgePatch, Scenario, ScenarioError

WAY_ID = 1
KEY = EdgeKey(WAY_ID, 0, 1)
OPPOSITE = EdgeKey(WAY_ID, 1, 0)


def _load(tmp_path: Path):
    feature = line_feature(
        WAY_ID, [(0.0, 0.0), (0.001, 0.0)], width_m=6.0
    )
    return load_map(synthetic_map(tmp_path, [feature]))


def test_override_changes_one_directed_edge_and_one_scenario(tmp_path: Path) -> None:
    data = _load(tmp_path)
    base = Scenario.new(data.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0)

    patched = base.with_override(KEY, EdgePatch(service_speed_kmh=30.0))

    assert patched.effective_speed_kmh(KEY, TravelMode.SERVICE) == 30.0
    assert base.effective_speed_kmh(KEY, TravelMode.SERVICE) == 10.0
    assert patched.effective_speed_kmh(OPPOSITE, TravelMode.SERVICE) == 10.0

    second = Scenario.new(data.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0)
    assert second.effective_speed_kmh(KEY, TravelMode.SERVICE) == 10.0
    assert second.overrides == {}


def test_without_override_restores_base_values(tmp_path: Path) -> None:
    data = _load(tmp_path)
    base = Scenario.new(data.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0)
    patched = base.with_override(KEY, EdgePatch(service_speed_kmh=30.0))

    restored = patched.without_override(KEY)

    assert restored.effective_speed_kmh(KEY, TravelMode.SERVICE) == 10.0
    assert KEY not in restored.overrides


def test_closed_edge_cost_raises_with_closed_reason(tmp_path: Path) -> None:
    data = _load(tmp_path)
    base = Scenario.new(data.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0)
    closed = base.with_override(KEY, EdgePatch(closed=True))

    with pytest.raises(EdgeUnavailableError) as excinfo:
        closed.cost(KEY, TravelMode.SERVICE)

    assert excinfo.value.reason is UnavailableReason.CLOSED


def test_with_override_on_unknown_edge_raises(tmp_path: Path) -> None:
    data = _load(tmp_path)
    base = Scenario.new(data.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0)

    with pytest.raises(UnknownEdgeError):
        base.with_override(EdgeKey(999, 0, 1), EdgePatch(service_speed_kmh=30.0))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"service_speed_kmh": 0},
        {"service_speed_kmh": -1},
        {"service_speed_kmh": float("nan")},
        {"service_speed_kmh": True},
        {"transit_speed_kmh": 0},
        {"width_m": 0},
        {"width_m": -2},
    ],
)
def test_invalid_patch_values_are_rejected(kwargs: dict) -> None:
    with pytest.raises(ScenarioError):
        EdgePatch(**kwargs)


def test_invalid_scenario_speed_is_rejected(tmp_path: Path) -> None:
    data = _load(tmp_path)
    with pytest.raises(ScenarioError):
        Scenario.new(data.edges, service_speed_kmh=0)


def test_service_and_transit_speeds_yield_different_durations(tmp_path: Path) -> None:
    data = _load(tmp_path)
    scenario = Scenario.new(data.edges, service_speed_kmh=10.0, transit_speed_kmh=20.0)

    service = scenario.cost(KEY, TravelMode.SERVICE)
    transit = scenario.cost(KEY, TravelMode.TRANSIT)

    assert service.distance_m == transit.distance_m == data.edges[KEY].length_m
    assert service.duration_s != transit.duration_s
    assert service.duration_s == pytest.approx(data.edges[KEY].length_m / (10.0 / 3.6))


def test_effective_width_prefers_override_then_map_value(tmp_path: Path) -> None:
    data = _load(tmp_path)
    base = Scenario.new(data.edges)

    patched = base.with_override(KEY, EdgePatch(width_m=9.0))

    assert base.effective_width(KEY) == 6.0
    assert patched.effective_width(KEY) == 9.0
    assert base.effective_width(KEY) == 6.0


def test_overrides_mapping_cannot_be_mutated(tmp_path: Path) -> None:
    data = _load(tmp_path)
    patched = Scenario.new(data.edges).with_override(KEY, EdgePatch(width_m=9.0))

    with pytest.raises(TypeError):
        patched.overrides[KEY] = None  # type: ignore[index]
