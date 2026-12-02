"""Mode B ("snow hauling") planner built on PyVRP's reload-depot support.

Stage 5 of the guide turns dump trucks into a capacitated VRP with multi-trip
routes: every pile of snow is split into portions no larger than the smallest
truck, portions are picked up by a truck, and the truck unloads at a dump site
whenever its load reaches capacity. PyVRP 0.12 models this with ``pickup``
clients, an integer ``capacity`` on the vehicle type, and ``reload_depots`` plus
``max_reloads`` so the load resets after each unload.

The module never imports PyVRP at import time: :func:`plan_haul` imports it
lazily and raises :class:`~kamchatka.hgs.HgsUnavailableError` when the optional
``hgs`` extra is missing, exactly like :mod:`kamchatka.hgs`.

Two guide details are handled after the HGS solve because PyVRP models neither:

* PyVRP does not force a final unload, so a route can return to the depot with
  snow still in the body. The decoder normalises the last trip by inserting the
  fastest dump site, so **every trip ends at a dump site**.
* A reload depot has no service duration, so the configured unload time is
  added to each decoded trip and to the KPI totals rather than to the solver
  objective. The solver therefore minimises travel time only; the unload time
  is a per-trip constant reported to the caller.
"""

from __future__ import annotations

import heapq
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from importlib.metadata import PackageNotFoundError, version
from itertools import count, pairwise
from math import isfinite
from typing import Any, Final

from .errors import EdgeUnavailableError, InvalidSolverInputError, UnknownWayError
from .exact import quantize_mm, quantize_us
from .graph import RoadGraph, Scenario
from .hgs import FleetPlanStatus, HgsBudget, HgsUnavailableError
from .model import NodeId, TravelMode, VertexRef
from .removal import DEFAULT_UNLOAD_SECONDS, Portion, split_pile

__all__ = [
    "DumpSite",
    "HaulPlan",
    "HaulTrip",
    "HaulTruck",
    "HaulVehiclePlan",
    "Pile",
    "plan_haul",
]

_ML_PER_M3: Final = 1_000_000
_HOME_NAME: Final = "__home__"
_DUMP_PREFIX: Final = "__dump__:"
_PORTION_PREFIX: Final = "__portion__:"


# ------------------------------------------------------------------ validation


def _require_identifier(value: object, *, field_name: str) -> int | str:
    if isinstance(value, bool):
        raise InvalidSolverInputError(f"{field_name} must be a non-empty integer or string")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value:
        return value
    raise InvalidSolverInputError(f"{field_name} must be a non-empty integer or string")


def _require_finite_number(value: object, *, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise InvalidSolverInputError(f"{field_name} must be a number")
    number = float(value)
    if not isfinite(number):
        raise InvalidSolverInputError(f"{field_name} must be a finite number")
    return number


def _require_positive(value: object, *, field_name: str) -> float:
    number = _require_finite_number(value, field_name=field_name)
    if number <= 0:
        raise InvalidSolverInputError(f"{field_name} must be positive")
    return number


def _require_non_negative(value: object, *, field_name: str) -> float:
    number = _require_finite_number(value, field_name=field_name)
    if number < 0:
        raise InvalidSolverInputError(f"{field_name} must be non-negative")
    return number


def _to_ml(value_m3: object, *, field_name: str) -> int:
    number = _require_positive(value_m3, field_name=field_name)
    millilitres = int(
        (Decimal(repr(number)) * _ML_PER_M3).to_integral_value(rounding=ROUND_HALF_UP)
    )
    if millilitres <= 0:
        raise InvalidSolverInputError(f"{field_name} rounds to zero millilitres")
    return millilitres


# ---------------------------------------------------------------- value objects


@dataclass(frozen=True, slots=True)
class Pile:
    """One loading point: a heap or windrow of snow at a graph vertex."""

    pile_id: int | str
    ref: VertexRef
    volume_m3: float

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "pile_id", _require_identifier(self.pile_id, field_name="pile_id")
        )
        if not isinstance(self.ref, VertexRef):
            raise InvalidSolverInputError("ref must be a VertexRef")
        object.__setattr__(
            self, "volume_m3", _require_positive(self.volume_m3, field_name="volume_m3")
        )


