#!/usr/bin/env python3
"""Build a realistic-looking city demo: plows, loaders, trucks and one dump.

The solver-backed smoke plan covers only a city block. This generator stitches
the longest named priority-1 OSM ways into long plow routes over real graph
geometry, adds loaders at load points and trucks that haul snow to a single
dump polygon. Timing is a demo simplification (fixed speeds), not an optimized
shiftplan result. Output matches plan.json shape plus ``dump``/``load_points``
so the web UI can render and play it.

Usage:
    python scripts/make_demo_routes.py
    python scripts/make_demo_routes.py --plows 6 --loaders 3 --trucks 5
"""

import argparse
import datetime
import hashlib
import heapq
import json
import math
import os
import re
import sys

from shiftplan.console import configure_stdio
from shiftplan.domain.policy import priority_multiplier, skip_service, travel_multiplier

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)
DEFAULT_GRAPH = os.path.join(PROJECT_ROOT, "data", "maps", "graph_city_data.js")
DEFAULT_OUTPUT = os.path.join(PROJECT_ROOT, "data", "examples", "demo_plan_city.json")

WORK_SPEED_MPS = 15_000 / 3600  # plow while clearing
TRAVEL_SPEED_MPS = 40_000 / 3600  # empty equipment
LOADER_SPEED_MPS = 25_000 / 3600
SHIFT_END_S = 12 * 3600

# Depot: one central point every vehicle leaves from and returns to.
DEPOT_NODE_CANDIDATE = (158.64, 53.02)
DUMP_POLYGON_SIZE = 0.00055  # ~50 m half-side
# Shared snow dump outside the city, near Yelizovo.
DUMP_OUTSIDE_LONLAT = (158.3806, 53.1871)
DUMP_OUTSIDE_SIZE = 0.0016


def load_graph(path):
    with open(path, encoding="utf-8") as f:
        text = f.read().lstrip()
    if text.startswith("window.GRAPH_DATA="):
        text = text[len("window.GRAPH_DATA=") :].rstrip()
        if text.endswith(";"):
            text = text[:-1]
    return json.loads(text)


