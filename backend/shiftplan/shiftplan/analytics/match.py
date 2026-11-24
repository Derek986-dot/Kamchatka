# -*- coding: utf-8 -*-
"""GPS-to-directed-graph matching.

The matcher is deliberately independent of the issued plan: all edges in the
graph are candidates and the plan is only consumed by ``compare``.

MAP-07: candidate lookup no longer scans every edge. ``EdgeSpatialIndex``
buckets edges into a uniform lat/lon grid (150 m cells) once per graph and
returns the edges registered in the cells around a point. The lookup is
conservative — it may return extra edges, never fewer — and the exact
distance/heading test in ``_edge_candidates`` still decides the match, so the
result is identical to the full scan.
"""
import math
from datetime import datetime, timezone

_M_PER_DEG = 111320.0
# An edge whose bbox spans more than this many cells goes into a "long edges"
# list that every query includes; bounds index memory on outlier geometry.
_MAX_CELLS_PER_EDGE = 256
# Safety valve for huge match radii: scan the whole index instead of a window.
_MAX_CELLS_PER_QUERY = 4096
# Matching runs once per vehicle over the same graph, so the index is built
# once per run. Entries keep a strong reference to the graph object, which
# also rules out ``id()`` reuse aliasing a different graph.
_INDEX_CACHE = []
_INDEX_CACHE_MAX = 4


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


class EdgeSpatialIndex:
    """Uniform lat/lon grid over graph edges for radius candidate queries.

    ``nodes`` maps node id -> ``(lon, lat)`` (the same shape the matcher uses).
    An edge is registered in every cell its endpoint bbox touches, so a query
    window can never miss an edge whose true distance to the point is inside
    the radius. ``near`` is therefore a *filter*, not a matcher: callers still
    run the exact distance test.

    Edges are returned in their original order, which keeps candidate ordering
    (and thus tie-breaking) identical to a full scan.
    """

    __slots__ = ("edges", "cell_m", "_cells", "_long", "_lat0", "_lon0",
                 "_dlat", "_dlon", "skipped_edges")

    def __init__(self, edges, nodes, cell_m=150.0):
        self.edges = list(edges)
        cell_m = float(cell_m)
        self.cell_m = cell_m if cell_m > 0 else 150.0
        self._cells = {}
        self._long = []
        self.skipped_edges = 0
        lats, lons, spans = [], [], []
        for edge in self.edges:
            a = nodes.get(edge.get("from_node"))
            b = nodes.get(edge.get("to_node"))
            if a is None or b is None:
                # Unknown endpoints cannot yield a candidate; skip instead of
                # failing the whole index build (counted in ``skipped_edges``).
                self.skipped_edges += 1
                spans.append(None)
                continue
            span = (min(a[0], b[0]), min(a[1], b[1]),
                    max(a[0], b[0]), max(a[1], b[1]))
            spans.append(span)
            lons.append(span[0]); lons.append(span[2])
            lats.append(span[1]); lats.append(span[3])
        self._lat0 = min(lats) if lats else 0.0
        self._lon0 = min(lons) if lons else 0.0
        self._dlat = self.cell_m / _M_PER_DEG
        mid_lat = (min(lats) + max(lats)) / 2.0 if lats else 0.0
        self._dlon = self.cell_m / (_M_PER_DEG *
                                    max(math.cos(math.radians(mid_lat)), 1e-6))
        for idx, span in enumerate(spans):
            if span is None:
                continue
            i0 = self._cell(span[1], self._lat0, self._dlat)
            i1 = self._cell(span[3], self._lat0, self._dlat)
            j0 = self._cell(span[0], self._lon0, self._dlon)
            j1 = self._cell(span[2], self._lon0, self._dlon)
            if (i1 - i0 + 1) * (j1 - j0 + 1) > _MAX_CELLS_PER_EDGE:
                self._long.append(idx)
                continue
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    self._cells.setdefault((i, j), []).append(idx)

    @staticmethod
    def _cell(value, origin, step):
        return int(math.floor((value - origin) / step))

    def near(self, lat, lon, radius_m):
        """Return edges that may be within ``radius_m`` of ``(lat, lon)``.

        The window is the radius plus one cell of slack, converted to degrees
        at the queried latitude, so it always covers the metric ball.
        """
        lat, lon = float(lat), float(lon)
        radius = max(float(radius_m), 0.0) + self.cell_m
        if not self._cells and not self._long:
            return []
        cos_lat = math.cos(math.radians(max(-89.999, min(89.999, lat))))
        if cos_lat < 1e-3:
            # Near the poles a degree of longitude is meaningless; be exact by
            # scanning everything instead of guessing a window.
            return self._all()
        dlat = radius / _M_PER_DEG
        dlon = radius / (_M_PER_DEG * cos_lat)
        i0 = self._cell(lat - dlat, self._lat0, self._dlat)
        i1 = self._cell(lat + dlat, self._lat0, self._dlat)
        j0 = self._cell(lon - dlon, self._lon0, self._dlon)
        j1 = self._cell(lon + dlon, self._lon0, self._dlon)
        if (i1 - i0 + 1) * (j1 - j0 + 1) > _MAX_CELLS_PER_QUERY:
            return self._all()
        hits = set(self._long)
        cells = self._cells
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                bucket = cells.get((i, j))
                if bucket:
                    hits.update(bucket)
        return [self.edges[k] for k in sorted(hits)]

    def _all(self):
        hits = set(self._long)
        for bucket in self._cells.values():
            hits.update(bucket)
        return [self.edges[k] for k in sorted(hits)]

    def stats(self):
        """Small diagnostics dict (used by tests/benchmarks)."""
        return {"edges": len(self.edges), "cells": len(self._cells),
                "long_edges": len(self._long),
                "skipped_edges": self.skipped_edges,
                "registrations": sum(len(b) for b in self._cells.values())}