@dataclass(frozen=True, slots=True)
class DumpSite:
    """One place where a full truck unloads, with its unload time."""

    dump_id: int | str
    ref: VertexRef
    unload_seconds: float = DEFAULT_UNLOAD_SECONDS

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "dump_id", _require_identifier(self.dump_id, field_name="dump_id")
        )
        if not isinstance(self.ref, VertexRef):
            raise InvalidSolverInputError("ref must be a VertexRef")
        object.__setattr__(
            self,
            "unload_seconds",
            _require_non_negative(self.unload_seconds, field_name="unload_seconds"),
        )


@dataclass(frozen=True, slots=True)
class HaulTruck:
    """One dump-truck type: capacity, transit speed and how many are available."""

    truck_id: str
    transit_speed_kmh: float
    capacity_m3: float
    num_available: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.truck_id, str) or not self.truck_id:
            raise InvalidSolverInputError("truck_id must be a non-empty string")
        object.__setattr__(
            self,
            "transit_speed_kmh",
            _require_positive(self.transit_speed_kmh, field_name="transit_speed_kmh"),
        )
        object.__setattr__(
            self,
            "capacity_m3",
            _require_positive(self.capacity_m3, field_name="capacity_m3"),
        )
        if (
            isinstance(self.num_available, bool)
            or not isinstance(self.num_available, int)
            or self.num_available < 1
        ):
            raise InvalidSolverInputError("num_available must be an integer >= 1")


@dataclass(frozen=True, slots=True)
class HaulTrip:
    """One loaded trip of a truck: pick-ups followed by one unload at a dump."""

    trip_id: str
    portion_ids: tuple[str, ...]
    load_ml: int
    dump_id: int | str
    travel_us: int
    unload_seconds: float
    distance_mm: int

    @property
    def load_m3(self) -> float:
        return self.load_ml / _ML_PER_M3

    @property
    def travel_s(self) -> float:
        return self.travel_us / 1_000_000.0

    @property
    def duration_s(self) -> float:
        """Travel to the dump plus the unload time at that dump."""
        return self.travel_s + self.unload_seconds


@dataclass(frozen=True, slots=True)
class HaulVehiclePlan:
    """One truck's trips, plus the empty return to the depot after the last dump."""

    vehicle_id: str
    capacity_m3: float
    trips: tuple[HaulTrip, ...]
    deadhead_us: int
    deadhead_distance_mm: int

    @property
    def trip_count(self) -> int:
        return len(self.trips)

    @property
    def total_loaded_ml(self) -> int:
        return sum(trip.load_ml for trip in self.trips)

    @property
    def total_loaded_m3(self) -> float:
        return self.total_loaded_ml / _ML_PER_M3

    @property
    def total_duration_s(self) -> float:
        return sum(trip.duration_s for trip in self.trips) + self.deadhead_us / 1_000_000.0

    @property
    def total_distance_m(self) -> float:
        return (sum(trip.distance_mm for trip in self.trips) + self.deadhead_distance_mm) / 1000.0


@dataclass(frozen=True, slots=True)
class HaulPlan:
    """A complete, verified hauling plan or an explicit ``no_plan`` outcome."""

    status: FleetPlanStatus
    vehicles: tuple[HaulVehiclePlan, ...]
    total_volume_m3: float
    trip_count: int
    seed: int
    budget: HgsBudget
    message: str | None
    pyvrp_version: str | None


# ---------------------------------------------------------------- graph helpers


def _resolve_node(graph: RoadGraph, ref: object, role: str) -> NodeId:
    """Resolve a vertex reference into its network node."""
    try:
        parsed = ref if isinstance(ref, VertexRef) else VertexRef(*ref)  # type: ignore[misc]
    except (TypeError, ValueError) as error:
        raise InvalidSolverInputError(f"invalid {role} {ref!r}") from error
    if (
        isinstance(parsed.way_id, bool)
        or not isinstance(parsed.way_id, int)
        or isinstance(parsed.vertex_index, bool)
        or not isinstance(parsed.vertex_index, int)
    ):
        raise InvalidSolverInputError(f"{role} {parsed!r} must use integer fields")
    try:
        way = graph.get_way(parsed.way_id)
    except UnknownWayError as error:
        raise InvalidSolverInputError(
            f"{role} way {parsed.way_id!r} is not present in the graph"
        ) from error
    if not 0 <= parsed.vertex_index < way.vertex_count:
        raise InvalidSolverInputError(
            f"{role} vertex {parsed.vertex_index!r} is outside way {parsed.way_id!r}"
        )
    return way.node_id(parsed.vertex_index)


