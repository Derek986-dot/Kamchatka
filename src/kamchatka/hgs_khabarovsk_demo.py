"""Reproducible HGS fleet run on the real Khabarovsk map.

``python -m kamchatka.hgs_khabarovsk_demo`` loads the trusted Khabarovsk
snapshot in strict mode, fixes four short mandatory spans of the real road
``27242767`` together with the depot vertex, selects the plow-capable vehicles
from ``data/fleet/demo.json`` and hands them to the existing
:func:`kamchatka.hgs.plan_fleet`. Nothing here changes the planner: the demo
only pins the inputs and prints the verified plan.

The spans reference concrete vertices of one known map snapshot, so the map
is checked against an expected SHA-256 by default. If the snapshot changes the
command fails loudly instead of silently resolving different roads.

All reported times are summed from the *verified* steps of the returned plan
(``VehiclePlanStep.duration_us`` per :data:`~kamchatka.model.TravelMode`), never
from the HGS proposal matrix. A run that does not yield a fully re-validated
plan prints ``no_plan`` with the reason and never a fake route.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from .errors import KamchatkaError
from .exact import Task
from .fleet import FleetVehicle, VehicleCapability, load_fleet
from .graph import RoadGraph, load_graph
from .hgs import FleetPlan, FleetPlanStatus, HgsBudget, HgsUnavailableError, plan_fleet
from .model import SpanRef, TravelMode, VertexRef

__all__ = [
    "DEPOT",
    "EXPECTED_MAP_SHA256",
    "KHV_TASKS",
    "KhabarovskRun",
    "UnexpectedMapError",
    "VehicleBreakdown",
    "build_khabarovsk_graph",
    "build_khabarovsk_plow_fleet",
    "format_run",
    "main",
    "render_report",
    "run_khabarovsk_demo",
]

_ROOT: Final = Path(__file__).resolve().parents[2]
DEFAULT_MAP_PATH: Final = _ROOT / "data" / "input" / "khabarovsk.geojson"
DEFAULT_FLEET_PATH: Final = _ROOT / "data" / "fleet" / "demo.json"

# The trusted snapshot the fixed references below were validated against.
EXPECTED_MAP_SHA256: Final = (
    "66afbc1219c6c2e3fd36fec6034f8add11a71ac143a56f6067947e5a274c369b"
)

# One depot vertex and four short, separate directed spans of the same road.
DEPOT: Final = VertexRef(27242767, 0)
KHV_TASKS: Final = (
    Task("khv-1", SpanRef(27242767, 1, 2)),
    Task("khv-2", SpanRef(27242767, 4, 5)),
    Task("khv-3", SpanRef(27242767, 7, 8)),
    Task("khv-4", SpanRef(27242767, 10, 11)),
)


class UnexpectedMapError(KamchatkaError):
    """The loaded snapshot is not the one the fixed references were pinned to."""


@dataclass(frozen=True, slots=True)
class VehicleBreakdown:
    """Verified transit and service time of one vehicle route."""

    vehicle_id: str
    task_ids: tuple[str, ...]
    transit_us: int
    service_us: int

    @property
    def total_us(self) -> int:
        return self.transit_us + self.service_us

    @property
    def transit_s(self) -> float:
        return self.transit_us / 1_000_000.0

    @property
    def service_s(self) -> float:
        return self.service_us / 1_000_000.0

    @property
    def total_s(self) -> float:
        return self.total_us / 1_000_000.0


@dataclass(frozen=True, slots=True)
class KhabarovskRun:
    """One reproducible run: the graph, the verified plan and its timings."""

    graph: RoadGraph
    plan: FleetPlan
    breakdown: tuple[VehicleBreakdown, ...]
    elapsed_s: float


def build_khabarovsk_graph(
    map_path: str | Path = DEFAULT_MAP_PATH,
    *,
    verify_map_sha: bool = True,
) -> RoadGraph:
    """Load the map in strict mode, optionally pinned to the expected SHA-256."""
    graph = load_graph(map_path, strict_restrictions=True)
    if verify_map_sha and graph.map_sha256 != EXPECTED_MAP_SHA256:
        raise UnexpectedMapError(
            f"map {graph.data.source_path} has sha256 {graph.map_sha256}, "
            f"expected {EXPECTED_MAP_SHA256}"
        )
    return graph


def build_khabarovsk_plow_fleet(
    fleet_path: str | Path = DEFAULT_FLEET_PATH,
) -> tuple[FleetVehicle, ...]:
    """Load the catalog and keep only the plow-capable vehicles in catalog order."""
    return load_fleet(fleet_path).with_capability(VehicleCapability.PLOW)


def breakdown_of(plan: FleetPlan) -> tuple[VehicleBreakdown, ...]:
    """Sum transit and service time from the verified steps, per vehicle."""
    result: list[VehicleBreakdown] = []
    for vehicle in plan.vehicles:
        transit_us = sum(
            step.duration_us
            for step in vehicle.steps
            if step.mode is TravelMode.TRANSIT
        )
        service_us = sum(
            step.duration_us
            for step in vehicle.steps
            if step.mode is TravelMode.SERVICE
        )
        result.append(
            VehicleBreakdown(
                vehicle_id=vehicle.vehicle_id,
                task_ids=vehicle.task_ids,
                transit_us=transit_us,
                service_us=service_us,
            )
        )
    return tuple(result)


def run_khabarovsk_demo(
    *,
    map_path: str | Path = DEFAULT_MAP_PATH,
    fleet_path: str | Path = DEFAULT_FLEET_PATH,
    seed: int = 42,
    iterations: int = 80,
    verify_map_sha: bool = True,
) -> KhabarovskRun:
    """Build the pinned graph and fleet, then run the existing planner once."""
    graph = build_khabarovsk_graph(map_path, verify_map_sha=verify_map_sha)
    vehicles = build_khabarovsk_plow_fleet(fleet_path)

    started = time.perf_counter()
    plan = plan_fleet(
        graph,
        vehicles,
        DEPOT,
        KHV_TASKS,
        budget=HgsBudget(max_iterations=iterations),
        seed=seed,
    )
    elapsed_s = time.perf_counter() - started

    return KhabarovskRun(
        graph=graph,
        plan=plan,
        breakdown=breakdown_of(plan),
        elapsed_s=elapsed_s,
    )


def render_report(
    plan: FleetPlan,
    breakdown: Sequence[VehicleBreakdown],
    *,
    map_sha256: str,
    elapsed_s: float,
) -> str:
    """Human readable report of one run, complete or explicit ``no_plan``."""
    lines = [
        f"status: {plan.status.value}",
        f"map_sha256: {map_sha256}",
        f"seed: {plan.seed}",
        f"budget: {plan.budget.describe()}",
    ]
    if plan.pyvrp_version is not None:
        lines.append(f"pyvrp: {plan.pyvrp_version}")
    lines.append(f"calc_time: {elapsed_s:.3f} s")

    makespan_s = plan.makespan_s
    if plan.status is FleetPlanStatus.COMPLETE and makespan_s is not None:
        lines.append(f"makespan: {makespan_s:.6f} s")
        for vehicle in breakdown:
            lines.append(
                f"  {vehicle.vehicle_id}: tasks={list(vehicle.task_ids)} "
                f"transit={vehicle.transit_s:.6f} s "
                f"service={vehicle.service_s:.6f} s "
                f"total={vehicle.total_s:.6f} s"
            )
    else:
        lines.append(f"message: {plan.message or 'no verified plan'}")
    return "\n".join(lines)


def format_run(run: KhabarovskRun) -> str:
    """Render a completed or refused run using the graph's own map hash."""
    return render_report(
        run.plan,
        run.breakdown,
        map_sha256=run.graph.map_sha256,
        elapsed_s=run.elapsed_s,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point; returns a process exit code."""
    parser = argparse.ArgumentParser(
        description="Reproducible HGS run on the Khabarovsk map",
    )
    parser.add_argument("--map", default=str(DEFAULT_MAP_PATH))
    parser.add_argument("--fleet", default=str(DEFAULT_FLEET_PATH))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--iterations",
        type=int,
        default=80,
        help="HGS iteration budget tried for each makespan probe",
    )
    parser.add_argument(
        "--skip-sha-check",
        action="store_true",
        help="do not require the pinned Khabarovsk map sha256",
    )
    args = parser.parse_args(argv)

    try:
        run = run_khabarovsk_demo(
            map_path=args.map,
            fleet_path=args.fleet,
            seed=args.seed,
            iterations=args.iterations,
            verify_map_sha=not args.skip_sha_check,
        )
    except (HgsUnavailableError, UnexpectedMapError) as error:
        print(f"khabarovsk hgs demo unavailable: {error}")
        return 2

    print(format_run(run))
    return 0 if run.plan.status is FleetPlanStatus.COMPLETE else 1


if __name__ == "__main__":
    raise SystemExit(main())