def meters_between(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    dx = (b[0] - a[0]) * 111_320 * math.cos(lat)
    dy = (b[1] - a[1]) * 111_320
    return math.hypot(dx, dy)


def nearest_node(nodes, lon, lat):
    best = None
    best_distance = float("inf")
    for node in nodes.values():
        distance = meters_between((lon, lat), (node[0], node[1]))
        if distance < best_distance:
            best, best_distance = node[2], distance
    return best


class Router:
    def __init__(self, graph, edge_policy=None):
        self.edge_policy = edge_policy if edge_policy else None
        self.weighted = self.edge_policy is not None
        self.coords = {}
        self.adj = {}
        for node in graph.get("nodes", []):
            self.coords[str(node["id"])] = (float(node["lon"]), float(node["lat"]))
        for edge in graph.get("edges", []):
            u, v = str(edge.get("u")), str(edge.get("v"))
            geometry = edge.get("geometry") or []
            if u not in self.coords or v not in self.coords or len(geometry) < 2:
                continue
            item = {
                "u": u,
                "v": v,
                "id": u + ">" + v,
                "name": edge.get("name"),
                "length": float(edge.get("length_m") or 0.0),
                "geometry": geometry,
            }
            self.adj.setdefault(u, []).append(item)
        self.cache = {}

    def _dijkstra(self, start, end, banned=None):
        distances = {start: 0.0}
        previous = {}
        heap = [(0.0, start)]
        while heap:
            distance, node = heapq.heappop(heap)
            if distance > distances.get(node, float("inf")):
                continue
            if node == end:
                break
            for edge in self.adj.get(node, ()):
                if banned and edge["id"] in banned:
                    continue
                neighbor = edge["v"]
                if self.weighted:
                    cost = edge["length"] * travel_multiplier(self.edge_policy, edge["id"])
                else:
                    cost = edge["length"]
                candidate = distance + cost
                if candidate < distances.get(neighbor, float("inf")):
                    distances[neighbor] = candidate
                    previous[neighbor] = (node, edge)
                    heapq.heappush(heap, (candidate, neighbor))
        if end not in distances:
            return None
        edges = []
        current = end
        while current != start:
            node, edge = previous[current]
            edges.append(edge)
            current = node
        edges.reverse()
        coordinates = [self.coords[start]]
        for edge in edges:
            coordinates.extend(edge["geometry"][1:])
        # Стоимость выбора взвешена, но таймлайн считает фактическую длину.
        total_length = sum(edge["length"] for edge in edges) if self.weighted else distances[end]
        return (
            total_length,
            coordinates,
            [edge["id"] for edge in edges],
            [edge for edge in edges],
        )

    def shortest(self, start, end):
        """Return (length_m, coordinates, edge_ids, edges) or None."""
        if start == end:
            return 0.0, [self.coords[start]], [], []
        key = (start, end)
        if key in self.cache:
            return self.cache[key]
        result = self._dijkstra(start, end)
        self.cache[key] = result
        return result

    def shortest_avoiding(self, start, end, banned):
        """Alternate path that does not use the planned edges (for GPS tests)."""
        return self._dijkstra(start, end, banned=set(banned))


def group_ways(graph):
    ways = {}
    for edge in graph.get("edges", []):
        if int(edge.get("priority") or 3) != 1:
            continue
        geometry = edge.get("geometry") or []
        if len(geometry) < 2:
            continue
        way_id = str(edge.get("way_id") or edge.get("id"))
        ways.setdefault(way_id, {"name": edge.get("name"), "segments": {}})
        pair = tuple(sorted((str(edge.get("u")), str(edge.get("v")))))
        ways[way_id]["segments"].setdefault(
            pair,
            {
                "u": str(edge.get("u")),
                "v": str(edge.get("v")),
                "geometry": geometry,
                "length": float(edge.get("length_m") or 0.0),
            },
        )
    return ways


def order_way(segments):
    by_node = {}
    for segment in segments:
        by_node.setdefault(segment["u"], []).append(segment)
        by_node.setdefault(segment["v"], []).append(segment)
    endpoints = [node for node, items in by_node.items() if len(items) == 1]
    start = endpoints[0] if endpoints else next(iter(by_node), None)
    if start is None:
        return None
    used = set()
    coordinates = []
    current = start
    while True:
        candidates = [s for s in by_node.get(current, []) if id(s) not in used]
        if not candidates:
            break
        segment = candidates[0]
        used.add(id(segment))
        geometry = segment["geometry"]
        if segment["u"] == current:
            piece, current = geometry, segment["v"]
        else:
            piece, current = list(reversed(geometry)), segment["u"]
        if coordinates and coordinates[-1] == piece[0]:
            coordinates.extend(piece[1:])
        else:
            coordinates.extend(piece)
    if len(coordinates) < 2:
        return None
    return coordinates, start, current


def candidate_ways(graph, min_length=700.0):
    ways = group_ways(graph)
    result = []
    seen_names = set()
    for way_id, data in ways.items():
        if not data["name"] or len(data["segments"]) < 3:
            continue
        ordered = order_way(list(data["segments"].values()))
        if not ordered:
            continue
        coordinates, start, end = ordered
        length = sum(segment["length"] for segment in data["segments"].values())
        key = re.sub(r"\s+", " ", data["name"].strip().lower())
        if key in seen_names:
            continue
        seen_names.add(key)
        result.append(
            {
                "way_id": way_id,
                "name": data["name"],
                "length": length,
                "coords": coordinates,
                "start": start,
                "end": end,
            }
        )
    result.sort(key=lambda item: item["length"], reverse=True)
    return [way for way in result if way["length"] >= min_length]


def reverse_way(way):
    return {
        **way,
        "coords": list(reversed(way["coords"])),
        "start": way["end"],
        "end": way["start"],
    }


def pick_chains(ways, count, per_route, coords):
    """Цепочки улиц на плуг: одна улица — одному плугу.

    Раньше ``used`` был локальным для цепочки, поэтому при нескольких плугах
    одна и та же улица попадала в две цепочки и два плуга чистили её
    одновременно. Если улиц меньше, чем плугов, повтор неизбежен — тогда
    цепочка добирается из уже занятых (это явный, а не случайный дубль).
    """
    chains = []
    taken = set()
    usage = {way["way_id"]: 0 for way in ways}
    for chain_index in range(count):
        free = [way for way in ways if way["way_id"] not in taken]
        pool = free or ways
        first = pool[chain_index % len(pool)]
        used = {first["way_id"]}
        taken.add(first["way_id"])
        chain = [first]
        current = first["end"]
        for _ in range(per_route - 1):
            best = None
            best_key = None
            for way in ways:
                if way["way_id"] in used or way["way_id"] in taken:
                    continue
                for candidate in (way, reverse_way(way)):
                    distance = meters_between(coords[current], coords[candidate["start"]])
                    key = (usage[way["way_id"]], distance)
                    if best_key is None or key < best_key:
                        best, best_key = candidate, key
            if not best:
                break
            used.add(best["way_id"])
            taken.add(best["way_id"])
            chain.append(best)
            current = best["end"]
        for way in chain:
            usage[way["way_id"]] += 1
        chains.append(chain)
    return chains


def segment(timeline, kind, duration, geometry, **extra):
    start = timeline[-1]["end_s"] if timeline else 0.0
    is_line = len(geometry) > 1 and isinstance(geometry[0], (list, tuple))
    item = {
        "kind": kind,
        "start_s": start,
        "end_s": start + max(1.0, duration),
        "geometry": {
            "type": "LineString" if is_line else "Point",
            "coordinates": geometry,
        },
    }
    item.update(extra)
    timeline.append(item)


def travel(router, timeline, start, end, speed):
    if start == end:
        return
    path = router.shortest(start, end)
    if not path:
        return
    length, coordinates, edges, _ = path
    segment(
        timeline,
        "travel",
        length / speed,
        coordinates,
        from_node=int(start) if start.isdigit() else start,
        to_node=int(end) if end.isdigit() else end,
        edge_ids=edges,
    )


def travel_time(router, start, end, speed):
    if start == end:
        return 0.0
    path = router.shortest(start, end)
    return path[0] / speed if path else 0.0


def dump_polygon(router, node):
    lon, lat = router.coords[node]
    size = DUMP_POLYGON_SIZE
    ring = [
        [round(lon - size, 7), round(lat - size * 0.7, 7)],
        [round(lon + size * 0.9, 7), round(lat - size * 0.8, 7)],
        [round(lon + size, 7), round(lat + size * 0.4, 7)],
        [round(lon + size * 0.2, 7), round(lat + size * 0.8, 7)],
        [round(lon - size * 0.8, 7), round(lat + size * 0.5, 7)],
        [round(lon - size, 7), round(lat - size * 0.7, 7)],
    ]
    return ring


def outside_dump_polygon(lon, lat, size=DUMP_OUTSIDE_SIZE):
    """Rectangular snow-dump site outside the city (Yelizovo)."""
    return [
        [round(lon - size, 7), round(lat - size * 0.7, 7)],
        [round(lon + size, 7), round(lat - size * 0.7, 7)],
        [round(lon + size, 7), round(lat + size * 0.7, 7)],
        [round(lon - size, 7), round(lat + size * 0.7, 7)],
        [round(lon - size, 7), round(lat - size * 0.7, 7)],
    ]


def northern_priority_node(graph):
    """Northernmost node on a priority-1 road: the dump outside the city core."""
    nodes = {str(node["id"]): node for node in graph.get("nodes", [])}
    best = None
    best_lat = -1e18
    seen = set()
    for edge in graph.get("edges", []):
        if int(edge.get("priority") or 3) != 1:
            continue
        for node_id in (str(edge.get("u")), str(edge.get("v"))):
            if node_id in seen:
                continue
            seen.add(node_id)
            node = nodes.get(node_id)
            if node and float(node["lat"]) > best_lat:
                best, best_lat = node_id, float(node["lat"])
    return best


def point_along(coordinates, fraction):
    """Interpolate a point at [0..1] of the polyline length."""
    if not coordinates:
        return [0.0, 0.0]
    if len(coordinates) == 1:
        return coordinates[0]
    lengths = [
        meters_between(coordinates[i - 1], coordinates[i]) for i in range(1, len(coordinates))
    ]
    total = sum(lengths)
    if total <= 0:
        return coordinates[0]
    target = min(1.0, max(0.0, fraction)) * total
    for index, length in enumerate(lengths, start=1):
        if target <= length or index == len(lengths):
            share = target / length if length > 0 else 0.0
            a, b = coordinates[index - 1], coordinates[index]
            return [a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share]
        target -= length
    return coordinates[-1]


def make_wrong_street(router, vehicle):
    """Pick a work segment and route it via another street (for GPS tests)."""
    for index, item in enumerate(vehicle["timeline"]):
        if item["kind"] != "work":
            continue
        start, end = item.get("from_node"), item.get("to_node")
        if start is None or end is None:
            continue
        start, end = str(start), str(end)
        planned = router.shortest(start, end)
        if not planned:
            continue
        alternate = router.shortest_avoiding(start, end, set(planned[2]))
        if not alternate:
            continue
        ratio = alternate[0] / max(1.0, planned[0])
        if 1.05 <= ratio <= 3.5:
            street = (
                next((edge.get("name") for edge in alternate[3] if edge.get("name")), None)
                or "посторонняя улица"
            )
            return {
                "segment_index": index,
                "coords": alternate[1],
                "street": street,
                "start_s": item["start_s"],
                "edge_id": alternate[2][0] if alternate[2] else "detour",
                "planned_street": item.get("street"),
                "planned_edge_id": item.get("edge_id"),
            }
    # Fallback: a parallel offset is still clearly "not the planned street".
    for index, item in enumerate(vehicle["timeline"]):
        if item["kind"] != "work":
            continue
        coords = item["geometry"]["coordinates"]
        detour = [[round(lon + 0.0006, 7), round(lat + 0.0004, 7)] for lon, lat in coords]
        return {
            "segment_index": index,
            "coords": detour,
            "street": "Объездная улица",
            "start_s": item["start_s"],
            "edge_id": "detour",
            "planned_street": item.get("street"),
            "planned_edge_id": item.get("edge_id"),
        }
    return None


def sample_gps(vehicle, wrong=None, interval=10.0):
    points = []
    for index, item in enumerate(vehicle["timeline"]):
        coordinates = item["geometry"]["coordinates"]
        is_point = item["geometry"]["type"] == "Point"
        time_s = item["start_s"]
        while time_s <= item["end_s"] + 1e-6:
            share = (time_s - item["start_s"]) / max(1.0, item["end_s"] - item["start_s"])
            if wrong and wrong["segment_index"] == index:
                position = point_along(wrong["coords"], share)
            elif is_point:
                position = coordinates
            else:
                position = point_along(coordinates, share)
            points.append(
                {
                    "vehicle": vehicle["id"],
                    "t": round(time_s, 1),
                    "lon": round(position[0], 7),
                    "lat": round(position[1], 7),
                }
            )
            time_s += interval
    return points


def build_analytics(router, vehicles) -> dict:
    target = next((v for v in vehicles if v["class"] == "plow"), vehicles[0])
    wrong = make_wrong_street(router, target)
    deviations = []
    if wrong:
        deviations.append(
            {
                "id": "D-001",
                "edge_id": wrong["edge_id"],
                "street": wrong["street"],
                "vehicle": target["id"],
                "planned_street": wrong.get("planned_street"),
                "planned_edge_id": wrong.get("planned_edge_id"),
                "geometry": wrong["coords"],
                "reason": "wrong_street",
                "time_s": wrong["start_s"],
                "status": "new",
            }
        )
    return {
        "vehicles": [target["id"]],
        "gps": sample_gps(target, wrong),
        "deviations": deviations,
    }


def within_bbox(way, bbox):
    west, south, east, north = bbox
    return any(west <= lon <= east and south <= lat <= north for lon, lat in way["coords"])


def snow_profile(snow_cm):
    """Snow depth drives pace, passes, load/dump time and truck trips."""
    snow_cm = max(0.0, min(60.0, float(snow_cm or 0.0)))
    return {
        "snow_cm": snow_cm,
        "work_factor": 1.0 + max(0.0, snow_cm - 4.0) * 0.06,
        "passes": 1 + (1 if snow_cm >= 12 else 0) + (1 if snow_cm >= 24 else 0),
        "truck_cycles": max(1, min(6, math.floor((snow_cm + 4.0) / 8.0 + 0.5))),
        "load_s": 120.0 * (0.75 + snow_cm / 16.0),
        "dump_s": 90.0 + snow_cm * 6.0,
        "loader_load_s": 600.0 * (0.75 + snow_cm / 16.0),
    }


def build_plan(
    graph,
    plow_count,
    loader_count,
    truck_count,
    ways_per_plow,
    bbox=None,
    snow_cm=8.0,
    edge_policy=None,
):
    try:
        plow_count = int(plow_count)
        loader_count = int(loader_count)
        truck_count = int(truck_count)
        ways_per_plow = int(ways_per_plow)
    except (TypeError, ValueError):
        raise SystemExit("количество машин должно быть целым числом") from None
    if not 1 <= plow_count <= 50:
        raise SystemExit("плугов должно быть от 1 до 50")
    if not 0 <= loader_count <= 50:
        raise SystemExit("погрузчиков должно быть от 0 до 50")
    if not 1 <= truck_count <= 200:
        raise SystemExit("самосвалов должно быть от 1 до 200")
    if truck_count and loader_count < 1:
        raise SystemExit("для погрузки нужен хотя бы один погрузчик")
    if not 1 <= ways_per_plow <= 20:
        raise SystemExit("улиц на плуг должно быть от 1 до 20")

    router = Router(graph, edge_policy)
    need = plow_count * ways_per_plow
    all_ways = candidate_ways(graph, min_length=0.0)
    ways = [way for way in all_ways if way["length"] >= 700.0]
    if bbox is not None:
        ways = [way for way in ways if within_bbox(way, bbox)]
    if len(ways) < need:
        # A small district may have fewer long named streets than slots; add
        # shorter streets so plows get distinct routes instead of copies.
        known = {way["way_id"] for way in ways}
        for way in all_ways:
            if len(ways) >= need:
                break
            if way["way_id"] in known or way["length"] < 250.0:
                continue
            if bbox is not None and not within_bbox(way, bbox):
                continue
            ways.append(way)
            known.add(way["way_id"])
        ways.sort(key=lambda item: item["length"], reverse=True)
    if edge_policy is not None:
        # Закрытые улицы исключаются из уборки; приоритет сортирует выбор выше.
        ways = [way for way in ways if not skip_service(edge_policy, "way:" + str(way["way_id"]))]
        ways.sort(
            key=lambda item: priority_multiplier(edge_policy, "way:" + str(item["way_id"])),
            reverse=True,
        )
    if not ways:
        raise SystemExit("В выбранном районе нет подходящих улиц для маршрутов")
    demo_note = None
    if len(ways) < need:
        demo_note = (
            "Демо: в районе меньше подходящих улиц, чем нужно на все плуги; "
            "часть маршрутов плугов повторяет улицы."
        )
    ways_per_plow = max(1, min(ways_per_plow, len(ways)))
    profile = snow_profile(snow_cm)

    if bbox is not None:
        center = ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)
    else:
        center = DEPOT_NODE_CANDIDATE
    nodes_view = {node_id: (lon, lat, node_id) for node_id, (lon, lat) in router.coords.items()}
    depot_node = nearest_node(nodes_view, center[0], center[1])
    if depot_node is None:
        raise SystemExit("не найден узел базы")
    dump_node = northern_priority_node(graph)
    if not dump_node:
        raise SystemExit("не найден узел для полигона за городом")

    dump_lon, dump_lat = DUMP_OUTSIDE_LONLAT
    dump_point = [round(dump_lon, 7), round(dump_lat, 7)]
    dump_ring = outside_dump_polygon(dump_lon, dump_lat)
    depot_lon, depot_lat = router.coords[depot_node]

    chains = pick_chains(ways, plow_count, ways_per_plow, router.coords)

    # One windrow / load point at both ends of every cleared street.
    load_points = []
    seen_points = set()
    for chain in chains:
        for way in chain:
            for node in (str(way["start"]), str(way["end"])):
                if node in seen_points or node == depot_node:
                    continue
                seen_points.add(node)
                lon, lat = router.coords[node]
                load_points.append(
                    {
                        "node": int(node) if node.isdigit() else node,
                        "name": "Погрузка · %s" % way["name"],
                        "lon": round(lon, 7),
                        "lat": round(lat, 7),
                    }
                )
    if not load_points:
        raise SystemExit("не найдены пункты погрузки")

    vehicles = []

    # Plows: leave the depot, clear the chained streets, come back to the depot.
    for index, chain in enumerate(chains):
        timeline = []
        current = depot_node
        for way in chain:
            travel(router, timeline, current, way["start"], TRAVEL_SPEED_MPS)
            for pass_index in range(profile["passes"]):
                if pass_index > 0:
                    travel(router, timeline, way["end"], way["start"], TRAVEL_SPEED_MPS)
                segment(
                    timeline,
                    "work",
                    way["length"] * profile["work_factor"] / WORK_SPEED_MPS,
                    way["coords"],
                    edge_id="way:" + way["way_id"],
                    street=way["name"],
                    from_node=int(way["start"]) if way["start"].isdigit() else way["start"],
                    to_node=int(way["end"]) if way["end"].isdigit() else way["end"],
                    **{"pass": pass_index},
                )
            current = way["end"]
        travel(router, timeline, current, depot_node, TRAVEL_SPEED_MPS)
        vehicles.append({"id": "П-0%d" % (index + 1), "class": "plow", "timeline": timeline})

    # Loaders move street-to-street and load the truck waiting at that windrow;
    # the truck then hauls the load to the city dump.
    truck_timelines = {index: [] for index in range(truck_count)}
    truck_time = {index: 0.0 for index in range(truck_count)}
    truck_pos = {index: depot_node for index in range(truck_count)}
    loader_trucks = {index: [] for index in range(loader_count)}
    for index in range(truck_count):
        loader_trucks[index % loader_count].append(index)

    loader_timelines = {}
    for loader_index in range(loader_count):
        timeline = []
        loader_timelines[loader_index] = timeline
        loader_pos = depot_node
        loader_time = 0.0
        jobs = []
        for cycle in range(profile["truck_cycles"]):
            for truck_index in loader_trucks[loader_index]:
                point = load_points[(truck_index * 3 + cycle) % len(load_points)]
                jobs.append((truck_index, point))
        for truck_index, point in jobs:
            node = str(point["node"])
            loader_leg = travel_time(router, loader_pos, node, LOADER_SPEED_MPS)
            truck_leg = travel_time(router, truck_pos[truck_index], node, TRAVEL_SPEED_MPS)
            start = max(loader_time + loader_leg, truck_time[truck_index] + truck_leg)

            travel(router, timeline, loader_pos, node, LOADER_SPEED_MPS)
            wait = start - (loader_time + loader_leg)
            if wait > 0.5:
                segment(timeline, "wait", wait, router.coords[node])
            segment(
                timeline,
                "load",
                profile["loader_load_s"],
                router.coords[node],
                edge_id="load:%s" % node,
                street=point["name"],
            )
            loader_time = timeline[-1]["end_s"]
            loader_pos = node

            tline = truck_timelines[truck_index]
            travel(router, tline, truck_pos[truck_index], node, TRAVEL_SPEED_MPS)
            wait = start - (truck_time[truck_index] + truck_leg)
            if wait > 0.5:
                segment(tline, "wait", wait, router.coords[node])
            segment(
                tline,
                "load",
                profile["load_s"],
                router.coords[node],
                edge_id="load:%s" % node,
                street=point["name"],
            )
            travel(router, tline, node, dump_node, TRAVEL_SPEED_MPS)
            dump_from = list(router.coords[dump_node])
            offroad = meters_between(dump_from, dump_point)
            segment(
                tline,
                "travel",
                offroad / TRAVEL_SPEED_MPS,
                [dump_from, dump_point],
                street="Выезд к полигону (Елизово)",
            )
            segment(
                tline,
                "dump",
                profile["dump_s"],
                dump_point,
                edge_id="dump:%s" % dump_node,
                street="Снегополигон (Елизово)",
            )
            segment(
                tline,
                "travel",
                offroad / TRAVEL_SPEED_MPS,
                [dump_point, dump_from],
                street="Возврат с полигона",
            )
            truck_time[truck_index] = tline[-1]["end_s"]
            truck_pos[truck_index] = dump_node
        travel(router, timeline, loader_pos, depot_node, LOADER_SPEED_MPS)

    for loader_index in range(loader_count):
        vehicles.append(
            {
                "id": "Погр-%d" % (loader_index + 1),
                "class": "loader",
                "timeline": loader_timelines[loader_index],
            }
        )
    for truck_index in range(truck_count):
        timeline = truck_timelines[truck_index]
        travel(router, timeline, truck_pos[truck_index], depot_node, TRAVEL_SPEED_MPS)
        vehicles.append({"id": "С-%d" % (truck_index + 1), "class": "truck", "timeline": timeline})

    return {
        "meta": {
            "name": "demo city routes",
            "snow_cm": profile["snow_cm"],
            "passes": profile["passes"],
            "truck_cycles": profile["truck_cycles"],
            "demo_note": demo_note,
            "comment": "Демо: все машины выезжают с одной базы и возвращаются на неё; "
            "плуги идут по магистралям, погрузчики на пунктах, самосвалы "
            "увозят весь снег на полигон за городом. Геометрия реальная, "
            "расписание упрощённое.",
        },
        "depot": {
            "node": int(depot_node) if depot_node.isdigit() else depot_node,
            "name": "База",
            "lon": round(depot_lon, 7),
            "lat": round(depot_lat, 7),
        },
        "dump": {
            "node": int(dump_node) if dump_node.isdigit() else dump_node,
            "name": "Снегополигон (Елизово)",
            "lon": dump_point[0],
            "lat": dump_point[1],
            "polygon": dump_ring,
        },
        "load_points": load_points,
        "vehicles": vehicles,
    }


