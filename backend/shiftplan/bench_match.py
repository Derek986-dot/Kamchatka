"""Benchmark 100 GPS fixes against the full 81k-edge city map."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

from shiftplan.analytics.match import EdgeSpatialIndex, match_track


ROOT = Path(__file__).resolve().parents[2]
GRAPH_PATH = ROOT / "data" / "maps" / "graph_city_data.js"


def benchmark(points_count=100, max_match_seconds=1.0):
    text = GRAPH_PATH.read_text(encoding="utf-8")
    payload = text.split("=", 1)[1].strip().removesuffix(";")
    source = json.loads(payload)
    nodes = {int(node["id"]): (float(node["lon"]), float(node["lat"]))
             for node in source["nodes"]}
    edges = []
    for raw in source["edges"]:
        edge = dict(raw)
        edge["from_node"] = int(raw["u"])
        edge["to_node"] = int(raw["v"])
        edges.append(edge)
    graph = {"nodes": [{"id": node_id, "lon": lon, "lat": lat}
                       for node_id, (lon, lat) in nodes.items()],
             "edges": edges}
    candidates = [e for e in edges if len(e.get("geometry") or []) >= 2]
    if len(candidates) < points_count:
        raise RuntimeError(f"недостаточно рёбер с geometry: {len(candidates)}")
    points = []
    start = datetime(2026, 11, 24, tzinfo=timezone.utc)
    for index in range(points_count):
        edge = candidates[index * len(candidates) // points_count]
        line = edge["geometry"]
        a, b = line[0], line[1]
        points.append({
            "seq": index,
            "fix_utc": (start + timedelta(seconds=index)).isoformat().replace("+00:00", "Z"),
            "lon": (float(a[0]) + float(b[0])) / 2.0,
            "lat": (float(a[1]) + float(b[1])) / 2.0,
        })

    t0 = time.perf_counter()
    index = EdgeSpatialIndex(edges, nodes, cell_m=150.0)
    index_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    result = match_track(points, graph, spatial_index=index,
                         profile={"match_radius_m": 40.0, "gap_s": 1e9,
                                  "max_speed_kmh": 1e9})
    match_s = time.perf_counter() - t0
    matched = sum(fragment["matched_points"] for fragment in result["fragments"])
    if matched != points_count:
        raise RuntimeError(f"GPS сопоставлены не полностью: {matched}/{points_count}")
    print(f"edges={len(edges)} points={points_count} index_build={index_s:.3f}s match={match_s:.3f}s")
    if match_s > max_match_seconds:
        raise RuntimeError(f"match {match_s:.3f}s > budget {max_match_seconds:.3f}s")
    return index_s, match_s


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--points", type=int, default=100)
    parser.add_argument("--max-match-seconds", type=float, default=1.0)
    args = parser.parse_args()
    benchmark(args.points, args.max_match_seconds)


if __name__ == "__main__":
    main()
