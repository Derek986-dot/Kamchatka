"""Tests for the mode B snow removal helpers in :mod:`kamchatka.removal`."""

from __future__ import annotations

import pytest

from kamchatka.removal import (
    DumpPoint,
    Portion,
    Trip,
    assert_within_capacity,
    choose_dump,
    plan_trips,
    snow_volume_m3,
    split_pile,
)

ML_PER_M3 = 1_000_000


def _dump_points() -> list[DumpPoint]:
    return [
        DumpPoint(dump_id="north", coordinates=(129.0, 48.0)),
        DumpPoint(dump_id="south", coordinates=(129.0, 47.0)),
    ]


def _travel_seconds(point: DumpPoint) -> float:
    if point.dump_id == "north":
        return 600.0
    return 120.0


# --- volume -----------------------------------------------------------------


def test_snow_volume_uses_area_depth_and_compaction() -> None:
    assert snow_volume_m3(100.0, 12.0) == pytest.approx(12.0)
    assert snow_volume_m3(200.0, 10.0, compaction_factor=0.5) == pytest.approx(10.0)


def test_snow_volume_is_zero_for_zero_inputs() -> None:
    assert snow_volume_m3(0.0, 12.0) == 0.0
    assert snow_volume_m3(100.0, 0.0) == 0.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"area_m2": -1.0}, "area_m2"),
        ({"snow_depth_cm": -1.0}, "snow_depth_cm"),
        ({"compaction_factor": -0.5}, "compaction_factor"),
        ({"area_m2": float("inf")}, "area_m2"),
        ({"area_m2": float("nan")}, "area_m2"),
        ({"area_m2": True}, "area_m2"),
        ({"snow_depth_cm": "deep"}, "snow_depth_cm"),
    ],
)
def test_snow_volume_rejects_invalid_values(
    kwargs: dict[str, object], message: str
) -> None:
    arguments: dict[str, object] = {"area_m2": 100.0, "snow_depth_cm": 12.0, **kwargs}

    with pytest.raises(ValueError, match=message):
        snow_volume_m3(**arguments)


# --- pile splitting ---------------------------------------------------------


def test_split_pile_splits_fifty_cubic_metres_into_three_portions() -> None:
    portions = split_pile("pile-a", 50.0, 20.0)

    assert len(portions) == 3
    assert [portion.volume_m3 for portion in portions] == pytest.approx([20.0, 20.0, 10.0])
    assert max(portion.volume_m3 for portion in portions) <= 20.0
    assert [portion.index for portion in portions] == [0, 1, 2]
    assert {portion.pile_id for portion in portions} == {"pile-a"}


def test_split_pile_returns_single_portion_within_capacity() -> None:
    portions = split_pile("pile-a", 15.0, 20.0)

    assert len(portions) == 1
    assert portions[0].volume_m3 == pytest.approx(15.0)


@pytest.mark.parametrize(
    ("volume", "capacity"),
    [
        (50.0, 20.0),
        (55.0, 20.0),
        (7.5, 2.5),
        (0.3, 0.1),
    ],
)
def test_portion_volumes_sum_to_original_in_millilitres(
    volume: float, capacity: float
) -> None:
    portions = split_pile(1, volume, capacity)

    expected_ml = round(volume * ML_PER_M3)
    assert sum(portion.volume_ml for portion in portions) == expected_ml
    assert max(portion.volume_ml for portion in portions) <= capacity * ML_PER_M3


def test_portion_from_m3_stores_exact_millilitres() -> None:
    portion = Portion.from_m3(pile_id="pile-a", index=0, volume_m3=50.0)

    assert portion.portion_id == "pile-a#0"
    assert portion.volume_ml == 50 * ML_PER_M3
    assert portion.volume_m3 == pytest.approx(50.0)


def test_portion_rejects_non_positive_volume_ml() -> None:
    with pytest.raises(ValueError, match="volume_ml"):
        Portion(portion_id="pile-a#0", pile_id="pile-a", index=0, volume_ml=0)


@pytest.mark.parametrize("volume", [0.0, -1.0, float("inf"), float("nan"), True, "5"])
def test_split_pile_rejects_non_positive_volume(volume: object) -> None:
    with pytest.raises(ValueError, match="volume_m3"):
        split_pile("pile-a", volume, 20.0)  # type: ignore[arg-type]


@pytest.mark.parametrize("capacity", [0.0, -20.0, float("inf"), float("nan"), None])
def test_split_pile_rejects_non_positive_capacity(capacity: object) -> None:
    with pytest.raises(ValueError, match="min_capacity_m3"):
        split_pile("pile-a", 50.0, capacity)  # type: ignore[arg-type]


# --- dump points and travel times -------------------------------------------


def test_dump_point_defaults_and_validation() -> None:
    dump = DumpPoint("north")

    assert dump.coordinates is None
    assert dump.unload_seconds == pytest.approx(300.0)

    with pytest.raises(ValueError, match="dump_id"):
        DumpPoint("")
    with pytest.raises(ValueError, match="unload_seconds"):
        DumpPoint("north", unload_seconds=-1.0)
    with pytest.raises(ValueError, match="coordinates"):
        DumpPoint("north", coordinates=(0.0, float("inf")))