def graph_version(path):
    """Stable content hash of the city graph file (T3.5)."""
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def regen():
    """Regenerate both demo artifacts with the repository defaults."""
    return main([])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", default=DEFAULT_GRAPH)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--analytics-output",
        default=os.path.join(PROJECT_ROOT, "data", "examples", "demo_gps_city.json"),
    )
    parser.add_argument("--plows", type=int, default=5)
    parser.add_argument("--loaders", type=int, default=2)
    parser.add_argument("--trucks", type=int, default=4)
    parser.add_argument("--ways-per-plow", type=int, default=4)
    parser.add_argument("--snow-cm", type=float, default=8.0)
    args = parser.parse_args(argv)

    graph = load_graph(args.graph)
    plan = build_plan(
        graph, args.plows, args.loaders, args.trucks, args.ways_per_plow, snow_cm=args.snow_cm
    )
    analytics: dict = build_analytics(Router(graph), plan["vehicles"])

    # T3.5: both artifacts share one graph version and one generation time so
    # the SPA cannot show a plan and GPS traces from different runs.
    version = graph_version(args.graph)
    generated_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    plan["meta"]["graph_version"] = version
    plan["meta"]["generated_at"] = generated_at
    analytics["graph_version"] = version
    analytics["generated_at"] = generated_at

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, separators=(",", ":"))
    with open(args.analytics_output, "w", encoding="utf-8") as f:
        json.dump(analytics, f, ensure_ascii=False, separators=(",", ":"))

    classes = {}
    length = 0.0
    for vehicle in plan["vehicles"]:
        classes[vehicle["class"]] = classes.get(vehicle["class"], 0) + 1
        for item in vehicle["timeline"]:
            if item["kind"] == "work":
                start = item["geometry"]["coordinates"]
                for a, b in zip(start, start[1:], strict=False):
                    length += meters_between(a, b)
    print(
        "машин: %s, плугами пройдено %.1f км, GPS-точек %d, отклонений %d"
        % (classes, length / 1000.0, len(analytics["gps"]), len(analytics["deviations"]))
    )
    print("план: %s" % args.output)
    print("GPS:  %s" % args.analytics_output)
    return 0


if __name__ == "__main__":
    configure_stdio()
    raw_args = sys.argv[1:]
    if raw_args and raw_args[0] == "regen":
        raw_args = raw_args[1:]
    raise SystemExit(main(raw_args))