def _graph_index(graph, nodes, edges, cell_m):
    """Return the cached index for ``graph``, building it on first use."""
    for pos in range(len(_INDEX_CACHE) - 1, -1, -1):
        cached_graph, cached_edges, cached_cell, index = _INDEX_CACHE[pos]
        if cached_graph is graph and cached_edges is edges and cached_cell == cell_m:
            if pos != len(_INDEX_CACHE) - 1:
                _INDEX_CACHE.append(_INDEX_CACHE.pop(pos))
            return index
    index = EdgeSpatialIndex(edges, nodes, cell_m=cell_m)
    _INDEX_CACHE.append((graph, edges, cell_m, index))
    del _INDEX_CACHE[:max(0, len(_INDEX_CACHE) - _INDEX_CACHE_MAX)]
    return index


def clear_index_cache():
    """Drop cached per-graph indexes (tests, or after mutating a graph)."""
    _INDEX_CACHE.clear()


def _edge_candidates(point, edges, nodes, radius, index=None):
    lat, lon = float(point["lat"]), float(point["lon"])
    heading = point.get("heading_deg")
    pool = edges if index is None else index.near(lat, lon, radius)
    out = []
    for edge in pool:
        a, b = nodes[edge["from_node"]], nodes[edge["to_node"]]
        dist, pos, bearing = _dist_bearing(lat, lon, a, b)
        if dist <= radius:
            delta = 0 if heading in (None, "") else abs((float(heading)-bearing+180)%360-180)
            # Heading is useful, but must not reject a low-frequency/unknown GPS fix.
            score = dist + min(delta, 120.0) * 0.8
            out.append((score, edge, pos, dist, delta))
    return sorted(out, key=lambda x: x[0])


def split_fragments(points, *, gap_s=60.0, max_speed_kmh=180.0):
    """Split sorted points at time gaps or physically impossible jumps."""
    pts = sorted(list(points), key=lambda p: _time(p.get("fix_utc", p.get("timestamp"))) or datetime.min.replace(tzinfo=timezone.utc))
    fragments, current, gaps = [], [], []
    for p in pts:
        if current:
            prev = current[-1]
            t0, t1 = _time(prev.get("fix_utc", prev.get("timestamp"))), _time(p.get("fix_utc", p.get("timestamp")))
            dt = (t1-t0).total_seconds() if t0 and t1 else 0
            dy = (float(p["lat"])-float(prev["lat"])) * 111320
            dx = (float(p["lon"])-float(prev["lon"])) * 111320 * math.cos(math.radians(float(p["lat"])))
            impossible = dt <= 0 or (math.hypot(dx, dy) / dt * 3.6 > max_speed_kmh)
            if dt > gap_s or impossible:
                fragments.append(current); gaps.append({"from": prev, "to": p, "duration_s": dt, "reason": "gap" if dt > gap_s else "impossible_speed"})
                current = []
        current.append(p)
    if current: fragments.append(current)
    return fragments, gaps


