"""Tests for the mode B (snow hauling) planner in :mod:`kamchatka.haul`.

The module stays importable without PyVRP: argument-validation checks always
run because :func:`plan_haul` validates its inputs before lazily importing
PyVRP, while the planning checks are skipped when the optional ``hgs`` extra is
absent. Each planning test re-checks the guide's acceptance criteria for stage
5: no trip exceeds capacity, a 50 m3 pile becomes 20/20/10 portions, the hauled
volume equals the pile volume, every trip ends at a dump site, and the nearest
dump is preferred.
"""

from __future__ import annotations

import importlib.util

import pytest
from routing_factories import MapBuilder

from kamchatka.errors import InvalidSolverInputError
from kamchatka.graph import RoadGraph
from kamchatka.haul import DumpSite, HaulTruck, Pile, plan_haul
from kamchatka.hgs import FleetPlanStatus, HgsBudget, HgsUnavailableError
from kamchatka.model import Direction, VertexRef

PYVRP_INSTALLED = importlib.util.find_spec("pyvrp") is not None

# A straight eastbound line at the equator: each 0.001 deg of longitude is about
# 111 m, so the four vertices sit at roughly 0, 111, 222 and 444 m.
DEPOT = VertexRef(1, 0)  # node 1
PILE = VertexRef(1, 1)  # node 2
NEAR_DUMP = VertexRef(1, 2)  # node 3
FAR_DUMP = VertexRef(1, 3)  # node 4


def _graph() -> RoadGraph:
    data = (
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0), (0.004, 0.0)],
            osm_nodes=(1, 2, 3, 4),
        )
        .build()
    )
    return RoadGraph(data)


def _require_pyvrp() -> None:
    pytest.importorskip("pyvrp")


def _truck(capacity_m3: float = 20.0, *, num_available: int = 1) -> HaulTruck:
    return HaulTruck(
        truck_id="tipper",
        transit_speed_kmh=30.0,
        capacity_m3=capacity_m3,
        num_available=num_available,
    )


def _dump(dump_id: str, ref: VertexRef, *, unload_seconds: float = 300.0) -> DumpSite:
    return DumpSite(dump_id=dump_id, ref=ref, unload_seconds=unload_seconds)


def _loads(plan) -> list[float]:
    return [trip.load_m3 for vehicle in plan.vehicles for trip in vehicle.trips]


# ------------------------------------------------------- always-on validation


@pytest.mark.parametrize(
    ("kwarg", "value", "message"),
    [
        ("trucks", (), "at least one truck"),
        ("dumps", (), "at least one dump site"),
        ("seed", True, "seed"),
        ("seed", "7", "seed"),
        ("max_reloads", -1, "max_reloads"),
        ("max_reloads", True, "max_reloads"),
    ],
)
def test_plan_haul_rejects_invalid_arguments(
    kwarg: str, value: object, message: str
) -> None:
    graph = _graph()
    arguments: dict[str, object] = {
        "trucks": [_truck()],
        "depot": DEPOT,
        "piles": [Pile("pile-a", PILE, 50.0)],
        "dumps": [_dump("near", NEAR_DUMP)],
        "seed": 0,
    }
    arguments[kwarg] = value

    with pytest.raises(InvalidSolverInputError, match=message):
        plan_haul(graph, **arguments)  # type: ignore[arg-type]


def test_plan_haul_rejects_duplicate_pile_ids() -> None:
    graph = _graph()

    with pytest.raises(InvalidSolverInputError, match="duplicate pile id"):
        plan_haul(
            graph,
            [_truck()],
            DEPOT,
            [Pile("dup", PILE, 10.0), Pile("dup", PILE, 5.0)],
            [_dump("near", NEAR_DUMP)],
        )


def test_plan_haul_rejects_duplicate_dump_ids() -> None:
    graph = _graph()

    with pytest.raises(InvalidSolverInputError, match="duplicate dump id"):
        plan_haul(
            graph,
            [_truck()],
            DEPOT,
            [Pile("pile-a", PILE, 10.0)],
            [_dump("dup", NEAR_DUMP), _dump("dup", FAR_DUMP)],
        )


def test_plan_haul_rejects_pile_outside_the_graph() -> None:
    graph = _graph()

    with pytest.raises(InvalidSolverInputError, match="pile"):
        plan_haul(
            graph,
            [_truck()],
            DEPOT,
            [Pile("pile-a", VertexRef(9, 0), 10.0)],
            [_dump("near", NEAR_DUMP)],
        )


def test_plan_haul_rejects_non_haul_truck() -> None:
    graph = _graph()

    with pytest.raises(InvalidSolverInputError, match="HaulTruck"):
        plan_haul(
            graph,
            ["not-a-truck"],  # type: ignore[list-item]
            DEPOT,
            [Pile("pile-a", PILE, 10.0)],
            [_dump("near", NEAR_DUMP)],
        )


