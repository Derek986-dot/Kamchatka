# -*- coding: utf-8 -*-
"""Загрузка и индексация входной модели (граф, машины, светофоры, полигон)."""
import json
import math

from .policy import (is_active, priority_multiplier, skip_service,
                     travel_multiplier)


class Problem:
    def __init__(self, data):
        self.data = data
        self.meta = data["meta"]
        self.clearance = float(self.meta.get("clearance_m", 0.5))
        self.priority_weights = {int(k): float(v) for k, v in
                                 self.meta["priority_weights"].items()}
        self.policy = self._active_policy()
        self.skipped_edges = []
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

    def _active_policy(self):
        """Approved edge policy из calibration_profile или meta.edge_policy."""
        profile = self.meta.get("calibration_profile")
        if isinstance(profile, dict) and profile.get("status") == "approved":
            policy = profile.get("edge_policy")
            if isinstance(policy, dict):
                # Статус политики наследуется от approved-профиля.
                return policy
        policy = self.meta.get("edge_policy")
        return policy if is_active(policy) else {}

    def travel_multiplier(self, edge):
        return travel_multiplier(self.policy, edge.get("id"))

    def priority_multiplier(self, edge):
        return priority_multiplier(self.policy, edge.get("id"))

    def skips_service(self, edge):
        return skip_service(self.policy, edge.get("id"))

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
        return (self.priority_weights[int(edge["priority"])]
                * float(edge["length_m"])
                * self.priority_multiplier(edge))

    # -- геометрия -----------------------------------------------------------
    def node_lonlat(self, node):
        return [self.nodes[node][0], self.nodes[node][1]]

    def edge_geometry(self, edge):
        geometry = edge.get("geometry")
        if isinstance(geometry, (list, tuple)) and len(geometry) >= 2:
            return [[float(point[0]), float(point[1])] for point in geometry]
        return [self.node_lonlat(edge["from_node"]),
                self.node_lonlat(edge["to_node"])]

    @staticmethod
    def offset_right(line, dist_m):
        """Сдвиг вправо полилинии в локальной метрической проекции.

        На острых/обратных углах строится скос вместо неограниченной miter-иглы.
        """
        points = [[float(p[0]), float(p[1])] for p in line]
        compact = [points[0]] if points else []
        for point in points[1:]:
            if point != compact[-1]:
                compact.append(point)
        if len(compact) < 2 or not dist_m:
            return compact

        lat0 = sum(p[1] for p in compact) / len(compact)
        sx = 111320.0 * max(abs(math.cos(math.radians(lat0))), 1e-6)
        sy = 111320.0
        origin = compact[0]
        xy = [((p[0] - origin[0]) * sx, (p[1] - origin[1]) * sy)
              for p in compact]
        directions, normals = [], []
        for a, b in zip(xy, xy[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            directions.append((dx / length, dy / length))
            normals.append((dy / length, -dx / length))

        shifted = [(xy[0][0] + normals[0][0] * dist_m,
                    xy[0][1] + normals[0][1] * dist_m)]
        miter_limit = max(abs(dist_m) * 4.0, 0.05)
        for i in range(1, len(xy) - 1):
            prev_n, next_n = normals[i - 1], normals[i]
            mx, my = prev_n[0] + next_n[0], prev_n[1] + next_n[1]
            mlen = math.hypot(mx, my)
            if mlen < 1e-8:  # 180-degree reversal: bevel the cusp.
                for nx, ny in (prev_n, next_n):
                    shifted.append((xy[i][0] + nx * dist_m,
                                    xy[i][1] + ny * dist_m))
                continue
            mx, my = mx / mlen, my / mlen
            denom = mx * next_n[0] + my * next_n[1]
            scale = dist_m / denom if abs(denom) > 1e-8 else float("inf")
            if not math.isfinite(scale) or abs(scale) > miter_limit:
                shifted.extend(((xy[i][0] + prev_n[0] * dist_m,
                                 xy[i][1] + prev_n[1] * dist_m),
                                (xy[i][0] + next_n[0] * dist_m,
                                 xy[i][1] + next_n[1] * dist_m)))
            else:
                shifted.append((xy[i][0] + mx * scale,
                                xy[i][1] + my * scale))
        shifted.append((xy[-1][0] + normals[-1][0] * dist_m,
                        xy[-1][1] + normals[-1][1] * dist_m))
        return [[origin[0] + x / sx, origin[1] + y / sy] for x, y in shifted]


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def validate_problem(problem):
    """Проверить вход до расчёта; ошибка — понятный ValueError.

    Ловит пустые/битые данные, на которых раньше были IndexError,
    KeyError, min() по пустому списку или деление на ноль.
    """
    errors = []
    data = problem.data
    nodes = data.get("nodes") or []
    node_ids = set()
    for i, node in enumerate(nodes):
        nid = node.get("id")
        if nid is None:
            errors.append(f"nodes[{i}]: нет id")
            continue
        if nid in node_ids:
            errors.append(f"узел {nid!r} объявлен повторно")
        node_ids.add(nid)
        for key in ("lon", "lat"):
            if _num(node.get(key)) is None:
                errors.append(f"узел {nid!r}: {key} не число")

    weights = data.get("meta", {}).get("priority_weights") or {}
    edge_ids = set()
    for i, edge in enumerate(problem.edges or []):
        eid = edge.get("id")
        if eid is None:
            errors.append(f"edges[{i}]: нет id")
            continue
        if eid in edge_ids:
            errors.append(f"ребро {eid!r} объявлено повторно")
        edge_ids.add(eid)
        for key in ("from_node", "to_node"):
            if edge.get(key) not in node_ids:
                errors.append(f"ребро {eid!r}: {key}={edge.get(key)!r} "
                              f"отсутствует в nodes")
        length = _num(edge.get("length_m"))
        width = _num(edge.get("width_m"))
        if length is None or length < 0:
            errors.append(f"ребро {eid!r}: length_m должен быть >= 0")
        if width is None or width < 0:
            errors.append(f"ребро {eid!r}: width_m должен быть >= 0")
        for key in ("snow_cm", "slope_pct"):
            if _num(edge.get(key)) is None:
                errors.append(f"ребро {eid!r}: {key} не число")
        try:
            prio = int(edge.get("priority"))
        except (TypeError, ValueError):
            prio = None
        if prio is None:
            errors.append(f"ребро {eid!r}: priority не целое")
        elif str(prio) not in {str(k) for k in weights}:
            errors.append(f"ребро {eid!r}: priority {prio} отсутствует в "
                          f"meta.priority_weights")

    vehicles = data.get("vehicles") or {}
    classes = (("plows", "плуг"), ("loaders", "погрузчик"),
               ("trucks", "самосвал"))
    seen_vehicle_ids = set()
    for cls, label in classes:
        rows = vehicles.get(cls) or []
        for v in rows:
            vid = v.get("id")
            if vid is None:
                errors.append(f"{cls}: машина без id")
                continue
            if vid in seen_vehicle_ids:
                errors.append(f"id машины {vid!r} повторяется")
            seen_vehicle_ids.add(vid)
            start = _num(v.get("shift_start_s"))
            end = _num(v.get("shift_end_s"))
            if start is None or end is None:
                errors.append(f"{label} {vid!r}: нет shift_start_s/shift_end_s")
            elif end < start:
                errors.append(f"{label} {vid!r}: shift_end_s < shift_start_s")
            if cls == "plows":
                for key, low in (("blade_width_m", 0), ("width_m", 0),
                                 ("v_work_kmh", 0), ("v_empty_kmh", 0),
                                 ("snow_ref_cm", 0)):
                    value = _num(v.get(key))
                    if value is None or value <= low:
                        errors.append(f"плуг {vid!r}: {key} должен быть > 0")
                if v.get("start_node") not in node_ids:
                    errors.append(f"плуг {vid!r}: start_node отсутствует")
                if v.get("end_node") not in node_ids:
                    errors.append(f"плуг {vid!r}: end_node отсутствует")
            elif cls == "loaders":
                for key in ("bucket_m3", "cycle_s", "v_empty_kmh"):
                    value = _num(v.get(key))
                    if value is None or value <= 0:
                        errors.append(f"погрузчик {vid!r}: {key} должен быть > 0")
                if _num(v.get("width_m")) is None or _num(v.get("width_m")) <= 0:
                    errors.append(f"погрузчик {vid!r}: width_m должен быть > 0")
                if v.get("base_node") not in node_ids:
                    errors.append(f"погрузчик {vid!r}: base_node отсутствует")
            else:
                for key in ("capacity_m3", "v_empty_kmh"):
                    value = _num(v.get(key))
                    if value is None or value <= 0:
                        errors.append(f"самосвал {vid!r}: {key} должен быть > 0")
                if _num(v.get("width_m")) is None or _num(v.get("width_m")) <= 0:
                    errors.append(f"самосвал {vid!r}: width_m должен быть > 0")
                if v.get("start_node") not in node_ids:
                    errors.append(f"самосвал {vid!r}: start_node отсутствует")

    if not (vehicles.get("plows") or []):
        errors.append("во входе нет плугов (vehicles.plows)")
    if not (vehicles.get("loaders") or []):
        errors.append("во входе нет погрузчиков (vehicles.loaders)")

    dump = data.get("dump") or {}
    if dump.get("node") not in node_ids:
        errors.append(f"dump.node={dump.get('node')!r} отсутствует в nodes")
    if _num(dump.get("unload_s")) is None or _num(dump.get("unload_s")) < 0:
        errors.append("dump.unload_s должен быть числом >= 0")

    for tl in data.get("traffic_lights") or []:
        if tl.get("node") not in node_ids:
            errors.append(f"светофор: node={tl.get('node')!r} отсутствует")
        if _num(tl.get("avg_delay_s")) is None or \
                _num(tl.get("avg_delay_s")) < 0:
            errors.append("светофор: avg_delay_s должен быть >= 0")

    if errors:
        raise ValueError("некорректный вход: " + "; ".join(errors))
    return True


def load_problem(path):
    with open(path, encoding="utf-8") as f:
        return Problem(json.load(f))