def test_choose_dump_accepts_mapping_keyed_by_id() -> None:
    chosen = choose_dump(_dump_points(), {"north": 30.0, "south": 90.0})

    assert chosen.dump_id == "north"


def test_choose_dump_accepts_callable() -> None:
    def travel_time(point: DumpPoint) -> float:
        return 10.0 if point.dump_id == "south" else 99.0

    assert choose_dump(_dump_points(), travel_time).dump_id == "south"


def test_choose_dump_prefers_first_point_on_tie() -> None:
    dumps = [DumpPoint("north"), DumpPoint("south")]

    assert choose_dump(dumps, {"north": 5.0, "south": 5.0}).dump_id == "north"


def test_choose_dump_rejects_without_dump_points() -> None:
    with pytest.raises(ValueError, match="at least one dump point"):
        choose_dump([], {"north": 1.0})


def test_choose_dump_rejects_missing_travel_time() -> None:
    with pytest.raises(ValueError, match="north"):
        choose_dump([DumpPoint("north")], {})


def test_choose_dump_rejects_negative_travel_time() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        choose_dump([DumpPoint("north")], {"north": -1.0})


# --- trip planning ----------------------------------------------------------


def test_trip_load_never_exceeds_capacity() -> None:
    portions = [
        *split_pile("pile-a", 50.0, 20.0),
        *split_pile("pile-b", 35.0, 20.0),
    ]

    plan = plan_trips(portions, 20.0, _dump_points(), _travel_seconds)

    assert plan.trip_count == len(plan.trips) >= 1
    for trip in plan.trips:
        assert trip.load_ml <= 20 * ML_PER_M3
        assert trip.load_m3 <= 20.0
    assert_within_capacity(plan.trips, 20.0)


def test_every_trip_ends_at_a_dump_point() -> None:
    dumps = _dump_points()
    plan = plan_trips(split_pile("pile-a", 50.0, 20.0), 20.0, dumps, _travel_seconds)

    allowed = {dump.dump_id for dump in dumps}
    assert plan.trips
    for trip in plan.trips:
        assert isinstance(trip.unload_point, DumpPoint)
        assert trip.unload_point.dump_id in allowed
        assert trip.service_seconds == pytest.approx(300.0)


def test_plan_trips_picks_the_nearer_dump_by_time() -> None:
    plan = plan_trips(
        split_pile("pile-a", 15.0, 20.0), 20.0, _dump_points(), _travel_seconds
    )

    assert plan.trips[0].unload_point.dump_id == "south"


def test_plan_trips_reports_totals() -> None:
    plan = plan_trips(
        split_pile("pile-a", 50.0, 20.0), 20.0, _dump_points(), _travel_seconds
    )

    assert plan.trip_count == 3
    assert plan.total_loaded_ml == 50 * ML_PER_M3
    assert plan.total_loaded_m3 == pytest.approx(50.0)
    assert plan.total_service_seconds == pytest.approx(3 * 300.0)


def test_plan_trips_honours_explicit_unload_seconds() -> None:
    plan = plan_trips(
        split_pile("pile-a", 10.0, 20.0),
        20.0,
        _dump_points(),
        _travel_seconds,
        unload_seconds=45.0,
    )

    assert plan.trips[0].service_seconds == pytest.approx(45.0)
    assert plan.total_service_seconds == pytest.approx(45.0)


def test_plan_trips_with_no_portions_returns_empty_plan() -> None:
    plan = plan_trips([], 20.0, [], _travel_seconds)

    assert plan.trips == ()
    assert plan.trip_count == 0
    assert plan.total_loaded_ml == 0
    assert plan.total_loaded_m3 == 0.0
    assert plan.total_service_seconds == 0.0


def test_plan_trips_rejects_portion_above_capacity() -> None:
    oversized = Portion.from_m3(pile_id="pile-a", index=0, volume_m3=25.0)

    with pytest.raises(ValueError, match="more than the capacity"):
        plan_trips([oversized], 20.0, _dump_points(), _travel_seconds)


def test_plan_trips_rejects_non_positive_capacity() -> None:
    with pytest.raises(ValueError, match="capacity_m3"):
        plan_trips([], 0.0, [], _travel_seconds)


def test_plan_trips_requires_a_dump_point() -> None:
    with pytest.raises(ValueError, match="dump point"):
        plan_trips(split_pile("pile-a", 10.0, 20.0), 20.0, [], _travel_seconds)


# --- capacity validator -----------------------------------------------------


def test_assert_within_capacity_accepts_planned_trips() -> None:
    plan = plan_trips(
        split_pile("pile-a", 50.0, 20.0), 20.0, _dump_points(), _travel_seconds
    )

    assert assert_within_capacity(plan.trips, 20.0) is None


def test_assert_within_capacity_rejects_overloaded_trip() -> None:
    trip = Trip(
        trip_id="trip-1",
        portion_ids=("pile-a#0",),
        load_ml=25 * ML_PER_M3,
        unload_point=DumpPoint("north"),
        service_seconds=300.0,
    )

    with pytest.raises(ValueError, match="trip-1"):
        assert_within_capacity([trip], 20.0)
