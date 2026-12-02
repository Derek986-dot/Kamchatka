"""Synthetic two-vehicle fleet demo for the optional HGS planner.

``python -m kamchatka.hgs_demo`` loads ``data/fleet/demo.json``, builds a small
synthetic road network with one depot and four mandatory directed tasks, and
prints the verified makespan plan. Two spatial branches make it worthwhile to
split the work between the slower tractor and the faster snowplow: using both
vehicles shortens the longest route compared with either vehicle alone.

The network is authored as GeoJSON and loaded through the ordinary map loader,
so the demo exercises the real graph, turn engine and validator rather than a
test-only shortcut.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from .exact import Task
from .fleet import FleetVehicle, VehicleCapability, load_fleet
from .graph import RoadGraph
from .hgs import FleetPlan, FleetPlanStatus, HgsBudget, HgsUnavailableError, plan_fleet
from .loader import load_map
from .model import SpanRef, VertexRef

__all__ = [
    "DemoGraph",
    "DemoScenario",
    "build_demo_graph",
    "build_demo_scenario",
    "main",
]

DEPOT_WAY: Final = 100
DEPOT_VERTEX: Final = 0

# Two radial branches from a shared depot node; all roads are bidirectional so
# every task can be entered and left independently.
_DEMO_WAYS: Final = (
    {
        "id": 100,
        "name": "East branch",
        "osm_nodes": (9000, 1001, 1002, 1003),
        "coordinates": (
            (0.0100, 0.0100),
            (0.0130, 0.0100),
            (0.0140, 0.0100),
            (0.0150, 0.0100),
        ),
    },
    {
        "id": 200,
        "name": "North branch",
        "osm_nodes": (9000, 2001, 2002, 2003),
        "coordinates": (
            (0.0100, 0.0100),
            (0.0100, 0.0130),
            (0.0100, 0.0140),
            (0.0100, 0.0150),
        ),
    },
)

_DEMO_TASKS: Final = (
    ("east-1", SpanRef(100, 1, 2)),
    ("east-2", SpanRef(100, 2, 3)),
    ("north-1", SpanRef(200, 1, 2)),
    ("north-2", SpanRef(200, 2, 3)),
)


@dataclass(frozen=True, slots=True)
class DemoGraph:
    """The loaded synthetic graph together with its depot and mandatory tasks."""

    graph: RoadGraph
    depot: VertexRef
    tasks: tuple[Task, ...]


@dataclass(frozen=True, slots=True)
class DemoScenario:
    """A demo graph plus the plow-capable vehicles from a fleet catalog."""

    graph: RoadGraph
    depot: VertexRef
    tasks: tuple[Task, ...]
    vehicles: tuple[FleetVehicle, ...]


def _demo_collection() -> dict[str, object]:
    features: list[dict[str, object]] = []
    for way in _DEMO_WAYS:
        features.append(
            {
                "type": "Feature",
                "id": way["id"],
                "osm_nodes": list(way["osm_nodes"]),  # type: ignore[arg-type]
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [lon, lat] for lon, lat in way["coordinates"]  # type: ignore[union-attr]
                    ],
                },
                "properties": {
                    "direction": "both",
                    "name": way["name"],
                    "width_m": 6.0,
                },
            }
        )
    return {"type": "FeatureCollection", "features": features, "turn_restrictions": []}


def build_demo_graph() -> DemoGraph:
    """Load the synthetic demo network into a fresh :class:`RoadGraph`."""
    collection = _demo_collection()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "demo.geojson"
        path.write_text(json.dumps(collection), encoding="utf-8")
        data = load_map(path)
    graph = RoadGraph(data, strict_restrictions=False)
    tasks = tuple(Task(task_id=task_id, span=span) for task_id, span in _DEMO_TASKS)
    return DemoGraph(graph=graph, depot=VertexRef(DEPOT_WAY, DEPOT_VERTEX), tasks=tasks)


def build_demo_scenario(fleet_path: str | Path) -> DemoScenario:
    """Combine the demo graph with the ``plow`` vehicles of ``fleet_path``."""
    demo = build_demo_graph()
    vehicles = load_fleet(fleet_path).with_capability(VehicleCapability.PLOW)
    return DemoScenario(
        graph=demo.graph,
        depot=demo.depot,
        tasks=demo.tasks,
        vehicles=vehicles,
    )


def _print_plan(plan: FleetPlan) -> None:
    print(f"status: {plan.status.value}")
    print(f"seed: {plan.seed}")
    print(f"budget: {plan.budget.describe()}")
    if plan.pyvrp_version is not None:
        print(f"pyvrp: {plan.pyvrp_version}")
    if plan.status is FleetPlanStatus.COMPLETE and plan.makespan_us is not None:
        print(f"makespan: {plan.makespan_us / 1_000_000.0:.1f} s")
        for vehicle in plan.vehicles:
            print(
                f"  {vehicle.vehicle_id}: tasks={list(vehicle.task_ids)} "
                f"distance={vehicle.distance_mm / 1000.0:.1f} m "
                f"duration={vehicle.duration_us / 1_000_000.0:.1f} s"
            )
    elif plan.message is not None:
        print(f"message: {plan.message}")


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point; returns a process exit code."""
    parser = argparse.ArgumentParser(description="HGS two-vehicle fleet demo")
    parser.add_argument("--fleet", default="data/fleet/demo.json")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--iterations",
        type=int,
        default=300,
        help="HGS iteration budget tried for each makespan probe",
    )
    args = parser.parse_args(argv)

    budget = HgsBudget(max_iterations=args.iterations)
    try:
        scenario = build_demo_scenario(args.fleet)
        plan = plan_fleet(
            scenario.graph,
            scenario.vehicles,
            scenario.depot,
            scenario.tasks,
            budget=budget,
            seed=args.seed,
        )
    except HgsUnavailableError as error:
        print(f"HGS demo unavailable: {error}")
        return 2

    _print_plan(plan)
    return 0 if plan.status is FleetPlanStatus.COMPLETE else 1


if __name__ == "__main__":
    raise SystemExit(main())
