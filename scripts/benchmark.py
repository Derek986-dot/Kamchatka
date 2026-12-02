#!/usr/bin/env python
"""Benchmark graph, matrix and solve time on synthetic cities.

For every requested size the script generates a synthetic grid city with
``scripts/make_synthetic_city.py``, loads it, builds the road graph and, when the
optional PyVRP extra is installed, asks the HGS fleet planner for a plan. Results
are printed as a table and can be written to CSV.

The benchmark degrades gracefully: a missing matrix builder or solver is
reported as ``n/a`` together with an explanation instead of aborting the run.

Usage::

    python scripts/benchmark.py --sizes 1000 5000 --csv data/sample/bench.csv
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kamchatka.graph import RoadGraph  # noqa: E402
from kamchatka.loader import load_map  # noqa: E402

GENERATOR = Path(__file__).resolve().parent / "make_synthetic_city.py"
DEFAULT_SIZES = (1000, 5000, 10000, 20000)
CSV_FIELDS = (
    "tasks",
    "ways",
    "edges",
    "load_s",
    "graph_s",
    "matrix_s",
    "solve_s",
    "note",
)


@dataclass(frozen=True, slots=True)
class Measurement:
    """One row of the benchmark table."""

    tasks: int
    ways: int
    edges: int
    load_s: float | None
    graph_s: float | None
    matrix_s: float | None
    solve_s: float | None
    note: str = ""

    def as_row(self) -> dict[str, Any]:
        return {
            "tasks": self.tasks,
            "ways": self.ways,
            "edges": self.edges,
            "load_s": _format_seconds(self.load_s),
            "graph_s": _format_seconds(self.graph_s),
            "matrix_s": _format_seconds(self.matrix_s),
            "solve_s": _format_seconds(self.solve_s),
            "note": self.note,
        }


def _format_seconds(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def generate_fixture(tasks: int, path: Path, seed: int, *, reuse: bool) -> None:
    """Create the synthetic city unless a reusable file already exists."""
    if reuse and path.exists():
        return
    subprocess.run(
        [
            sys.executable,
            str(GENERATOR),
            "--tasks",
            str(tasks),
            "--out",
            str(path),
            "--seed",
            str(seed),
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def _measure_solve(
    graph: RoadGraph,
    tasks: int,
    *,
    seed: int,
    vehicles: int,
    iterations: int,
    task_limit: int,
) -> tuple[float | None, str]:
    """Best-effort HGS timing; returns ``(seconds, description)``."""
    if importlib.util.find_spec("pyvrp") is None:
        return None, "n/a (pyvrp not installed; install the 'hgs' extra)"

    try:
        from kamchatka.exact import Task
        from kamchatka.fleet import (
            FleetVehicle,
            VehicleCapability,
            VehicleType,
        )
        from kamchatka.hgs import HgsBudget, plan_fleet
        from kamchatka.model import SpanRef, VertexRef
    except ImportError as error:  # pragma: no cover - optional extra
        return None, f"n/a ({error})"

    edges = tuple(graph.data.edges.values())
    truncated = ""
    if 0 < task_limit < len(edges):
        edges = edges[:task_limit]
        truncated = f", tasks limited to {task_limit}"
    tasks_to_plan = [
        Task(
            task_id=f"bench-{index:06d}",
            span=SpanRef(edge.key.way_id, edge.key.from_vertex, edge.key.to_vertex),
        )
        for index, edge in enumerate(edges)
    ]
    way = next(iter(graph.data.ways.values()))
    depot = VertexRef(way.way_id, 0)
    fleet_vehicles = tuple(
        FleetVehicle(
            id=f"bench-{index:02d}",
            type=VehicleType.SNOWPLOW,
            name=f"Bench plow {index}",
            capabilities=frozenset({VehicleCapability.PLOW}),
            transit_speed_kmh=36.0,
            service_speed_kmh=18.0,
        )
        for index in range(max(1, vehicles))
    )
    budget = HgsBudget(max_iterations=max(1, iterations))

    started = time.perf_counter()
    try:
        plan = plan_fleet(
            graph,
            fleet_vehicles,
            depot,
            tasks_to_plan,
            budget=budget,
            seed=seed,
        )
    except Exception as error:  # benchmark must never abort
        return None, f"n/a (solver failed: {error})"
    elapsed = time.perf_counter() - started
    return elapsed, f"HGS {plan.status.value}, {tasks} tasks{truncated}"


def measure_size(
    tasks: int,
    *,
    out_dir: Path,
    seed: int,
    reuse: bool,
    vehicles: int,
    solver_iterations: int,
    solve_task_limit: int,
    skip_solver: bool,
) -> Measurement:
    """Generate, load and measure one synthetic city size."""
    path = out_dir / f"synthetic_{tasks}.geojson"
    try:
        generate_fixture(tasks, path, seed, reuse=reuse)
    except (OSError, subprocess.CalledProcessError) as error:
        return Measurement(tasks, 0, 0, None, None, None, None, f"generation failed: {error}")

    started = time.perf_counter()
    data = load_map(path)
    load_s = time.perf_counter() - started

    started = time.perf_counter()
    graph = RoadGraph(data)
    graph_s = time.perf_counter() - started

    notes = ["matrix: n/a (no matrix builder in this repository)"]
    if skip_solver:
        solve_s: float | None = None
        notes.append("solve: skipped by --skip-solver")
    else:
        try:
            solve_s, solve_note = _measure_solve(
                graph,
                tasks,
                seed=seed,
                vehicles=vehicles,
                iterations=solver_iterations,
                task_limit=solve_task_limit,
            )
        except Exception as error:  # benchmark must never abort
            solve_s, solve_note = None, f"n/a (solver failed: {error})"
        notes.append(f"solve: {solve_note}")

    return Measurement(
        tasks=tasks,
        ways=len(data.ways),
        edges=len(data.edges),
        load_s=load_s,
        graph_s=graph_s,
        matrix_s=None,
        solve_s=solve_s,
        note="; ".join(notes),
    )


def print_table(measurements: list[Measurement]) -> None:
    """Print a fixed-width table to stdout."""
    header = (
        f"{'tasks':>7}  {'ways':>7}  {'edges':>7}  {'load_s':>8}  "
        f"{'graph_s':>8}  {'matrix_s':>8}  {'solve_s':>8}"
    )
    print(header)
    print("-" * len(header))
    for measurement in measurements:
        print(
            f"{measurement.tasks:>7}  {measurement.ways:>7}  "
            f"{measurement.edges:>7}  {_format_seconds(measurement.load_s):>8}  "
            f"{_format_seconds(measurement.graph_s):>8}  "
            f"{_format_seconds(measurement.matrix_s):>8}  "
            f"{_format_seconds(measurement.solve_s):>8}  {measurement.note}"
        )


def write_csv(measurements: list[Measurement], path: Path) -> None:
    """Write measurements as CSV, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for measurement in measurements:
            writer.writerow(measurement.as_row())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sizes",
        type=int,
        nargs="+",
        default=list(DEFAULT_SIZES),
        help="task counts to measure",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="optional CSV output path",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / "data" / "sample" / "bench",
        help="directory for generated GeoJSON files",
    )
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    parser.add_argument("--vehicles", type=int, default=4, help="vehicles for HGS")
    parser.add_argument(
        "--solver-iterations",
        type=int,
        default=50,
        help="HGS iteration budget",
    )
    parser.add_argument(
        "--solve-task-limit",
        type=int,
        default=1500,
        help="cap tasks handed to HGS (0 means no cap)",
    )
    parser.add_argument(
        "--skip-solver",
        action="store_true",
        help="do not attempt a solver measurement",
    )
    parser.add_argument(
        "--reuse",
        action="store_true",
        help="reuse already generated GeoJSON files",
    )
    args = parser.parse_args(argv)
    if any(size < 1 for size in args.sizes):
        parser.error("--sizes must all be >= 1")
    if args.vehicles < 1:
        parser.error("--vehicles must be >= 1")

    measurements: list[Measurement] = []
    for size in args.sizes:
        print(f"Measuring N={size} ...", flush=True)
        measurements.append(
            measure_size(
                size,
                out_dir=args.out_dir,
                seed=args.seed,
                reuse=args.reuse,
                vehicles=args.vehicles,
                solver_iterations=args.solver_iterations,
                solve_task_limit=args.solve_task_limit,
                skip_solver=args.skip_solver,
            )
        )

    print()
    print_table(measurements)
    if args.csv is not None:
        write_csv(measurements, args.csv)
        print(f"\nWrote {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
