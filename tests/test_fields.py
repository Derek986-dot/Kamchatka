"""Tests for the minimal polygon model in :mod:`kamchatka.fields`."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from kamchatka.fields import Field

SQUARE = [(0.0, 0.0), (0.0, 0.001), (0.001, 0.001), (0.0, 0.0)]


def test_field_defaults_and_geometry_normalization() -> None:
    field = Field(field_id=1, name="Набережная", geometry=SQUARE)

    assert field.field_id == 1
    assert field.name == "Набережная"
    assert field.geometry == (
        (0.0, 0.0),
        (0.0, 0.001),
        (0.001, 0.001),
        (0.0, 0.0),
    )
    assert field.priority == 2
    assert field.deadline is None
    assert field.snow_depth_cm is None


def test_field_accepts_all_documented_attributes() -> None:
    field = Field(
        field_id="plaza",
        name=None,
        geometry=SQUARE,
        priority=1,
        deadline="2026-12-31T18:00",
        snow_depth_cm=12,
    )

    assert field.field_id == "plaza"
    assert field.priority == 1
    assert field.deadline == "2026-12-31T18:00"
    assert field.snow_depth_cm == pytest.approx(12.0)


def test_field_is_frozen() -> None:
    field = Field(field_id=7, name="Двор", geometry=SQUARE)

    with pytest.raises(FrozenInstanceError):
        field.priority = 1  # type: ignore[misc]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"field_id": True}, "field_id"),
        ({"field_id": ""}, "field_id"),
        ({"field_id": None}, "field_id"),
        ({"name": 5}, "name"),
        ({"geometry": [(0.0, 0.0), (0.0, 1.0)]}, "three vertices"),
        ({"geometry": [(0.0, 0.0), (0.0, 1.0), (1.0,)]}, "invalid coordinate"),
        ({"geometry": "not-a-ring"}, "sequence of coordinates"),
        ({"priority": 0}, "priority"),
        ({"priority": True}, "priority"),
        ({"deadline": 20261231}, "deadline"),
        ({"snow_depth_cm": -1}, "snow_depth_cm"),
        ({"snow_depth_cm": float("inf")}, "snow_depth_cm"),
        ({"snow_depth_cm": "deep"}, "snow_depth_cm"),
    ],
)
def test_field_rejects_invalid_values(kwargs: dict, message: str) -> None:
    arguments = {"field_id": 1, "name": "Двор", "geometry": SQUARE, **kwargs}

    with pytest.raises(ValueError, match=message):
        Field(**arguments)