def match_track(points, graph, *, profile=None):
    """Return fragments and observed directed edge passages.

    ``points`` are normalized GPS rows; ``graph`` is the snapshot graph object.
    The candidate index is built once per graph (``profile["use_spatial_index"]``
    can be set to ``False`` to force a full edge scan, e.g. in regression tests).
    """
    profile = profile or {}
    radius = float(profile.get("match_radius_m", 40.0))
    fragments, gaps = split_fragments(points, gap_s=float(profile.get("gap_s", 60)), max_speed_kmh=float(profile.get("max_speed_kmh", 180)))
    nodes = {n["id"]: (float(n["lon"]), float(n["lat"])) for n in graph.get("nodes", [])}
    edges = graph.get("edges", [])
    index = None
    if edges and profile.get("use_spatial_index", True):
        index = _graph_index(graph, nodes, edges,
                             float(profile.get("index_cell_m", 150.0)))
    passages, fragment_out, stops = [], [], []
    for fi, frag in enumerate(fragments):
        matched = []
        for p in frag:
            cand = _edge_candidates(p, edges, nodes, radius, index)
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
                    cand.sort(key=lambda c: (c[0] + (0 if c[1]["id"] == prev["id"] else 4 if c[1]["from_node"] == prev["to_node"] else 12), c[0]))
                else:
                    cand.sort(key=lambda c: c[0])
                c = cand[0]
                matched.append({"point": p, "edge": c[1], "pos": c[2], "distance_m": c[3], "heading_delta": c[4], "ambiguous": len(score_order) > 1 and abs(score_order[1][0]-score_order[0][0]) < float(profile.get("ambiguity_margin", 8))})
        fragment_out.append({"fragment_id": f"F{fi:03d}", "point_refs": [_ref(p) for p in frag], "start_utc": _iso(frag[0]), "end_utc": _iso(frag[-1]), "matched_points": len(matched), "point_count": len(frag)})
        # A stop is a low-speed run, not merely one stationary GPS fix.
        # Only contiguous low-speed fixes count; a moving fix breaks a stop.
        low_runs, run = [], []
        for p in frag:
            if p.get("speed_kmh") is not None and float(p.get("speed_kmh")) <= float(profile.get("stop_speed_kmh", 2.0)):
                run.append(p)
            elif run:
                low_runs.append(run); run = []
        if run: low_runs.append(run)
        for low in low_runs:
            if len(low) < 2: continue
            duration = (_time(low[-1].get("fix_utc", low[-1].get("timestamp"))) - _time(low[0].get("fix_utc", low[0].get("timestamp")))).total_seconds()
            if duration >= float(profile.get("stop_s", 120)):
                stops.append({"fragment_id": f"F{fi:03d}", "start_utc": _iso(low[0]), "end_utc": _iso(low[-1]), "duration_s": duration, "point_refs": [_ref(p) for p in low], "vehicle_id": frag[0].get("vehicle_id")})
        runs = []
        for m in matched:
            eid = m["edge"]["id"]
            if not runs or runs[-1]["edge_id"] != eid:
                runs.append({"edge_id": eid, "items": []})
            runs[-1]["items"].append(m)
        for r in runs:
            its = r["items"]; e = its[0]["edge"]
            positions = [x["pos"] for x in its]
            refs = [_ref(x["point"]) for x in its]
            conf = max(0.0, min(1.0, 1.0 - sum(x["distance_m"] for x in its) / len(its) / max(radius, 1.0)))
            if any(x["ambiguous"] for x in its): conf *= .5
            passages.append({"vehicle_id": frag[0].get("vehicle_id"), "fragment_id": f"F{fi:03d}", "edge_id": r["edge_id"], "from_node": e["from_node"], "to_node": e["to_node"], "entry_utc": _iso(its[0]["point"]), "exit_utc": _iso(its[-1]["point"]), "covered_fraction": max(0.0, min(1.0, max(positions)-min(positions) if len(positions)>1 else 0.0)), "confidence": round(conf, 4), "point_refs": refs, "ambiguous": any(x["ambiguous"] for x in its)})
    return {"fragments": fragment_out, "gaps": [{"from": _ref(x["from"]), "to": _ref(x["to"]), "duration_s": x["duration_s"], "reason": x["reason"]} for x in gaps], "stops": stops, "observed_passages": passages}


def _ref(p): return p.get("source_point_id") or p.get("point_pk") or p.get("seq")
def _iso(p):
    t = _time(p.get("fix_utc", p.get("timestamp")))
    return t.isoformat().replace("+00:00", "Z") if t else None
