#!/usr/bin/env python
"""Generate a synthetic grid city for performance benchmarking.

The output is a plain GeoJSON ``FeatureCollection`` in the shape understood by
:func:`kamchatka.loader.load_map`: every road is a ``LineString`` feature with a
top-level integer ``id`` and ``osm_nodes`` list, and a ``properties`` object with
``name``, ``direction``, ``width_m`` and ``slope_pct``.

A square grid of ``rows x columns`` intersections offers
``2 * rows * columns - rows - columns`` street segments. Segments are emitted in
a connectivity-preserving row-major order and truncated to exactly ``--tasks``,
so the resulting network stays connected even for a partial last row.

Usage::

    python scripts/make_synthetic_city.py --tasks 5000 --out data/sample/city.geojson
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any

DEFAULT_OUT = Path("data/sample/synthetic_city.geojson")
BASE_LON = 4.9
BASE_LAT = 52.37
SPACING_M = 80.0
METRES_PER_DEGREE_LAT = 111_320.0
NODE_ID_BASE = 1_000_000


def grid_shape(task_count: int) -> tuple[int, int]:
    """Smallest square grid that offers at least ``task_count`` segments."""
    if task_count < 1:
        raise ValueError("task_count must be >= 1")
    side = max(2, math.ceil((1.0 + math.sqrt(1.0 + 2.0 * task_count)) / 2.0))
    while 2 * side * (side - 1) < task_count:
        side += 1
    return side, side


def _coordinates(rows: int, cols: int, spacing_m: float) -> list[list[float]]:
    lon_step = spacing_m / (METRES_PER_DEGREE_LAT * math.cos(math.radians(BASE_LAT)))
    lat_step = spacing_m / METRES_PER_DEGREE_LAT
    return [
        [round(BASE_LON + col * lon_step, 7), round(BASE_LAT - row * lat_step, 7)]
        for row in range(rows)
        for col in range(cols)
    ]


def _segment_vertices(
    rows: int, cols: int
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Grid segments ordered so that every prefix forms a connected network."""
    segments: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for row in range(rows):
        if row + 1 < rows:
            for col in range(cols):
                segments.append(((row, col), (row + 1, col)))
        for col in range(cols - 1):
            segments.append(((row, col), (row, col + 1)))
    return segments


def _direction(rng: random.Random, oneway_ratio: float) -> str:
    if rng.random() >= oneway_ratio:
        return "both"
    return "forward" if rng.random() < 0.5 else "reverse"


def generate_city(
    task_count: int,
    seed: int = 42,
    *,
    spacing_m: float = SPACING_M,
    oneway_ratio: float = 0.25,
) -> dict[str, Any]:
    """Build the synthetic ``FeatureCollection`` with exactly ``task_count`` ways."""
    if spacing_m <= 0:
        raise ValueError("spacing_m must be positive")
    if not 0.0 <= oneway_ratio <= 1.0:
        raise ValueError("oneway_ratio must be within [0, 1]")

    rows, cols = grid_shape(task_count)
    coordinates = _coordinates(rows, cols, spacing_m)
    segments = _segment_vertices(rows, cols)[:task_count]
    rng = random.Random(seed)

    features: list[dict[str, Any]] = []
    for index, ((start_row, start_col), (end_row, end_col)) in enumerate(
        segments, start=1
    ):
        start = start_row * cols + start_col
        end = end_row * cols + end_col
        features.append(
            {
                "type": "Feature",
                "id": index,
                "osm_nodes": [NODE_ID_BASE + start, NODE_ID_BASE + end],
                "properties": {
                    "name": f"Synthetic street {index:05d}",
                    "direction": _direction(rng, oneway_ratio),
                    "width_m": round(rng.uniform(3.5, 7.5), 1),
                    "slope_pct": round(rng.uniform(-6.0, 6.0), 2),
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": [coordinates[start], coordinates[end]],
                },
            }
        )

    return {
        "type": "FeatureCollection",
        "features": features,
        "turn_restrictions": [],
        "metadata": {
            "task_count": len(features),
            "rows": rows,
            "columns": cols,
            "seed": seed,
            "spacing_m": spacing_m,
            "oneway_ratio": oneway_ratio,
        },
    }


def write_city(collection: dict[str, Any], path: str | Path) -> Path:
    """Write ``collection`` as compact GeoJSON, creating parent directories."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(collection, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=int, default=1000, help="number of street segments")
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help="output GeoJSON path"
    )
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    parser.add_argument("--spacing-m", type=float, default=SPACING_M, help="grid spacing")
    parser.add_argument(
        "--oneway-ratio",
        type=float,
        default=0.25,
        help="share of one-way streets (0..1)",
    )
    args = parser.parse_args(argv)
    if args.tasks < 1:
        parser.error("--tasks must be >= 1")
    if args.spacing_m <= 0:
        parser.error("--spacing-m must be positive")
    if not 0.0 <= args.oneway_ratio <= 1.0:
        parser.error("--oneway-ratio must be within [0, 1]")

    collection = generate_city(
        args.tasks,
        args.seed,
        spacing_m=args.spacing_m,
        oneway_ratio=args.oneway_ratio,
    )
    path = write_city(collection, args.out)
    metadata = collection["metadata"]
    print(
        f"Wrote {path}: {metadata['task_count']} ways on a "
        f"{metadata['rows']}x{metadata['columns']} grid, seed={args.seed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
