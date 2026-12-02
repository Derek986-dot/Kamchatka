"""GPS-to-directed-graph matching.

The matcher is deliberately independent of the issued plan: all edges in the
graph are candidates and the plan is only consumed by ``compare``.
"""

import math
from datetime import datetime, timezone


def _time(v):
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc)
    if not v:
        return None
    d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return d.astimezone(timezone.utc)


def _dist_bearing(lat, lon, a, b):
    """Distance (m), projection (0..1), and bearing to a segment."""
    scale_y, scale_x = 111320.0, 111320.0 * math.cos(math.radians(lat))
    x, y = (lon - a[0]) * scale_x, (lat - a[1]) * scale_y
    dx, dy = (b[0] - a[0]) * scale_x, (b[1] - a[1]) * scale_y
    den = dx * dx + dy * dy or 1.0
    t = max(0.0, min(1.0, (x * dx + y * dy) / den))
    qx, qy = t * dx, t * dy
    return math.hypot(x - qx, y - qy), t, (math.degrees(math.atan2(dx, dy)) + 360) % 360


def _edge_line(edge, nodes):
    geometry = edge.get("geometry")
    if isinstance(geometry, (list, tuple)) and len(geometry) >= 2:
        line = [(float(p[0]), float(p[1])) for p in geometry]
        if all(math.isfinite(x) and math.isfinite(y) for x, y in line):
            return line
    return [nodes[edge["from_node"]], nodes[edge["to_node"]]]


class EdgeSpatialIndex:
    """Uniform metric grid mapping each edge bbox to nearby search cells."""

    def __init__(self, edges, nodes, *, cell_m=150.0, max_cells_per_edge=4096):
        self.edges = edges
        self.cell_m = max(10.0, float(cell_m))
        coords = list(nodes.values())
        self.lon0 = sum(p[0] for p in coords) / len(coords) if coords else 0.0
        self.lat0 = sum(p[1] for p in coords) / len(coords) if coords else 0.0
        self.mx = 111320.0 * max(abs(math.cos(math.radians(self.lat0))), 1e-6)
        self.my = 111320.0
        self.lines = []
        self.grid = {}
        self.broad_edges = set()
        for index, edge in enumerate(edges):
            line = _edge_line(edge, nodes)
            self.lines.append(line)
            points = [self.xy(p) for p in line]
            min_x = math.floor(min(p[0] for p in points) / self.cell_m)
            max_x = math.floor(max(p[0] for p in points) / self.cell_m)
            min_y = math.floor(min(p[1] for p in points) / self.cell_m)
            max_y = math.floor(max(p[1] for p in points) / self.cell_m)
            cell_count = (max_x - min_x + 1) * (max_y - min_y + 1)
            if cell_count > max_cells_per_edge:
                self.broad_edges.add(index)
                continue
            for ix in range(min_x, max_x + 1):
                for iy in range(min_y, max_y + 1):
                    self.grid.setdefault((ix, iy), []).append(index)

    def xy(self, point):
        return ((float(point[0]) - self.lon0) * self.mx, (float(point[1]) - self.lat0) * self.my)

    def nearby(self, lat, lon, radius):
        x, y = self.xy((lon, lat))
        min_x = math.floor((x - radius) / self.cell_m)
        max_x = math.floor((x + radius) / self.cell_m)
        min_y = math.floor((y - radius) / self.cell_m)
        max_y = math.floor((y + radius) / self.cell_m)
        found = set(self.broad_edges)
        for ix in range(min_x, max_x + 1):
            for iy in range(min_y, max_y + 1):
                found.update(self.grid.get((ix, iy), ()))
        return sorted(found)


