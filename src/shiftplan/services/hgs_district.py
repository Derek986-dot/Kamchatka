"""Параметры HGS-плана района и сборка district-плана (T2.12, F-03/F-06/F-07).

Все «магические» константы HGS-демо района собраны в ``HgsDistrictConfig``:
шаги радиуса ядра 1.5-3 км, лимит именованных priority-1 рёбер (<= 450),
``time_limit_s=6``, ``seed=1`` и синтетические спецификации машин. Числа машин
берутся из подрядчика (``plows``/``loaders``/``trucks``), а не хардкодятся.

Модуль не меняет ``services/demo.py``: он предоставляет готовые функции,
которые demo-API должен вызвать для ``engine="hgs"`` (см. докстринг
``build_district_demo``).
"""

from __future__ import annotations

import math
from collections import deque

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..domain.city_map import build_shiftplan_input
from ..domain.model import Problem
from ..plan import build_plan

# Коды диагностик, на которые опираются SPA (T6.4) и тесты (T2.12).
ANALYTICS_NOT_AVAILABLE = "analytics_not_available"
UNSUPPORTED_PARAMETER = "unsupported_parameter"

KM_PER_DEG_LAT = 111.0
DEFAULT_SHIFT_END_S = 28800.0  # 8 ч
DEFAULT_PRIORITY_WEIGHTS = {"1": 10.0, "2": 3.0, "3": 1.0}


class UnsupportedParameterError(ValueError):
    """Параметр не поддерживается движком HGS (HTTP 400, D11)."""

    code = UNSUPPORTED_PARAMETER


class PlowSpec(BaseModel):
    """Синтетическая спецификация плуга для district-демо."""

    model_config = ConfigDict(extra="forbid")

    blade_width_m: float = Field(3.0, gt=0)
    width_m: float = Field(2.6, gt=0)
    v_work_kmh: float = Field(15.0, gt=0)
    v_empty_kmh: float = Field(60.0, gt=0)
    snow_ref_cm: float = Field(4.0, gt=0)

    def to_vehicle(self, index: int, depot: str, shift_start_s: float, shift_end_s: float) -> dict:
        return {
            "id": f"П-{index:02d}",
            "blade_width_m": self.blade_width_m,
            "width_m": self.width_m,
            "v_work_kmh": self.v_work_kmh,
            "v_empty_kmh": self.v_empty_kmh,
            "snow_ref_cm": self.snow_ref_cm,
            "start_node": depot,
            "end_node": depot,
            "shift_start_s": shift_start_s,
            "shift_end_s": shift_end_s,
        }


class LoaderSpec(BaseModel):
    """Синтетическая спецификация погрузчика."""

    model_config = ConfigDict(extra="forbid")

    bucket_m3: float = Field(2.0, gt=0)
    cycle_s: float = Field(60.0, gt=0)
    width_m: float = Field(2.0, gt=0)
    v_empty_kmh: float = Field(40.0, gt=0)

    def to_vehicle(self, index: int, depot: str, shift_start_s: float, shift_end_s: float) -> dict:
        return {
            "id": f"Погр-{index}",
            "bucket_m3": self.bucket_m3,
            "cycle_s": self.cycle_s,
            "width_m": self.width_m,
            "v_empty_kmh": self.v_empty_kmh,
            "base_node": depot,
            "shift_start_s": shift_start_s,
            "shift_end_s": shift_end_s,
        }


class TruckSpec(BaseModel):
    """Синтетическая спецификация самосвала."""

    model_config = ConfigDict(extra="forbid")

    capacity_m3: float = Field(10.0, gt=0)
    width_m: float = Field(2.5, gt=0)
    v_empty_kmh: float = Field(40.0, gt=0)

    def to_vehicle(self, index: int, depot: str, shift_start_s: float, shift_end_s: float) -> dict:
        return {
            "id": f"С-{index}",
            "capacity_m3": self.capacity_m3,
            "width_m": self.width_m,
            "v_empty_kmh": self.v_empty_kmh,
            "start_node": depot,
            "shift_start_s": shift_start_s,
            "shift_end_s": shift_end_s,
        }