def _shortest(
    graph: RoadGraph,
    scenario: Scenario,
    source: NodeId,
) -> dict[NodeId, tuple[int, int]]:
    """Lexicographic ``(duration_us, distance_mm)`` shortest travel times.

    A surrogate for HGS: it walks the directed road edges without turn state and
    skips edges the scenario closes or leaves undefined. This mirrors the mode A
    planner so hauling and ploughing use comparable travel costs.
    """
    best: dict[NodeId, tuple[int, int]] = {source: (0, 0)}
    sequence = count()
    heap: list[tuple[int, int, int, NodeId]] = [(0, 0, next(sequence), source)]
    while heap:
        duration_us, distance_mm, _, node = heapq.heappop(heap)
        if best.get(node) != (duration_us, distance_mm):
            continue
        for edge in graph.outgoing(node):
            try:
                cost = graph.edge_cost(edge.key, TravelMode.TRANSIT, scenario)
            except EdgeUnavailableError:
                continue
            next_us = duration_us + quantize_us(cost.duration_s)
            next_mm = distance_mm + quantize_mm(cost.distance_m)
            previous = best.get(edge.to_node)
            if previous is not None and previous <= (next_us, next_mm):
                continue
            best[edge.to_node] = (next_us, next_mm)
            heapq.heappush(heap, (next_us, next_mm, next(sequence), edge.to_node))
    return best


def _require_pyvrp() -> tuple[Any, str]:
    """Import the PyVRP builder or raise a clear optional-dependency error."""
    try:
        from pyvrp import Model
    except ImportError as error:
        raise HgsUnavailableError(
            "PyVRP is not installed; install the optional 'hgs' extra "
            "(pip install 'kamchatka[hgs]')"
        ) from error
    try:
        installed = version("pyvrp")
    except PackageNotFoundError:  # pragma: no cover - metadata always present
        installed = "unknown"
    return Model, installed


def _no_plan(
    seed: int,
    budget: HgsBudget,
    message: str,
    pyvrp_version: str,
) -> HaulPlan:
    return HaulPlan(
        status=FleetPlanStatus.NO_PLAN,
        vehicles=(),
        total_volume_m3=0.0,
        trip_count=0,
        seed=seed,
        budget=budget,
        message=message,
        pyvrp_version=pyvrp_version,
    )


def _arc_value(travel: tuple[int, int] | None) -> tuple[int, int] | None:
    """Convert ``_shortest``'s ``(duration_us, distance_mm)`` to ``(mm, us)``."""
    if travel is None:
        return None
    return travel[1], travel[0]


def _put_arc(
    arcs: dict[tuple[int, int], tuple[int, int]],
    source: int,
    target: int,
    travel: tuple[int, int] | None,
) -> None:
    """Record one reachable arc, skipping pairs the road graph cannot join."""
    value = _arc_value(travel)
    if value is not None:
        arcs[(source, target)] = value