def _edge_candidates(point, edges, nodes, radius, *, spatial_index=None):
    lat, lon = float(point["lat"]), float(point["lon"])
    out = []
    indexes = spatial_index.nearby(lat, lon, radius) if spatial_index else range(len(edges))
    for index in indexes:
        edge = edges[index]
        line = spatial_index.lines[index] if spatial_index else _edge_line(edge, nodes)
        seg_lengths = []
        scale_y, scale_x = 111320.0, 111320.0 * math.cos(math.radians(lat))
        for a, b in zip(line, line[1:], strict=False):
            seg_lengths.append(math.hypot((b[0] - a[0]) * scale_x, (b[1] - a[1]) * scale_y))
        total_length = sum(seg_lengths)
        if total_length <= 0:
            continue
        best = None
        prefix = 0.0
        for (a, b), seg_length in zip(zip(line, line[1:], strict=False), seg_lengths, strict=False):
            dist, fraction, bearing = _dist_bearing(lat, lon, a, b)
            position = (prefix + fraction * seg_length) / total_length
            if best is None or dist < best[0]:
                best = (dist, position, bearing)
            prefix += seg_length
        dist, pos, bearing = best
        if dist <= radius:
            heading = point.get("heading_deg")
            delta = (
                0 if heading in (None, "") else abs((float(heading) - bearing + 180) % 360 - 180)
            )
            # Heading is useful, but must not reject a low-frequency/unknown GPS fix.
            score = dist + min(delta, 120.0) * 0.8
            out.append((score, edge, pos, dist, delta))
    return sorted(out, key=lambda x: x[0])


def split_fragments(points, *, gap_s=60.0, max_speed_kmh=180.0):
    """Split sorted points at time gaps or physically impossible jumps."""
    pts = sorted(
        list(points),
        key=lambda p: (
            _time(p.get("fix_utc", p.get("timestamp"))) or datetime.min.replace(tzinfo=timezone.utc)
        ),
    )
    fragments, current, gaps = [], [], []
    for p in pts:
        if current:
            prev = current[-1]
            t0, t1 = (
                _time(prev.get("fix_utc", prev.get("timestamp"))),
                _time(p.get("fix_utc", p.get("timestamp"))),
            )
            dt = (t1 - t0).total_seconds() if t0 and t1 else 0
            dy = (float(p["lat"]) - float(prev["lat"])) * 111320
            dx = (
                (float(p["lon"]) - float(prev["lon"]))
                * 111320
                * math.cos(math.radians(float(p["lat"])))
            )
            impossible = dt <= 0 or (math.hypot(dx, dy) / dt * 3.6 > max_speed_kmh)
            if dt > gap_s or impossible:
                fragments.append(current)
                gaps.append(
                    {
                        "from": prev,
                        "to": p,
                        "duration_s": dt,
                        "reason": "gap" if dt > gap_s else "impossible_speed",
                    }
                )
                current = []
        current.append(p)
    if current:
        fragments.append(current)
    return fragments, gaps


