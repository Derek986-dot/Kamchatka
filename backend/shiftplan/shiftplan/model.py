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
        """Полилиния ребра (WGS84) или отрезок from_node -> to_node.

        Реальная ``geometry`` используется, когда в ней минимум 2 точки;
        иначе — обратная совместимость: отрезок между узлами.
        """
        geo = edge.get("geometry")
        if isinstance(geo, (list, tuple)) and len(geo) >= 2:
            out = []
            for point in geo:
                if isinstance(point, (list, tuple)) and len(point) >= 2:
                    out.append([float(point[0]), float(point[1])])
            if len(out) >= 2:
                return out
        return [self.node_lonlat(edge["from_node"]),
                self.node_lonlat(edge["to_node"])]

    def path_geometry(self, edge_ids):
        """Непрерывная полилиния пути по упорядоченным id рёбер.

        Соседние рёбра сшиваются по совпадающей концевой точке; направление
        ребра в пути всегда совпадает с его ``from_node -> to_node``, поэтому
        геометрия берётся как есть.
        """
        coords = []
        for eid in edge_ids or []:
            edge = self.edge_by_id.get(eid)
            if edge is None:
                continue
            geo = self.edge_geometry(edge)
            if coords and len(coords[-1]) == 2 and len(geo[0]) == 2 \
                    and abs(coords[-1][0] - geo[0][0]) < 1e-7 \
                    and abs(coords[-1][1] - geo[0][1]) < 1e-7:
                coords.extend(geo[1:])
            else:
                coords.extend(geo)
        return coords

    @staticmethod
    def offset_right(line, dist_m):
        """Сдвиг линии вправо по ходу на ``dist_m`` метров.

        Работает и для отрезка (2 точки), и для полилинии N точек: в
        внутренних вершинах берётся биссектриса соседних сегментов с
        miter-поправкой (1/cos(θ/2), ограничена), на развороте ~180° —
        нормаль входящего сегмента. Метры переводятся в градусы по широте.
        """
        pts = [[float(p[0]), float(p[1])] for p in line]
        if len(pts) < 2 or abs(float(dist_m)) < 1e-12:
            return pts
        dist_m = float(dist_m)
        lat0 = sum(p[1] for p in pts) / len(pts)
        m_per_deg_lon = 111320.0 * math.cos(math.radians(lat0))
        m_per_deg_lat = 111320.0
        xs = [p[0] * m_per_deg_lon for p in pts]
        ys = [p[1] * m_per_deg_lat for p in pts]
        n = len(pts)

        def segment(i):
            dx = xs[i + 1] - xs[i]
            dy = ys[i + 1] - ys[i]
            norm = math.hypot(dx, dy) or 1e-12
            return dx / norm, dy / norm

        out = []
        for i in range(n):
            if i == 0:
                dx, dy = segment(0)
                scale = 1.0
            elif i == n - 1:
                dx, dy = segment(n - 2)
                scale = 1.0
            else:
                ax, ay = segment(i - 1)
                bx, by = segment(i)
                dx, dy = ax + bx, ay + by
                norm = math.hypot(dx, dy)
                if norm < 1e-6:
                    # разворот ~180°: сдвиг по нормали входящего сегмента
                    dx, dy = ax, ay
                    scale = 1.0
                else:
                    dx, dy = dx / norm, dy / norm
                    cos_half = ax * dx + ay * dy
                    scale = 1.0 / max(cos_half, 0.35)
            # перпендикуляр вправо по ходу (lon, lat)
            px, py = dy, -dx
            out.append([(xs[i] + px * dist_m * scale) / m_per_deg_lon,
                        (ys[i] + py * dist_m * scale) / m_per_deg_lat])
        return out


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
                for key in ("bucket_m3", "cycle_s"):
                    value = _num(v.get(key))
                    if value is None or value <= 0:
                        errors.append(f"погрузчик {vid!r}: {key} должен быть > 0")
                if _num(v.get("width_m")) is None or _num(v.get("width_m")) <= 0:
                    errors.append(f"погрузчик {vid!r}: width_m должен быть > 0")
                if v.get("base_node") not in node_ids:
                    errors.append(f"погрузчик {vid!r}: base_node отсутствует")
            else:
                if _num(v.get("capacity_m3")) is None or \
                        _num(v.get("capacity_m3")) <= 0:
                    errors.append(f"самосвал {vid!r}: capacity_m3 должен быть > 0")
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