@pytest.mark.parametrize(
    ("factory", "message"),
    [
        (lambda: Pile("p", PILE, 0.0), "volume_m3"),
        (lambda: DumpSite("d", NEAR_DUMP, unload_seconds=-1.0), "unload_seconds"),
        (lambda: HaulTruck("t", 30.0, 0.0), "capacity_m3"),
        (lambda: HaulTruck("t", 30.0, 20.0, num_available=0), "num_available"),
    ],
)
def test_value_objects_reject_invalid_fields(factory, message: str) -> None:
    with pytest.raises(InvalidSolverInputError, match=message):
        factory()


@pytest.mark.skipif(PYVRP_INSTALLED, reason="PyVRP is installed")
def test_plan_haul_requires_pyvrp() -> None:
    graph = _graph()

    with pytest.raises(HgsUnavailableError):
        plan_haul(
            graph,
            [_truck()],
            DEPOT,
            [Pile("pile-a", PILE, 50.0)],
            [_dump("near", NEAR_DUMP)],
        )


# ----------------------------------------------------------- planning (PyVRP)


def test_trip_load_never_exceeds_capacity() -> None:
    _require_pyvrp()
    graph = _graph()

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 50.0), Pile("pile-b", PILE, 35.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    for vehicle in plan.vehicles:
        for trip in vehicle.trips:
            assert trip.load_m3 <= vehicle.capacity_m3 + 1e-9


def test_fifty_cubic_metres_split_into_20_20_10() -> None:
    _require_pyvrp()
    graph = _graph()

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 50.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    assert sorted(_loads(plan)) == pytest.approx([10.0, 20.0, 20.0])
    assert plan.trip_count == 3


def test_total_hauled_volume_equals_pile_volume() -> None:
    _require_pyvrp()
    graph = _graph()

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 50.0), Pile("pile-b", PILE, 30.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.total_volume_m3 == pytest.approx(80.0)
    assert sum(_loads(plan)) == pytest.approx(80.0)


def test_every_trip_ends_at_a_dump_site() -> None:
    _require_pyvrp()
    graph = _graph()

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 50.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.vehicles
    for vehicle in plan.vehicles:
        for trip in vehicle.trips:
            assert trip.dump_id == "near"
            assert trip.unload_seconds == pytest.approx(300.0)


def test_nearest_dump_is_chosen() -> None:
    _require_pyvrp()
    graph = _graph()

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 15.0)],
        [_dump("far", FAR_DUMP), _dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    chosen = {trip.dump_id for vehicle in plan.vehicles for trip in vehicle.trips}
    assert chosen == {"near"}


def test_plan_reports_seed_budget_and_version() -> None:
    _require_pyvrp()
    graph = _graph()

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 15.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=250),
        seed=7,
    )

    assert plan.status is FleetPlanStatus.COMPLETE
    assert plan.seed == 7
    assert plan.budget.max_iterations == 250
    assert plan.budget.describe() == "max_iterations=250"
    assert plan.pyvrp_version == "0.12.2"


def test_same_seed_gives_the_same_plan() -> None:
    _require_pyvrp()
    graph = _graph()

    def shape(plan) -> list[tuple[str, tuple[str, ...], str]]:
        return [
            (vehicle.vehicle_id, trip.portion_ids, str(trip.dump_id))
            for vehicle in plan.vehicles
            for trip in vehicle.trips
        ]

    first = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 50.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
        seed=11,
    )
    second = plan_haul(
        graph,
        [_truck(20.0)],
        DEPOT,
        [Pile("pile-a", PILE, 50.0)],
        [_dump("near", NEAR_DUMP)],
        budget=HgsBudget(max_iterations=500),
        seed=11,
    )

    assert first.status is FleetPlanStatus.COMPLETE
    assert second.status is FleetPlanStatus.COMPLETE
    assert shape(first) == shape(second)


def test_unreachable_pile_reports_no_plan() -> None:
    _require_pyvrp()
    data = (
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(1, 2),
        )
        .way(
            2,
            [(0.001, 0.0), (0.002, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(2, 3),
        )
        .build()
    )
    graph = RoadGraph(data)

    plan = plan_haul(
        graph,
        [_truck(20.0)],
        VertexRef(1, 0),
        [Pile("pile-a", VertexRef(1, 1), 10.0)],
        [_dump("far", VertexRef(2, 1))],
        budget=HgsBudget(max_iterations=100),
    )

    assert plan.status is FleetPlanStatus.NO_PLAN
    assert plan.message is not None
    assert "cannot be reached" in plan.message