def match_track(points, graph, *, profile=None, spatial_index=None):
    """Return fragments and observed directed edge passages.

    ``points`` are normalized GPS rows; ``graph`` is the snapshot graph object.
    """
    profile = profile or {}
    radius = float(profile.get("match_radius_m", 40.0))
    fragments, gaps = split_fragments(
        points,
        gap_s=float(profile.get("gap_s", 60)),
        max_speed_kmh=float(profile.get("max_speed_kmh", 180)),
    )
    nodes = {n["id"]: (float(n["lon"]), float(n["lat"])) for n in graph.get("nodes", [])}
    edges = graph.get("edges", [])
    if spatial_index is None:
        spatial_index = EdgeSpatialIndex(
            edges, nodes, cell_m=float(profile.get("spatial_cell_m", 150.0))
        )
    passages, fragment_out, stops = [], [], []
    for fi, frag in enumerate(fragments):
        matched = []
        for p in frag:
            cand = _edge_candidates(p, edges, nodes, radius, spatial_index=spatial_index)
            if cand:
                # Heading rejects an implausible reverse-direction match when
                # there is a viable forward candidate.
                directed = [c for c in cand if c[4] <= 120.0]
                if directed:
                    cand = directed
                score_order = sorted(cand, key=lambda c: c[0])
                # Topology is only a modest tie-breaker: geometric score
                # remains primary, and staying on the current edge is valid.
                if matched:
                    prev = matched[-1]["edge"]
                    cand.sort(
                        key=lambda c: (
                            c[0]
                            + (
                                0
                                if c[1]["id"] == prev["id"]
                                else 4
                                if c[1]["from_node"] == prev["to_node"]
                                else 12
                            ),
                            c[0],
                        )
                    )
                else:
                    cand.sort(key=lambda c: c[0])
                c = cand[0]
                matched.append(
                    {
                        "point": p,
                        "edge": c[1],
                        "pos": c[2],
                        "distance_m": c[3],
                        "heading_delta": c[4],
                        "ambiguous": len(score_order) > 1
                        and abs(score_order[1][0] - score_order[0][0])
                        < float(profile.get("ambiguity_margin", 8)),
                    }
                )
        fragment_out.append(
            {
                "fragment_id": f"F{fi:03d}",
                "point_refs": [_ref(p) for p in frag],
                "start_utc": _iso(frag[0]),
                "end_utc": _iso(frag[-1]),
                "matched_points": len(matched),
                "point_count": len(frag),
            }
        )
        # A stop is a low-speed run, not merely one stationary GPS fix.
        # Only contiguous low-speed fixes count; a moving fix breaks a stop.
        low_runs, run = [], []
        for p in frag:
            if p.get("speed_kmh") is not None and float(p.get("speed_kmh")) <= float(
                profile.get("stop_speed_kmh", 2.0)
            ):
                run.append(p)
            elif run:
                low_runs.append(run)
                run = []
        if run:
            low_runs.append(run)
        for low in low_runs:
            if len(low) < 2:
                continue
            duration = (
                _time(low[-1].get("fix_utc", low[-1].get("timestamp")))
                - _time(low[0].get("fix_utc", low[0].get("timestamp")))
            ).total_seconds()
            if duration >= float(profile.get("stop_s", 120)):
                stops.append(
                    {
                        "fragment_id": f"F{fi:03d}",
                        "start_utc": _iso(low[0]),
                        "end_utc": _iso(low[-1]),
                        "duration_s": duration,
                        "point_refs": [_ref(p) for p in low],
                        "vehicle_id": frag[0].get("vehicle_id"),
                    }
                )
        runs = []
        for m in matched:
            eid = m["edge"]["id"]
            if not runs or runs[-1]["edge_id"] != eid:
                runs.append({"edge_id": eid, "items": []})
            runs[-1]["items"].append(m)
        for r in runs:
            its = r["items"]
            e = its[0]["edge"]
            positions = [x["pos"] for x in its]
            refs = [_ref(x["point"]) for x in its]
            conf = max(
                0.0, min(1.0, 1.0 - sum(x["distance_m"] for x in its) / len(its) / max(radius, 1.0))
            )
            if any(x["ambiguous"] for x in its):
                conf *= 0.5
            passages.append(
                {
                    "vehicle_id": frag[0].get("vehicle_id"),
                    "fragment_id": f"F{fi:03d}",
                    "edge_id": r["edge_id"],
                    "from_node": e["from_node"],
                    "to_node": e["to_node"],
                    "entry_utc": _iso(its[0]["point"]),
                    "exit_utc": _iso(its[-1]["point"]),
                    "covered_fraction": max(
                        0.0,
                        min(1.0, max(positions) - min(positions) if len(positions) > 1 else 0.0),
                    ),
                    "confidence": round(conf, 4),
                    "point_refs": refs,
                    "ambiguous": any(x["ambiguous"] for x in its),
                }
            )
    return {
        "fragments": fragment_out,
        "gaps": [
            {
                "from": _ref(x["from"]),
                "to": _ref(x["to"]),
                "duration_s": x["duration_s"],
                "reason": x["reason"],
            }
            for x in gaps
        ],
        "stops": stops,
        "observed_passages": passages,
    }


def _ref(p):
    return p.get("source_point_id") or p.get("point_pk") or p.get("seq")


def _iso(p):
    t = _time(p.get("fix_utc", p.get("timestamp")))
    return t.isoformat().replace("+00:00", "Z") if t else None