class HgsDistrictConfig(BaseModel):
    """Конфигурация HGS-демо района (T2.12)."""

    model_config = ConfigDict(extra="forbid")

    # Шаги радиуса ядра вокруг базы, км. Первый, вместивший min_core_edges,
    # становится рабочим ядром.
    core_radius_steps_km: tuple[float, ...] = (1.5, 2.0, 2.5, 3.0)
    min_core_edges: int = Field(400, ge=1)
    # Ограничение компактного ядра: HGS и последующая симуляция погрузки
    # остаются предсказуемыми по времени. Ядро растёт BFS от базы.
    max_core_nodes: int = Field(160, ge=2)
    max_priority_edges: int = Field(450, ge=1, le=450)
    min_required_edges: int = Field(0, ge=0)
    time_limit_s: float = Field(6.0, gt=0)
    seed: int = 1
    plows: int = Field(5, ge=1, le=50)
    loaders: int = Field(2, ge=0, le=50)
    trucks: int = Field(4, ge=1, le=200)
    district: tuple[float, float, float, float] | None = None
    snow_cm: float = Field(8.0, gt=0, le=60)
    shift_start: str | None = None
    shift_end_s: float = Field(DEFAULT_SHIFT_END_S, gt=0)
    priority_weights: dict[str, float] = Field(
        default_factory=lambda: dict(DEFAULT_PRIORITY_WEIGHTS)
    )
    plow_spec: PlowSpec = Field(default_factory=lambda: PlowSpec())  # pyright: ignore[reportCallIssue]
    loader_spec: LoaderSpec = Field(default_factory=lambda: LoaderSpec())  # pyright: ignore[reportCallIssue]
    truck_spec: TruckSpec = Field(default_factory=lambda: TruckSpec())  # pyright: ignore[reportCallIssue]
    # Активная (approved) политика рёбер; кандидат сюда не попадает.
    edge_policy: dict | None = None

    @field_validator("core_radius_steps_km")
    @classmethod
    def _check_radius_steps(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        steps = tuple(float(step) for step in value)
        if not steps:
            raise ValueError("нужен хотя бы один шаг радиуса ядра")
        if any(not 1.5 <= step <= 3.0 for step in steps):
            raise ValueError("шаги радиуса ядра должны быть в диапазоне 1.5-3 км")
        if steps != tuple(sorted(steps)):
            raise ValueError("шаги радиуса ядра должны возрастать")
        return steps

    @field_validator("district")
    @classmethod
    def _check_district(
        cls, value: tuple[float, float, float, float] | None
    ) -> tuple[float, float, float, float] | None:
        if value is None:
            return None
        if len(value) != 4:
            raise ValueError("district: ожидается [west, south, east, north]")
        west, south, east, north = (float(item) for item in value)
        if not (west < east and south < north):
            raise ValueError("district: нужно west < east и south < north")
        return (west, south, east, north)

    @classmethod
    def from_contractor(cls, contractor: dict) -> HgsDistrictConfig:
        """Собрать конфиг из записи ``data/contractors.json``.

        Числа машин берутся из подрядчика, поэтому разные подрядчики дают
        разные демо-планы без правок кода.
        """
        if not isinstance(contractor, dict):
            raise TypeError("contractor должен быть JSON-объектом")
        try:
            plows = int(contractor["plows"])
            loaders = int(contractor["loaders"])
            trucks = int(contractor["trucks"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("contractor должен содержать целые plows/loaders/trucks") from error
        return cls(  # pyright: ignore[reportCallIssue]
            plows=plows,
            loaders=loaders,
            trucks=trucks,
            district=contractor.get("district"),
        )

    def synthetic_vehicles(self, depot: str) -> dict[str, list[dict]]:
        """Полный набор машин района по синтетическим спецификациям."""
        return {
            "plows": [
                self.plow_spec.to_vehicle(index, depot, 0.0, self.shift_end_s)
                for index in range(1, self.plows + 1)
            ],
            "loaders": [
                self.loader_spec.to_vehicle(index, depot, 0.0, self.shift_end_s)
                for index in range(1, self.loaders + 1)
            ],
            "trucks": [
                self.truck_spec.to_vehicle(index, depot, 0.0, self.shift_end_s)
                for index in range(1, self.trucks + 1)
            ],
        }


def reject_unsupported_parameters(payload: dict) -> None:
    """Отклонить параметры, которые HGS-демо не умеет (D11).

    ``demo.py`` должен вызвать это до запуска HGS и вернуть HTTP 400 с кодом
    ``unsupported_parameter`` (см. отчёт по T2.12).
    """
    if isinstance(payload, dict) and "ways_per_plow" in payload:
        raise UnsupportedParameterError(
            "ways_per_plow не поддерживается движком HGS (он сам планирует улицы)"
        )


def _nearest_node(nodes: list[dict], lon: float, lat: float) -> dict | None:
    best = None
    best_distance = float("inf")
    cos_lat = math.cos(math.radians(lat))
    for node in nodes:
        dx = (float(node["lon"]) - lon) * cos_lat
        dy = float(node["lat"]) - lat
        distance = dx * dx + dy * dy
        if distance < best_distance:
            best_distance = distance
            best = node
    return best


def _district_anchor(graph: dict, district: tuple[float, float, float, float]) -> dict | None:
    """Узел-база в центре плотности именованных priority-1 улиц района.

    Середина bbox подрядчика может попасть в разреженный разрыв между
    районами (например, между Петропавловском и Елизово), где нет именованных
    улиц. Тогда HGS нечего планировать, и план выходит с пустыми таймлайнами.
    Берём центроид середин именованных priority-1 рёбер внутри bbox и
    ближайший к нему узел-конец такого ребра -- это гарантированно связная
    застроенная зона.
    """
    west, south, east, north = district
    nodes_by_id = {str(node["id"]): node for node in graph["nodes"]}
    midpoints: list[tuple[float, float]] = []
    endpoint_ids: set[str] = set()
    for edge in graph["edges"]:
        if not edge.get("name") or int(edge.get("priority") or 3) != 1:
            continue
        inside = [
            (float(lon), float(lat))
            for lon, lat in (edge.get("geometry") or [])
            if west <= lon <= east and south <= lat <= north
        ]
        if not inside:
            continue
        midpoints.append(
            (
                sum(point[0] for point in inside) / len(inside),
                sum(point[1] for point in inside) / len(inside),
            )
        )
        endpoint_ids.add(str(edge["u"]))
        endpoint_ids.add(str(edge["v"]))
    if not midpoints:
        return _nearest_node(graph["nodes"], (west + east) / 2.0, (south + north) / 2.0)
    center_lon = sum(point[0] for point in midpoints) / len(midpoints)
    center_lat = sum(point[1] for point in midpoints) / len(midpoints)
    candidates = [nodes_by_id[node_id] for node_id in endpoint_ids if node_id in nodes_by_id]
    if not candidates:
        return _nearest_node(graph["nodes"], center_lon, center_lat)
    return _nearest_node(candidates, center_lon, center_lat)


def _core_subgraph(graph: dict, depot_node: dict, config: HgsDistrictConfig):
    """Реальный граф, обрезанный до ядра вокруг базы по шагам радиуса."""
    sub = None
    radius_km = None
    for step_km in config.core_radius_steps_km:
        radius = step_km / KM_PER_DEG_LAT
        west = float(depot_node["lon"]) - radius
        south = float(depot_node["lat"]) - radius
        east = float(depot_node["lon"]) + radius
        north = float(depot_node["lat"]) + radius
        edges = [
            edge
            for edge in graph["edges"]
            if any(west <= lon <= east and south <= lat <= north for lon, lat in edge["geometry"])
        ]
        if len(edges) >= config.min_core_edges:
            node_ids = {str(edge["u"]) for edge in edges} | {str(edge["v"]) for edge in edges}
            nodes = [node for node in graph["nodes"] if str(node["id"]) in node_ids]
            sub = {
                "meta": {**(graph.get("meta") or {}), "bbox": [west, south, east, north]},
                "nodes": nodes,
                "edges": edges,
            }
            radius_km = step_km
            break
    if sub is None:
        raise ValueError(
            "вокруг базы слишком мало дорог для HGS: "
            f"нужно {config.min_core_edges} рёбер в радиусе "
            f"{config.core_radius_steps_km[-1]:g} км"
        )
    if radius_km is None:
        raise ValueError("не удалось определить радиус ядра")
    return sub, radius_km


def _compact_core(core: dict, depot_id: str, max_nodes: int) -> dict:
    """Связное компактное ядро вокруг базы (BFS по рёбрам ядра)."""
    adjacency: dict[str, set[str]] = {}
    for edge in core["edges"]:
        left, right = str(edge["u"]), str(edge["v"])
        adjacency.setdefault(left, set()).add(right)
        adjacency.setdefault(right, set()).add(left)
    seen = {depot_id}
    queue = deque([depot_id])
    while queue and len(seen) < max_nodes:
        current = queue.popleft()
        for neighbour in sorted(adjacency.get(current, ())):
            if neighbour in seen:
                continue
            seen.add(neighbour)
            queue.append(neighbour)
            if len(seen) >= max_nodes:
                break
    edges = [edge for edge in core["edges"] if str(edge["u"]) in seen and str(edge["v"]) in seen]
    nodes = [node for node in core["nodes"] if str(node["id"]) in seen]
    return {"meta": core["meta"], "nodes": nodes, "edges": edges}


def _required_edges(sub: dict, config: HgsDistrictConfig) -> list[str]:
    """Именованные priority-1 рёбра (до лимита), при пустоте -- priority<=2."""
    named = [
        edge for edge in sub["edges"] if edge.get("name") and int(edge.get("priority") or 3) == 1
    ]
    named.sort(key=lambda edge: float(edge.get("length_m", 0.0)), reverse=True)
    required = [edge["id"] for edge in named[: config.max_priority_edges]]
    if not required or len(required) < config.min_required_edges:
        chosen = set(required)
        extra = [
            edge
            for edge in sub["edges"]
            if edge.get("name") and int(edge.get("priority") or 9) <= 2 and edge["id"] not in chosen
        ]
        extra.sort(key=lambda edge: float(edge.get("length_m", 0.0)), reverse=True)
        required.extend(edge["id"] for edge in extra[: config.max_priority_edges - len(required)])
    return required


def _dump_node(sub: dict, depot_id: str) -> dict:
    """Достижимый узел на окраине ядра: общий полигон, не база."""
    adjacency: dict[str, set[str]] = {}
    for edge in sub["edges"]:
        left, right = str(edge["u"]), str(edge["v"])
        adjacency.setdefault(left, set()).add(right)
        adjacency.setdefault(right, set()).add(left)
    seen = {depot_id}
    queue = [depot_id]
    while queue:
        current = queue.pop()
        for neighbour in adjacency.get(current, ()):
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    by_id = {str(node["id"]): node for node in sub["nodes"]}
    reachable = [by_id[node_id] for node_id in seen if node_id in by_id]
    depot = by_id[depot_id]
    candidates = [node for node in reachable if str(node["id"]) != depot_id] or [depot]
    center_lat = math.radians(float(depot["lat"]))

    def distance_from_depot(node: dict) -> float:
        dx = (float(node["lon"]) - float(depot["lon"])) * math.cos(center_lat)
        dy = float(node["lat"]) - float(depot["lat"])
        return dx * dx + dy * dy

    return max(candidates, key=distance_from_depot)


def _normalize_scale_start(value: str | None) -> str:
    scale_start = value or "2026-11-24T08:00"
    if "T" in scale_start and "+" not in scale_start and not scale_start.endswith("Z"):
        scale_start += ":00+12:00"
    elif scale_start.count(":") == 2 and "+" not in scale_start and not scale_start.endswith("Z"):
        scale_start += "+12:00"
    return scale_start


def build_district_plan(graph: dict, config: HgsDistrictConfig) -> tuple[dict, dict, float]:
    """Прогнать HGS на реальном ядре района; вернуть (plan, diagnostics, radius_km)."""
    if config.district is None:
        raise ValueError("district bbox не задан: нельзя выбрать базу района")
    west, south, east, north = config.district
    anchor_node = _district_anchor(graph, (west, south, east, north))
    if anchor_node is None:
        raise ValueError("не нашёл узел базы в графе")
    anchor_lon = float(anchor_node["lon"])
    anchor_lat = float(anchor_node["lat"])

    sub, radius_km = _core_subgraph(graph, anchor_node, config)
    base_depot = _nearest_node(sub["nodes"], anchor_lon, anchor_lat) or anchor_node
    depot_id = str(base_depot["id"])

    # Компактное ядро может попасть в квартал без именованных улиц: тогда HGS
    # нечего планировать. Растим ядро BFS вокруг базы, пока не наберём
    # достаточно именованных priority-1 рёбер; если не вышло -- берём лучшее
    # из перебранных, а в крайнем случае -- полное ядро радиуса.
    min_required = max(config.plows, 20)
    chosen_sub: dict | None = None
    chosen_depot: dict | None = None
    best_sub: dict | None = None
    best_depot: dict | None = None
    best_required = -1
    for factor in (1, 2, 4):
        core = _compact_core(sub, depot_id, config.max_core_nodes * factor)
        core_depot = _nearest_node(core["nodes"], anchor_lon, anchor_lat) or base_depot
        required_count = len(_required_edges(core, config))
        if required_count > best_required:
            best_required = required_count
            best_sub, best_depot = core, core_depot
        if required_count >= min_required:
            chosen_sub, chosen_depot = core, core_depot
            break
    if chosen_sub is None:
        chosen_sub, chosen_depot = (
            (best_sub, best_depot) if best_sub is not None else (sub, base_depot)
        )
    sub = chosen_sub
    if chosen_depot is None:
        raise ValueError("не удалось выбрать базу района")
    depot_node = chosen_depot
    depot = str(depot_node["id"])

    edge_name = {edge["id"]: edge.get("name") for edge in sub["edges"]}
    required = _required_edges(sub, config)
    if not required:
        raise ValueError("в ядре района нет именованных улиц для HGS")

    dump_node = _dump_node(sub, depot)
    dump_id = str(dump_node["id"])

    scenario = {
        "meta": {
            "name": "HGS district core",
            "zone": "Petropavlovsk-Kamchatsky",
            "tz": "Asia/Kamchatka",
            "scale_start_utc": _normalize_scale_start(config.shift_start),
            "clearance_m": 0.5,
            "priority_weights": dict(config.priority_weights),
            "snow_cm": float(config.snow_cm),
        },
        "vehicles": config.synthetic_vehicles(depot),
        "dump": {
            "node": dump_id,
            "name": "Снегополигон (общий, за городом)",
            "unload_s": 300.0,
        },
        "load_points": [{"node": depot, "name": "База"}],
        "traffic_lights": [],
        "required": {"edges": required},
    }
    data, diagnostics = build_shiftplan_input(sub, scenario, snow_cm=config.snow_cm)
    if config.edge_policy:
        data.setdefault("meta", {})["edge_policy"] = config.edge_policy
    plan = build_plan(
        Problem(data),
        engine="hgs",
        hgs_time_limit_s=config.time_limit_s,
        hgs_seed=config.seed,
    )

    for vehicle in plan.get("vehicles", []):
        for segment in vehicle.get("timeline", []):
            if not segment.get("street") and segment.get("edge_id"):
                segment["street"] = edge_name.get(segment["edge_id"])
    passes = [
        segment.get("pass")
        for vehicle in plan.get("vehicles", [])
        for segment in vehicle.get("timeline", [])
        if segment.get("kind") == "work" and isinstance(segment.get("pass"), (int, float))
    ]
    if passes and min(passes) >= 1:
        for vehicle in plan.get("vehicles", []):
            for segment in vehicle.get("timeline", []):
                if isinstance(segment.get("pass"), (int, float)):
                    segment["pass"] -= 1

    dump_lon, dump_lat = float(dump_node["lon"]), float(dump_node["lat"])
    half = 0.00055
    plan["dump"] = {
        "node": int(dump_id) if dump_id.isdigit() else dump_id,
        "name": "Снегополигон (общий, за городом)",
        "lon": round(dump_lon, 7),
        "lat": round(dump_lat, 7),
        "polygon": [
            [round(dump_lon - half, 7), round(dump_lat - half, 7)],
            [round(dump_lon + half, 7), round(dump_lat - half, 7)],
            [round(dump_lon + half, 7), round(dump_lat + half, 7)],
            [round(dump_lon - half, 7), round(dump_lat + half, 7)],
            [round(dump_lon - half, 7), round(dump_lat - half, 7)],
        ],
    }
    plan["depot"] = {
        "node": int(depot) if depot.isdigit() else depot,
        "name": "База",
        "lon": round(float(depot_node["lon"]), 7),
        "lat": round(float(depot_node["lat"]), 7),
    }
    plan["load_points"] = [plan["depot"]]
    plan.setdefault("meta", {})
    plan["meta"]["engine"] = "hgs"
    plan["meta"]["snow_cm"] = float(config.snow_cm)
    normalized_passes = [
        segment.get("pass")
        for vehicle in plan.get("vehicles", [])
        for segment in vehicle.get("timeline", [])
        if segment.get("kind") == "work" and isinstance(segment.get("pass"), (int, float))
    ]
    if normalized_passes:
        plan["meta"]["passes"] = int(max(normalized_passes)) + 1
    plan["meta"]["hgs_note"] = (
        "HGS на реальном городском графе: ядро ~%.1f км вокруг базы, "
        "%d улиц-рёбер, общий полигон на краю ядра." % (radius_km, len(required))
    )
    return plan, diagnostics, radius_km


def build_district_demo(
    graph: dict,
    contractor: dict,
    *,
    config: HgsDistrictConfig | None = None,
    payload: dict | None = None,
) -> dict:
    """Готовый ответ HGS-демо района.

    ``services/demo.py`` должен для ``engine="hgs"``:
    1) вызвать :func:`reject_unsupported_parameters` для payload;
    2) собрать ``HgsDistrictConfig.from_contractor(contractor)``;
    3) вернуть результат этой функции как есть.

    Аналитика GPS для HGS-плана не строится (F-06): вместо молчаливо пустого
    ``analytics`` ответ содержит ``analytics: null`` и диагностику
    ``analytics_not_available`` с кодом ``ANALYTICS_NOT_AVAILABLE``.
    """
    if payload is not None:
        reject_unsupported_parameters(payload)
    active = config or HgsDistrictConfig.from_contractor(contractor)
    plan, adapter_diagnostics, radius_km = build_district_plan(graph, active)
    analytics = None  # у HGS-плана нет GPS-телеметрии
    diagnostics = [
        {
            "code": ANALYTICS_NOT_AVAILABLE,
            "message": "HGS-план района не содержит GPS-телеметрии; аналитика недоступна.",
        }
    ]
    return {
        "ok": True,
        "engine": "hgs",
        "contractor": contractor,
        "bbox": list(active.district) if active.district else None,
        "radius_km": radius_km,
        "plan": plan,
        "analytics": analytics,
        "diagnostics": diagnostics,
        "adapter_diagnostics": adapter_diagnostics,
    }
