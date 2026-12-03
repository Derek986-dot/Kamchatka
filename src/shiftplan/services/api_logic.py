"""HTTP-free logic shared by the FastAPI routers (TZ 4.2/4.3).

Ported from the legacy stdlib server so the API keeps identical validation,
error messages and demo behaviour while running under FastAPI/uvicorn. The
request/response glue lives in ``shiftplan.api``; this module only deals with
files, graphs, plans and an API-level validation error.
"""

from __future__ import annotations

import base64
import json
import math
import os
import tempfile
import threading
import urllib.error
import urllib.request
from urllib.parse import unquote

from shiftplan.domain.model import Problem
from shiftplan.domain.policy import PolicyError, is_active, validate_policy
from shiftplan.engines.hgs_cpp import (
    HgsBinaryNotFoundError,
    HgsError,
    hgs_build_info,
    resolve_hgs_binary,
)
from shiftplan.plan import build_plan

# src/shiftplan/services/api_logic.py -> shiftplan -> src -> <repo>
_SERVICES_DIR = os.path.dirname(os.path.abspath(__file__))
_SHIFTPLAN_DIR = os.path.dirname(_SERVICES_DIR)
_SRC_DIR = os.path.dirname(_SHIFTPLAN_DIR)
PROJECT_ROOT = os.path.dirname(_SRC_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
MAPS_DIR = os.path.join(DATA_DIR, "maps")
EXAMPLES_DIR = os.path.join(DATA_DIR, "examples")
TILES_DIR = os.path.join(DATA_DIR, "tiles")
TILE_URL = os.environ.get("SNEGOPLAN_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
TILE_USER_AGENT = "Snegoplan/0.1 (local pilot; Derek986-dot/Kamchatka)"
TILE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")  # PNG / JPEG / WebP
TILE_CACHE_MAX_PER_DIR = 5000

# Полный городской граф (~53 МБ JSON) отдаётся только по явному ?full=1.
MAX_FULL_GRAPH_BYTES = 8 * 1024 * 1024
# Ограничение одновременных тяжёлых расчётов (замена legacy PLAN_SEMAPHORE).
PLAN_SEMAPHORE = threading.BoundedSemaphore(2)
ENGINES = ("swgi", "hgs")
DEFAULT_ENGINE = "swgi"


def _inside(root, path):
    """Абсолютный path лежит внутри root (по realpath, без выхода по симлинку)."""
    try:
        root_real = os.path.realpath(root)
        path_real = os.path.realpath(path)
        return os.path.commonpath([path_real, root_real]) == root_real
    except (OSError, ValueError):
        return False


class ApiError(Exception):
    """Ожидаемая ошибка API: HTTP-код + понятное сообщение."""

    def __init__(self, status, message, details=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details


def _city_adapter():
    """Ленивая загрузка канонического адаптера городской карты."""
    from shiftplan.domain import city_map as module

    return module


def _demo_generator():
    """Ленивая загрузка канонического генератора демо-маршрутов (T3.5)."""
    from shiftplan.services import demo as module

    return module


def _hgs_info():
    try:
        path = resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        return {"available": False, "path": None}
    info = {"available": True, "path": path}
    build = hgs_build_info(path)
    if build:
        info["version"] = build.get("git_sha") or build.get("source_hash")
        info["built_at"] = build.get("built_at")
        info["compiler"] = build.get("compiler")
    return info


def _tile_bytes(z, x, y):
    if not 0 <= z <= 19:
        raise ApiError(400, "тайл: zoom вне диапазона 0..19")
    limit = 1 << z
    if not (0 <= x < limit and 0 <= y < limit):
        raise ApiError(400, "тайл: x/y вне диапазона для zoom")
    folder = os.path.join(TILES_DIR, str(z), str(x))
    path = os.path.join(folder, "%d.png" % y)
    if os.path.isfile(path):
        with open(path, "rb") as f:
            return f.read()
    request = urllib.request.Request(  # noqa: S310 - URL из TILE_URL (https)
        TILE_URL.format(z=z, x=x, y=y), headers={"User-Agent": TILE_USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
            data = response.read()
    except (urllib.error.URLError, TimeoutError) as e:
        raise ApiError(502, f"тайл-сервер недоступен: {e}") from None
    if not data:
        raise ApiError(502, "тайл-сервер вернул пустой ответ")
    if not data.startswith(TILE_MAGIC):
        # Раньше любой ответ (HTML ошибки, JSON) кэшировался и отдавался как image/png.
        raise ApiError(502, "тайл-сервер вернул не изображение")
    os.makedirs(folder, exist_ok=True)
    try:
        if len(os.listdir(folder)) >= TILE_CACHE_MAX_PER_DIR:
            return data  # кэш каталога полон: отдаём, но не пишем (иначе диск)
    except OSError:
        pass
    temp = path + ".tmp"
    with open(temp, "wb") as f:
        f.write(data)
    os.replace(temp, path)
    return data


def _safe_join(root, relative):
    """Абсолютный путь внутри root или None (защита от ../ и симлинков)."""
    relative = unquote(str(relative)).replace("\\", "/").lstrip("/")
    root_real = os.path.realpath(root)
    candidate = os.path.realpath(os.path.join(root_real, relative))
    try:
        if os.path.commonpath([candidate, root_real]) != root_real:
            return None
    except ValueError:  # разные диски на Windows
        return None
    return candidate


def _load_json_file(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


GRAPH_CACHE = {}
GRAPH_CACHE_LOCK = threading.Lock()


def _load_graph_cached(path):
    """Parse/validate the city graph once per file version.

    graph_city_data.js is ~50 MB; without a cache every /api/maps request paid
    the full JSON parse + schema validation cost.
    """
    stat = os.stat(path)
    key = (os.path.abspath(path), stat.st_mtime_ns, stat.st_size)
    with GRAPH_CACHE_LOCK:
        cached = GRAPH_CACHE.get(key)
    if cached is not None:
        return cached
    graph = _city_adapter().load_city_graph(path)
    with GRAPH_CACHE_LOCK:
        GRAPH_CACHE.clear()
        GRAPH_CACHE[key] = graph
    return graph


def _parse_bbox(value):
    parts = [part.strip() for part in str(value).split(",")]
    if len(parts) != 4 or not all(parts):
        raise ApiError(400, "bbox: ожидается minlon,minlat,maxlon,maxlat")
    try:
        west, south, east, north = (float(part) for part in parts)
    except ValueError:
        raise ApiError(400, "bbox: координаты должны быть числами") from None
    if not (west < east and south < north):
        raise ApiError(400, "bbox: нужен порядок minlon<maxlon, minlat<maxlat")
    return [west, south, east, north]


def _parse_int(query, name, default, minimum, maximum):
    raw = query.get(name)
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ApiError(400, f"{name}: ожидается целое число") from None
    return max(minimum, min(maximum, value))


def _point_in_bbox(lon, lat, bbox):
    west, south, east, north = bbox
    return west <= lon <= east and south <= lat <= north


def _segment_hits_bbox(a, b, bbox):
    """True if segment a-b touches the bbox (endpoint inside or crossing)."""
    if _point_in_bbox(a[0], a[1], bbox) or _point_in_bbox(b[0], b[1], bbox):
        return True
    west, south, east, north = bbox
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    p = (-dx, dx, -dy, dy)
    q = (a[0] - west, east - a[0], a[1] - south, north - a[1])
    lower, upper = 0.0, 1.0
    for pi, qi in zip(p, q, strict=False):
        if pi == 0:
            if qi < 0:
                return False
            continue
        t = qi / pi
        if pi < 0:
            lower = max(lower, t)
        else:
            upper = min(upper, t)
        if lower > upper:
            return False
    return True


def _line_hits_bbox(coords, bbox):
    if not coords:
        return False
    if len(coords) == 1:
        return _point_in_bbox(coords[0][0], coords[0][1], bbox)
    for index in range(len(coords) - 1):
        if _segment_hits_bbox(coords[index], coords[index + 1], bbox):
            return True
    return False


def _simplify_line(coords, tolerance):
    """Douglas-Peucker. Tolerance is in degrees (0 disables simplification)."""
    if tolerance <= 0 or len(coords) < 3:
        return coords
    lat0 = math.radians(sum(point[1] for point in coords) / len(coords))
    sx = math.cos(lat0)

    def sq_dist(point, start, end):
        x, y = point[0] * sx, point[1]
        ax, ay = start[0] * sx, start[1]
        bx, by = end[0] * sx, end[1]
        dx, dy = bx - ax, by - ay
        if dx == 0 and dy == 0:
            return (x - ax) ** 2 + (y - ay) ** 2
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        px, py = ax + t * dx, ay + t * dy
        return (x - px) ** 2 + (y - py) ** 2

    keep = [False] * len(coords)
    keep[0] = keep[-1] = True
    stack = [(0, len(coords) - 1)]
    tolerance2 = tolerance * tolerance
    while stack:
        start, end = stack.pop()
        best = None
        best_distance = tolerance2
        for index in range(start + 1, end):
            distance = sq_dist(coords[index], coords[start], coords[end])
            if distance > best_distance:
                best, best_distance = index, distance
        if best is not None:
            keep[best] = True
            stack.append((start, best))
            stack.append((best, end))
    return [point for point, keep_point in zip(coords, keep, strict=False) if keep_point]


def _graph_geojson(graph, bbox, max_edges, priority_max, tolerance, include_nodes):
    """Viewport subgraph as GeoJSON; keeps the 50 MB graph out of the browser."""
    features = []
    truncated = False
    for edge in graph.get("edges", []):
        priority = edge.get("priority")
        if priority_max is not None and priority is not None and priority > priority_max:
            continue
        coords = edge.get("geometry") or []
        if len(coords) < 2:
            continue
        if bbox is not None and not _line_hits_bbox(coords, bbox):
            continue
        if len(features) >= max_edges:
            truncated = True
            break
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": edge.get("id"),
                    "way_id": edge.get("way_id"),
                    "name": edge.get("name"),
                    "highway": edge.get("highway"),
                    "priority": priority,
                    "width_m": edge.get("width_m"),
                    "lanes": edge.get("lanes"),
                    "oneway": edge.get("oneway"),
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": _simplify_line(coords, tolerance),
                },
            }
        )
    if include_nodes:
        # Узлы не входят в лимит max_edges: он про рёбра (контракт test_graph_viewport).
        for node in graph.get("nodes", []):
            lon, lat = node.get("lon"), node.get("lat")
            if lon is None or lat is None:
                continue
            if bbox is not None and not _point_in_bbox(lon, lat, bbox):
                continue
            features.append(
                {
                    "type": "Feature",
                    "properties": {"id": node.get("id"), "kind": "node"},
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                }
            )
    return {
        "type": "FeatureCollection",
        "features": features,
        "truncated": truncated,
        "bbox": bbox,
    }


def _input_from_excel(raw, filename="input.xlsx"):
    try:
        from shiftplan.services import excel as xlsx_io
    except ImportError:
        raise ApiError(422, "для Excel нужен openpyxl: pip install openpyxl") from None
    tmpdir = tempfile.mkdtemp(prefix="snegoplan_xlsx_")
    xlsx_path = os.path.join(tmpdir, filename or "input.xlsx")
    json_path = os.path.join(tmpdir, "input.json")
    try:
        with open(xlsx_path, "wb") as handle:
            handle.write(raw)
        xlsx_io.import_xlsx(xlsx_path, json_path)
        return _load_json_file(json_path)
    except Exception as error:
        raise ApiError(400, f"не удалось прочитать Excel: {error}") from None


def _hgs_binary_option(value):
    """Путь к HGS из тела запроса: только внутри репозитория, иначе 400.

    ``options.hgs`` приходит из недоверенного JSON, а ``resolve_hgs_binary``
    проверяет лишь ``isfile``, после чего путь уходит в ``subprocess.run``.
    Ограничение корнем проекта не даёт превратить ручку в запуск любого exe.
    """
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ApiError(400, "options.hgs должен быть строкой с путём")
    candidate = os.path.abspath(os.path.expanduser(value))
    if not _inside(PROJECT_ROOT, candidate):
        raise ApiError(
            400,
            "options.hgs должен указывать внутрь репозитория (например native/hgs/build/hgs)",
        )
    return candidate


def _plan_from_payload(payload, default_engine=DEFAULT_ENGINE):
    if not isinstance(payload, dict):
        raise ApiError(400, "тело запроса должно быть JSON-объектом")
    data = payload.get("input")
    if data is None and payload.get("input_xlsx_base64"):
        try:
            raw = base64.b64decode(payload["input_xlsx_base64"], validate=True)
        except (ValueError, TypeError):
            raise ApiError(400, "input_xlsx_base64: некорректный base64") from None
        data = _input_from_excel(raw, payload.get("filename") or "input.xlsx")
    if data is None and payload.get("input_path"):
        path = _safe_join(EXAMPLES_DIR, payload["input_path"])
        if not path or not os.path.isfile(path):
            raise ApiError(400, "input_path не найден в data/examples")
        if path.lower().endswith((".xlsx", ".xlsm")):
            with open(path, "rb") as handle:
                data = _input_from_excel(handle.read(), os.path.basename(path))
        else:
            data = _load_json_file(path)
    if not isinstance(data, dict):
        raise ApiError(400, "поле input должно быть объектом input.json")
    engine = payload.get("engine") or default_engine
    if engine not in ENGINES:
        raise ApiError(400, f"engine должен быть одним из {list(ENGINES)}")
    options = payload.get("options") or {}
    if not isinstance(options, dict):
        raise ApiError(400, "options должен быть объектом")
    hgs = _hgs_info()
    if engine == "hgs" and not hgs["available"]:
        raise ApiError(
            422,
            "HGS не собран. Соберите native/hgs (см. docs/algorithms/hgs.md) "
            "или используйте engine=swgi.",
            {"hgs": hgs},
        )
    hgs_path = _hgs_binary_option(options.get("hgs"))
    edge_policy = payload.get("edge_policy")
    if edge_policy is not None:
        if not isinstance(edge_policy, dict):
            raise ApiError(400, "edge_policy должен быть объектом")
        try:
            validate_policy(edge_policy)
        except PolicyError as error:
            raise ApiError(400, f"невалидная edge_policy: {error}") from None
        data.setdefault("meta", {})["edge_policy"] = edge_policy
    try:
        problem = Problem(data)
    except (KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"невалидный input.json: {e}") from None
    try:
        with PLAN_SEMAPHORE:
            plan = build_plan(
                problem,
                engine=engine,
                hgs_binary=hgs_path,
                hgs_time_limit_s=options.get("time_limit_s"),
                hgs_seed=options.get("seed"),
            )
    except HgsBinaryNotFoundError as e:
        raise ApiError(422, str(e), {"hgs": hgs}) from None
    except HgsError as e:
        raise ApiError(502, f"ошибка движка HGS: {e}") from None
    except (KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"ошибка расчёта: {e}") from None
    return {
        "ok": True,
        "engine": engine,
        "hgs": hgs,
        "metrics": plan["metrics"]["total"],
        "input_meta": data.get("meta") if isinstance(data.get("meta"), dict) else None,
        "plan": plan,
    }


def _adapt_city(payload):
    if not isinstance(payload, dict):
        raise ApiError(400, "тело запроса должно быть JSON-объектом")
    graph = payload.get("graph")
    scenario = payload.get("scenario")
    if not isinstance(graph, dict) or not isinstance(scenario, dict):
        raise ApiError(400, "нужны объекты graph и scenario")
    snow_cm = payload.get("snow_cm")
    try:
        adapter = _city_adapter()
        data, diagnostics = adapter.build_shiftplan_input(graph, scenario, snow_cm=snow_cm)
    except ValueError as e:
        raise ApiError(400, f"city_map: {e}") from None
    return {"ok": True, "input": data, "diagnostics": diagnostics}


def _contractors():
    path = os.path.join(DATA_DIR, "contractors.json")
    if not os.path.isfile(path):
        return []
    data = _load_json_file(path)
    items = data.get("contractors") if isinstance(data, dict) else data
    return items if isinstance(items, list) else []


def _build_demo_plan(payload):
    """Generate a district-scoped demo plan for the selected contractor."""
    if not isinstance(payload, dict):
        raise ApiError(400, "тело запроса должно быть JSON-объектом")
    contractor_id = payload.get("contractor_id")
    contractor = next((c for c in _contractors() if c.get("id") == contractor_id), None)
    if contractor is None:
        raise ApiError(404, f"подрядчик не найден: {contractor_id}")

    engine = payload.get("engine") or DEFAULT_ENGINE
    if engine not in ENGINES:
        raise ApiError(400, f"engine должен быть одним из {list(ENGINES)}")

    raw_policy = payload.get("edge_policy")
    if raw_policy is not None:
        if not isinstance(raw_policy, dict):
            raise ApiError(400, "edge_policy должен быть объектом")
        try:
            validate_policy(raw_policy)
        except PolicyError as error:
            raise ApiError(400, f"невалидная edge_policy: {error}") from None
    # Кандидат не влияет на план: активна только approved-политика.
    active_policy = raw_policy if is_active(raw_policy) else None
    policy_applied = active_policy is not None
    policy_version = active_policy.get("version") if active_policy else None

    raw_bbox = payload.get("bbox") or contractor.get("district")
    try:
        bbox = [float(value) for value in raw_bbox]
    except (TypeError, ValueError):
        raise ApiError(400, "bbox: ожидается minlon,minlat,maxlon,maxlat") from None
    if len(bbox) != 4 or not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
        raise ApiError(400, "bbox: нужно чтобы minlon<maxlon, minlat<maxlat")

    graph_path = os.path.join(MAPS_DIR, "graph_city_data.js")
    if not os.path.isfile(graph_path):
        raise ApiError(404, "файл графа не найден")
    graph = _load_graph_cached(graph_path)

    generator = _demo_generator()
    snow_cm = payload.get("snow_cm", 8)
    if isinstance(snow_cm, bool) or not isinstance(snow_cm, (int, float)):
        raise ApiError(400, "snow_cm: ожидается число (см)")
    snow_cm = max(0.0, min(60.0, float(snow_cm)))

    def count(name, default, minimum, maximum):
        raw = payload.get(name, contractor.get(name, default))
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise ApiError(400, f"{name}: ожидается целое число") from None
        if not minimum <= value <= maximum:
            raise ApiError(400, f"{name}: допустимо от {minimum} до {maximum}")
        return value

    plows = count("plows", 5, 1, 50)
    # T3.2: loaders=0 — невалидный запрос (HTTP 400), а не 422 из недр движка.
    loaders = count("loaders", 2, 1, 50)
    trucks = count("trucks", 4, 1, 200)
    ways_per_plow = count("ways_per_plow", 4, 1, 20)

    if engine == "hgs":
        hgs = _hgs_info()
        if not hgs["available"]:
            raise ApiError(
                422,
                "HGS не собран. Соберите native/hgs (см. docs/algorithms/hgs.md) "
                "или используйте engine=swgi.",
                {"hgs": hgs},
            )
        # W4: радиус-диск вокруг базы (растёт до набора улиц) вместо legacy-версии,
        # которая на полном ядре уходила в квадратичную симуляцию погрузки.
        from shiftplan.services.hgs_district import (
            HgsDistrictConfig,
            UnsupportedParameterError,
            build_district_demo,
        )

        try:
            config = HgsDistrictConfig(  # pyright: ignore[reportCallIssue]
                plows=plows,
                loaders=loaders,
                trucks=trucks,
                district=tuple(bbox),
                snow_cm=snow_cm,
                shift_start=payload.get("shift_start"),
                edge_policy=active_policy,
            )
            result = build_district_demo(graph, contractor, config=config, payload=payload)
            result["edge_policy_applied"] = policy_applied
            result["edge_policy_version"] = policy_version
            return result
        except UnsupportedParameterError as error:
            raise ApiError(400, str(error)) from None
        except ValueError as error:
            raise ApiError(422, f"HGS не смог построить план: {error}") from None

    try:
        plan = generator.build_plan(
            graph,
            plows,
            loaders,
            trucks,
            ways_per_plow,
            bbox=bbox,
            snow_cm=snow_cm,
            edge_policy=active_policy,
        )
        analytics = generator.build_analytics(
            generator.Router(graph, active_policy), plan["vehicles"]
        )
    except SystemExit as error:
        raise ApiError(422, str(error)) from None
    except (KeyError, ValueError) as error:
        raise ApiError(400, f"не удалось построить план: {error}") from None

    return {
        "ok": True,
        "engine": "swgi",
        "contractor": contractor,
        "bbox": bbox,
        "plan": plan,
        "analytics": analytics,
        "edge_policy_applied": policy_applied,
        "edge_policy_version": policy_version,
    }
