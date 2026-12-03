#!/usr/bin/env python3
"""Benchmark the plan engines (T2.9).

Runs ``build_plan`` for each engine on the committed example inputs and prints a
wall-time / objective table. HGS is optional: if the binary is missing the row is
marked ``unavailable`` and the script still succeeds because SWGI always runs.

Usage::

    python scripts/bench_engines.py [--input PATH ...] [--repeat N]
"""

import argparse
import statistics
import sys
import time
from pathlib import Path

from _console import use_utf8

use_utf8()

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "examples" / "input.json"
BENCH_DIR = ROOT / "tests" / "golden" / "bench"


def collect_inputs(explicit: list[str]) -> list[Path]:
    """Explicit paths, else the default example plus ``tests/golden/bench/*.json``."""
    paths = [Path(item) for item in explicit]
    if not paths:
        paths = [DEFAULT_INPUT]
    if BENCH_DIR.is_dir():
        paths.extend(sorted(BENCH_DIR.glob("*.json")))
    result: list[Path] = []
    for path in paths:
        if path.is_file() and path not in result:
            result.append(path)
    return result


def _error_types() -> tuple[type[BaseException], ...]:
    from shiftplan.engines.hgs_cpp import HgsBinaryNotFoundError, HgsError

    return (HgsBinaryNotFoundError, HgsError)


def bench_one(path: Path, engine: str, repeat: int) -> dict:
    from shiftplan.domain.model import load_problem
    from shiftplan.plan import build_plan

    try:
        problem = load_problem(str(path))
    except Exception as exc:  # noqa: BLE001 - surfaced in the table
        return {"engine": engine, "status": f"load error: {exc}"}

    timings: list[float] = []
    plan = None
    error_types = _error_types()
    for _ in range(max(1, repeat)):
        started = time.perf_counter()
        try:
            plan = build_plan(problem, engine=engine)
        except error_types as exc:
            return {"engine": engine, "status": f"unavailable: {exc}"}
        except Exception as exc:  # noqa: BLE001 - surfaced in the table
            return {"engine": engine, "status": f"error: {exc}"}
        timings.append(time.perf_counter() - started)

    total = (plan or {}).get("metrics", {}).get("total", {})
    return {
        "engine": engine,
        "status": "ok",
        "wall_s": statistics.median(timings),
        "best_s": min(timings),
        "makespan_s": total.get("makespan_s"),
        "loaded_m3": total.get("loaded_m3"),
        "leftover_m3": total.get("leftover_m3"),
    }


def _fmt(value, spec: str, width: int) -> str:
    if value is None:
        return ".".rjust(width)
    return format(value, spec).rjust(width)


def format_row(source: str, row: dict) -> str:
    return (
        f"{source:<32} | {row['engine']:>11} | {_fmt(row.get('wall_s'), '.3f', 8)} | "
        f"{_fmt(row.get('makespan_s'), '.1f', 11)} | {_fmt(row.get('loaded_m3'), '.1f', 12)} | "
        f"{row['status']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], help="input JSON (repeatable)")
    parser.add_argument("--repeat", type=int, default=1, help="runs per engine (default 1)")
    args = parser.parse_args(argv)

    inputs = collect_inputs(args.input)
    if not inputs:
        print("bench: no input files found", file=sys.stderr)
        return 1

    rows: list[tuple[str, dict]] = []
    for path in inputs:
        source = path.name
        for engine in ("swgi", "hgs"):
            rows.append((source, bench_one(path, engine, args.repeat)))

    header = f"{'input':<32} | {'engine':>11} | {'wall_s':>8} | {'makespan_s':>11} | {'loaded_m3':>12} | status"
    print(header)
    print("-" * len(header))
    for source, row in rows:
        print(format_row(source, row))

    print("bench: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
