# -*- coding: utf-8 -*-
"""Загрузка и индексация входной модели (граф, машины, светофоры, полигон)."""
import json
import math


class Problem:
    def __init__(self, data):
        self.data = data
        self.meta = data["meta"]
        self.clearance = float(self.meta.get("clearance_m", 0.5))
        self.priority_weights = {int(k): float(v) for k, v in
                                 self.meta["priority_weights"].items()}
        self.nodes = {n["id"]: (float(n["lon"]), float(n["lat"]))
                      for n in data["nodes"]}
        self.edges = data["edges"]
        self.edge_by_id = {e["id"]: e for e in self.edges}
        self.traffic_lights = {tl["node"]: float(tl["avg_delay_s"])
                               for tl in data.get("traffic_lights", [])}
        self.load_points = data.get("load_points", [])
        self.dump = data["dump"]
        self.vehicles = data["vehicles"]
        self.plows = self.vehicles["plows"]
        self.loaders = self.vehicles["loaders"]
        self.trucks = self.vehicles["trucks"]

    # -- проходимость -----------------------------------------------------
    def fits(self, vehicle_width_m, edge):
        """Габаритное ограничение: машина проезжает, если width + зазор <= ширины."""
        return vehicle_width_m + self.clearance <= edge["width_m"] + 1e-9

    def passable_edges(self, vehicle_width_m):
        return [e for e in self.edges if self.fits(vehicle_width_m, e)]

    # -- скорости ----------------------------------------------------------
    @staticmethod
    def snow_k(snow_cm, snow_ref_cm):
        """min(1, h_ref/h): скорость не растёт выше опорной, падает в глубоком снегу."""
        h = max(float(snow_cm), 1e-6)
        return min(1.0, float(snow_ref_cm) / h)

    @staticmethod
    def slope_k(slope_pct):
        return 1.0 / (1.0 + 0.03 * abs(float(slope_pct)))

    def work_speed_ms(self, plow, edge):
        v = float(plow["v_work_kmh"]) / 3.6
        v *= self.snow_k(edge["snow_cm"], plow["snow_ref_cm"])
        v *= self.slope_k(edge["slope_pct"])
        # Approved calibration profiles express observed/baseline time.  A
        # multiplier above one therefore slows the baseline speed.  Unknown
        # or candidate profiles are intentionally ignored by the planner.
        profile = self.meta.get("calibration_profile") or {}
        if profile.get("status") == "approved":
            groups = profile.get("groups", {})
            mode = profile.get('mode', 'work')
            key = f"{plow.get('class', 'plow')}:{mode}"
            if abs(float(edge.get("slope_pct", 0))) >= 4.0:
                key = f"{key}:steep"
            item = groups.get(key) or groups.get("plow:work")
            if item and float(item.get("multiplier", 1.0)) > 0:
                v /= float(item["multiplier"])
        return v

    def empty_speed_ms(self, vehicle):
        return float(vehicle["v_empty_kmh"]) / 3.6

    # -- проходы плуга ------------------------------------------------------
    def passes(self, plow, edge):
        """Число проходов и эффективная ширина каждого (без двойного учёта).

        Полные проходы -- по ширине отвала; последний -- остаток до ширины дороги,
        чтобы суммарно покрыть ровно width_m, а не passes*blade.
        """
        blade = float(plow["blade_width_m"])
        width = float(edge["width_m"])
        n = int(math.ceil(width / blade - 1e-9))
        eff = [min(blade, width - blade * i) for i in range(n)]
        return n, eff

    def edge_weight(self, edge):
        return self.priority_weights[int(edge["priority"])] * float(edge["length_m"])

    # -- геометрия -----------------------------------------------------------
    def node_lonlat(self, node):
        return [self.nodes[node][0], self.nodes[node][1]]

    def edge_geometry(self, edge):
        return [self.node_lonlat(edge["from_node"]),
                self.node_lonlat(edge["to_node"])]

    @staticmethod
    def offset_right(line, dist_m):
        """Сдвиг линии вправо по ходу (приближённо, метры -> градусы)."""
        (x1, y1), (x2, y2) = line
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy) or 1e-12
        # перпендикуляр вправо по ходу (lon, lat)
        px, py = dy / norm, -dx / norm
        m_per_deg_lon = 111320.0 * math.cos(math.radians((y1 + y2) / 2.0))
        m_per_deg_lat = 111320.0
        return [[x + px * dist_m / m_per_deg_lon, y + py * dist_m / m_per_deg_lat]
                for x, y in line]


def load_problem(path):
    with open(path, encoding="utf-8") as f:
        return Problem(json.load(f))