def plan_haul(
    graph: RoadGraph,
    trucks: Sequence[HaulTruck],
    depot: VertexRef,
    piles: Sequence[Pile],
    dumps: Sequence[DumpSite],
    *,
    budget: HgsBudget | None = None,
    seed: int = 0,
    max_reloads: int | None = None,
) -> HaulPlan:
    """Plan hauling of ``piles`` to ``dumps`` by ``trucks`` from one ``depot``.

    Every pile is split into portions no larger than the smallest truck so that
    each portion always fits a body. HGS then assigns portions to trucks and
    sequences the pick-ups; PyVRP's reload depots reset the load after each
    unload. The result is decoded into explicit trips and every trip is
    normalised to end at a dump site.

    Raises :class:`~kamchatka.hgs.HgsUnavailableError` when PyVRP is missing and
    ``InvalidSolverInputError`` for invalid arguments.
    """
    if not isinstance(graph, RoadGraph):
        raise InvalidSolverInputError(f"graph must be a RoadGraph, got {graph!r}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise InvalidSolverInputError(f"seed must be an integer, got {seed!r}")
    active_budget = HgsBudget() if budget is None else budget
    if not isinstance(active_budget, HgsBudget):
        raise InvalidSolverInputError(f"budget must be an HgsBudget, got {budget!r}")

    truck_list = tuple(trucks)
    if not truck_list:
        raise InvalidSolverInputError("at least one truck is required")
    for truck in truck_list:
        if not isinstance(truck, HaulTruck):
            raise InvalidSolverInputError(f"trucks must be HaulTruck instances, got {truck!r}")

    pile_list = tuple(piles)
    seen_piles: set[int | str] = set()
    for pile in pile_list:
        if not isinstance(pile, Pile):
            raise InvalidSolverInputError(f"piles must be Pile instances, got {pile!r}")
        if pile.pile_id in seen_piles:
            raise InvalidSolverInputError(f"duplicate pile id {pile.pile_id!r}")
        seen_piles.add(pile.pile_id)

    dump_list = tuple(dumps)
    if not dump_list:
        raise InvalidSolverInputError("at least one dump site is required")
    seen_dumps: set[int | str] = set()
    for site in dump_list:
        if not isinstance(site, DumpSite):
            raise InvalidSolverInputError(f"dumps must be DumpSite instances, got {site!r}")
        if site.dump_id in seen_dumps:
            raise InvalidSolverInputError(f"duplicate dump id {site.dump_id!r}")
        seen_dumps.add(site.dump_id)

    if max_reloads is not None and (
        isinstance(max_reloads, bool)
        or not isinstance(max_reloads, int)
        or max_reloads < 0
    ):
        raise InvalidSolverInputError("max_reloads must be an integer >= 0 or None")

    depot_node = _resolve_node(graph, depot, "depot")
    pile_nodes = tuple(
        _resolve_node(graph, pile.ref, f"pile {pile.pile_id!r}") for pile in pile_list
    )
    dump_nodes = tuple(
        _resolve_node(graph, site.ref, f"dump {site.dump_id!r}") for site in dump_list
    )

    Model, pyvrp_version = _require_pyvrp()

    if not pile_list:
        return HaulPlan(
            status=FleetPlanStatus.COMPLETE,
            vehicles=(),
            total_volume_m3=0.0,
            trip_count=0,
            seed=seed,
            budget=active_budget,
            message=None,
            pyvrp_version=pyvrp_version,
        )

    capacities_ml = tuple(
        _to_ml(truck.capacity_m3, field_name=f"truck {truck.truck_id!r} capacity")
        for truck in truck_list
    )
    min_capacity_m3 = min(truck.capacity_m3 for truck in truck_list)

    portions: list[tuple[Portion, NodeId]] = []
    for pile, node in zip(pile_list, pile_nodes, strict=True):
        try:
            split = split_pile(pile.pile_id, pile.volume_m3, min_capacity_m3)
        except ValueError as error:
            raise InvalidSolverInputError(f"pile {pile.pile_id!r}: {error}") from error
        portions.extend((portion, node) for portion in split)

    portion_count = len(portions)
    dump_count = len(dump_list)
    if any(portion.volume_ml > min(capacities_ml) for portion, _ in portions):
        # Defensive: split_pile packs to min_capacity_m3, so this never fires.
        raise InvalidSolverInputError(  # pragma: no cover - internal invariant
            "a split portion exceeds the smallest truck capacity"
        )

    model = Model()
    home = model.add_depot(0.0, 0.0, name=_HOME_NAME)
    portion_my_index: dict[str, int] = {}
    client_models = []
    for index, (portion, _node) in enumerate(portions):
        my_index = 1 + index
        portion_my_index[portion.portion_id] = my_index
        client_models.append(
            model.add_client(
                float(my_index),
                0.0,
                pickup=portion.volume_ml,
                service_duration=0,
                name=f"{_PORTION_PREFIX}{portion.portion_id}",
            )
        )
    dump_my_index: dict[int | str, int] = {}
    dump_models = []
    for index, site in enumerate(dump_list):
        my_index = 1 + portion_count + index
        dump_my_index[site.dump_id] = my_index
        dump_models.append(
            model.add_depot(float(my_index), 0.0, name=f"{_DUMP_PREFIX}{site.dump_id}")
        )
    locations = [home, *client_models, *dump_models]

    effective_max_reloads = portion_count + 1 if max_reloads is None else max_reloads
    truck_arcs: list[dict[tuple[int, int], tuple[int, int]]] = []
    truck_travel: list[dict[str, list[dict[NodeId, tuple[int, int]]]]] = []
    for truck in truck_list:
        scenario = graph.new_scenario(transit_speed_kmh=truck.transit_speed_kmh)
        from_home = _shortest(graph, scenario, depot_node)
        from_portion = [_shortest(graph, scenario, node) for _portion, node in portions]
        from_dump = [_shortest(graph, scenario, node) for node in dump_nodes]

        arcs: dict[tuple[int, int], tuple[int, int]] = {}

        for index, (_portion, node) in enumerate(portions):
            my_index = 1 + index
            _put_arc(arcs, 0, my_index, from_home.get(node))
            _put_arc(arcs, my_index, 0, from_portion[index].get(depot_node))
        for index, node in enumerate(dump_nodes):
            my_index = 1 + portion_count + index
            _put_arc(arcs, 0, my_index, from_home.get(node))
            _put_arc(arcs, my_index, 0, from_dump[index].get(depot_node))
        for source, (_portion, _source_node) in enumerate(portions):
            for target, (_other, target_node) in enumerate(portions):
                if source == target:
                    continue
                _put_arc(arcs, 1 + source, 1 + target, from_portion[source].get(target_node))
        for index, (_portion, node) in enumerate(portions):
            for dump_index, dump_node in enumerate(dump_nodes):
                _put_arc(
                    arcs,
                    1 + index,
                    1 + portion_count + dump_index,
                    from_portion[index].get(dump_node),
                )
                _put_arc(
                    arcs,
                    1 + portion_count + dump_index,
                    1 + index,
                    from_dump[dump_index].get(node),
                )
        for source, _source_node in enumerate(dump_nodes):
            for target, target_node in enumerate(dump_nodes):
                if source == target:
                    continue
                _put_arc(
                    arcs,
                    1 + portion_count + source,
                    1 + portion_count + target,
                    from_dump[source].get(target_node),
                )

        profile = model.add_profile(name=truck.truck_id)
        for (source, target), (distance_mm, duration_us) in arcs.items():
            model.add_edge(
                locations[source],
                locations[target],
                distance=distance_mm,
                duration=duration_us,
                profile=profile,
            )
        model.add_vehicle_type(
            num_available=truck.num_available,
            capacity=capacities_ml[len(truck_arcs)],
            start_depot=home,
            end_depot=home,
            reload_depots=dump_models,
            max_reloads=effective_max_reloads,
            unit_distance_cost=0,
            unit_duration_cost=1,
            profile=profile,
            name=truck.truck_id,
        )
        truck_arcs.append(arcs)
        truck_travel.append(
            {"home": from_home, "portion": from_portion, "dump": from_dump}
        )

    for index, (portion, _node) in enumerate(portions):
        reachable = any(
            (0, 1 + index) in arcs
            and (
                (1 + index, 0) in arcs
                or any(
                    (1 + index, 1 + portion_count + dump_index) in arcs
                    and (1 + portion_count + dump_index, 0) in arcs
                    for dump_index in range(dump_count)
                )
            )
            for arcs in truck_arcs
        )
        if not reachable:
            return _no_plan(
                seed,
                active_budget,
                f"portion {portion.portion_id!r} cannot be reached from and "
                "returned to the depot by any truck",
                pyvrp_version,
            )

    result = model.solve(
        stop=active_budget.stop(),
        seed=seed,
        collect_stats=False,
        display=False,
    )
    if not result.is_feasible():
        return _no_plan(
            seed,
            active_budget,
            "HGS found no feasible hauling plan within the configured budget",
            pyvrp_version,
        )
    solution = result.best
    if not solution.is_complete():
        return _no_plan(
            seed,
            active_budget,
            "HGS did not collect every portion within the configured budget",
            pyvrp_version,
        )

    data = model.data()
    name_by_index = {
        index: data.location(index).name for index in range(data.num_locations)
    }
    my_by_name: dict[str, int] = {_HOME_NAME: 0}
    my_by_name.update(
        {f"{_PORTION_PREFIX}{portion_id}": index for portion_id, index in portion_my_index.items()}
    )
    my_by_name.update(
        {f"{_DUMP_PREFIX}{dump_id}": index for dump_id, index in dump_my_index.items()}
    )
    internal_to_my = {
        internal: my_by_name[name_by_index[internal]] for internal in name_by_index
    }

    vehicles_out: list[HaulVehiclePlan] = []
    type_ordinals: dict[int, int] = {}
    for route in solution.routes():
        type_index = route.vehicle_type()
        if not 0 <= type_index < len(truck_list):
            return _no_plan(
                seed, active_budget, "an HGS route references an unknown truck type", pyvrp_version
            )
        truck = truck_list[type_index]
        ordinal = type_ordinals.get(type_index, 0)
        type_ordinals[type_index] = ordinal + 1
        vehicle_id = truck.truck_id if truck.num_available == 1 else f"{truck.truck_id}#{ordinal}"
        arcs = truck_arcs[type_index]
        travel = truck_travel[type_index]

        trips_out: list[HaulTrip] = []
        last_my: int | None = None
        for raw_trip in route.trips():
            visits_internal = list(raw_trip.visits())
            if not visits_internal:
                continue
            visit_my = [internal_to_my[visit] for visit in visits_internal]
            portion_ids: list[str] = []
            load_ml = 0
            for my_index in visit_my:
                portion = portions[my_index - 1][0]
                portion_ids.append(portion.portion_id)
                load_ml += portion.volume_ml

            start_my = internal_to_my[raw_trip.start_depot()]
            end_internal = raw_trip.end_depot()
            end_name = name_by_index[end_internal]
            if end_name == _HOME_NAME:
                last_visit_my = visit_my[-1]
                best_dump: int | None = None
                best_duration: int | None = None
                for dump_index in range(dump_count):
                    candidate = travel["portion"][last_visit_my - 1].get(dump_nodes[dump_index])
                    if candidate is None:
                        continue
                    if best_duration is None or candidate[0] < best_duration:
                        best_duration = candidate[0]
                        best_dump = dump_index
                if best_dump is None:
                    return _no_plan(
                        seed,
                        active_budget,
                        "a truck cannot reach any dump site to unload",
                        pyvrp_version,
                    )
                end_my = 1 + portion_count + best_dump
                site = dump_list[best_dump]
            else:
                if not end_name.startswith(_DUMP_PREFIX):
                    return _no_plan(
                        seed,
                        active_budget,
                        "an HGS trip ends at a location that is not a dump site",
                        pyvrp_version,
                    )
                end_my = internal_to_my[end_internal]
                site = dump_list[end_my - (1 + portion_count)]

            sequence = [start_my, *visit_my, end_my]
            travel_us = 0
            distance_mm = 0
            for source, target in pairwise(sequence):
                arc = arcs.get((source, target))
                if arc is None:
                    return _no_plan(
                        seed,
                        active_budget,
                        "an HGS trip uses an unroutable leg",
                        pyvrp_version,
                    )
                distance_mm += arc[0]
                travel_us += arc[1]

            trips_out.append(
                HaulTrip(
                    trip_id=f"{vehicle_id}-trip-{len(trips_out) + 1}",
                    portion_ids=tuple(portion_ids),
                    load_ml=load_ml,
                    dump_id=site.dump_id,
                    travel_us=travel_us,
                    unload_seconds=site.unload_seconds,
                    distance_mm=distance_mm,
                )
            )
            last_my = end_my

        if not trips_out:
            continue
        deadhead_us = 0
        deadhead_mm = 0
        if last_my is not None and last_my != 0:
            arc = arcs.get((last_my, 0))
            if arc is not None:
                deadhead_mm, deadhead_us = arc
        vehicles_out.append(
            HaulVehiclePlan(
                vehicle_id=vehicle_id,
                capacity_m3=truck.capacity_m3,
                trips=tuple(trips_out),
                deadhead_us=deadhead_us,
                deadhead_distance_mm=deadhead_mm,
            )
        )

    total_loaded_ml = sum(vehicle.total_loaded_ml for vehicle in vehicles_out)
    expected_ml = sum(portion.volume_ml for portion, _node in portions)
    if total_loaded_ml != expected_ml:
        return _no_plan(
            seed,
            active_budget,
            "the decoded plan does not haul every portion exactly once",
            pyvrp_version,
        )
    for vehicle in vehicles_out:
        for trip in vehicle.trips:
            if trip.load_m3 > vehicle.capacity_m3 + 1e-9:
                return _no_plan(
                    seed,
                    active_budget,
                    f"trip {trip.trip_id!r} exceeds its truck capacity",
                    pyvrp_version,
                )

    return HaulPlan(
        status=FleetPlanStatus.COMPLETE,
        vehicles=tuple(vehicles_out),
        total_volume_m3=total_loaded_ml / _ML_PER_M3,
        trip_count=sum(vehicle.trip_count for vehicle in vehicles_out),
        seed=seed,
        budget=active_budget,
        message=None,
        pyvrp_version=pyvrp_version,
    )
