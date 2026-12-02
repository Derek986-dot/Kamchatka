"""Минимальный HTTP API Снегоплана (только стандартная библиотека).

Зачем: связать статический фронтенд с реальным конвейером ``shiftplan`` без
Node/Flask/FastAPI. Сервер отдаёт ``frontend/`` и ``data/`` и предоставляет
JSON-ручки ``/api/*`` (см. ``docs/API.md``).

Запуск из корня проекта::

    python backend/api/server.py
    python backend/api/server.py --port 8080 --engine swgi

Движки:
- ``swgi`` — детерминированная эвристика, работает без внешних зависимостей
  (по умолчанию, чтобы продукт запускался «из коробки»);
- ``hgs`` — реальный C++ бинарник; если его нет, ручка вернёт 422 с
  инструкцией по сборке. Молчаливого отката на SWGI нет.
"""

import argparse
import base64
import importlib.util
import json
import math
import mimetypes
import os
import shutil
import sys
import tempfile
import threading
import traceback
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
MAPS_DIR = os.path.join(DATA_DIR, "maps")
EXAMPLES_DIR = os.path.join(DATA_DIR, "examples")
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
WEB_DIST_DIR = os.path.join(PROJECT_ROOT, "web", "dist")
TILES_DIR = os.path.join(DATA_DIR, "tiles")
TILE_URL = os.environ.get("SNEGOPLAN_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
TILE_USER_AGENT = "Snegoplan/0.1 (local pilot; Derek986-dot/Kamchatka)"
TILE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")  # PNG / JPEG / WebP
TILE_CACHE_MAX_PER_DIR = 5000

sys.path.insert(0, os.path.join(BACKEND_DIR, "shiftplan"))

import contextlib

from shiftplan import __version__  # noqa: E402
from shiftplan.console import configure_stdio  # noqa: E402
from shiftplan.domain.model import Problem  # noqa: E402
from shiftplan.engines.hgs_cpp import (  # noqa: E402
    HgsBinaryNotFoundError,
    HgsError,
    hgs_build_info,
    resolve_hgs_binary,
)
from shiftplan.plan import build_plan  # noqa: E402

API_VERSION = __version__
MAX_BODY = 64 * 1024 * 1024  # 64 MiB: достаточно для city input.json
# Полный городской граф (~57 МБ JSON) отдаётся только по явному ?full=1:
# без этого один запрос раздувал ответ и память сервера.
MAX_FULL_GRAPH_BYTES = 8 * 1024 * 1024
PLAN_LOCK = threading.Lock()
ENGINES = ("swgi", "hgs")
DEFAULT_ENGINE = "swgi"
# Локальные origin, которым разрешено читать ответы API (dev-сервер SPA, сам API).
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})


def _announce(text, ascii_text):
    """Напечатать приветствие, пережив консоль без кириллицы (cp1252/cp437).

    ``configure_stdio()`` обычно уже переводит поток в UTF-8; ASCII-дубль
    остаётся последней страховкой, если поток переконфигурировать нельзя.
    """
    try:
        print(text)
    except UnicodeEncodeError:
        print(ascii_text)


def _is_local_origin(origin):
    """True для http(s)://localhost:port и http(s)://127.0.0.1:port."""
    try:
        parsed = urlparse(origin)
    except (AttributeError, ValueError):
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    return parsed.hostname in LOCAL_HOSTS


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
    """Ленивая загрузка генератора демо-маршрутов из scripts/."""
    path = os.path.join(PROJECT_ROOT, "scripts", "make_demo_routes.py")
    spec = importlib.util.spec_from_file_location("snegoplan_demo_routes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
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
    request = urllib.request.Request(
        TILE_URL.format(z=z, x=x, y=y), headers={"User-Agent": TILE_USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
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
        import xlsx_io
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
            "HGS не собран. Соберите native/hgs (см. native/hgs/README.md) "
            "или используйте engine=swgi.",
            {"hgs": hgs},
        )
    hgs_path = _hgs_binary_option(options.get("hgs"))
    try:
        problem = Problem(data)
    except (KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"невалидный input.json: {e}") from None
    try:
        with PLAN_LOCK:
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


def _nearest_node(nodes, lon, lat):
    best = None
    best_distance = float("inf")
    cos_lat = math.cos(math.radians(lat))
    for node in nodes:
        dx = (node["lon"] - lon) * cos_lat
        dy = node["lat"] - lat
        distance = dx * dx + dy * dy
        if distance < best_distance:
            best_distance = distance
            best = node
    return best


def _hgs_district_plan(graph, bbox, snow_cm, plows, loaders, trucks, shift_start):
    """Run HGS on a real city-graph core around the selected district.

    The full 80k-edge graph is far too big for the optimizer's preprocessing,
    so HGS gets the real graph clipped to ~1.6 km around the district centre
    with a capped set of required priority-1 streets.
    """
    adapter = _city_adapter()
    west, south, east, north = bbox
    center_lon = (west + east) / 2.0
    center_lat = (south + north) / 2.0
    depot_node = _nearest_node(graph["nodes"], center_lon, center_lat)
    if depot_node is None:
        raise ApiError(422, "не нашёл узел базы в графе")

    radius = 0.015
    sub = None
    while radius <= 0.03:
        W, S, E, N = (
            depot_node["lon"] - radius,
            depot_node["lat"] - radius,
            depot_node["lon"] + radius,
            depot_node["lat"] + radius,
        )

        def inside(lon, lat):
            return W <= lon <= E and S <= lat <= N

        edges = [e for e in graph["edges"] if any(inside(lon, lat) for lon, lat in e["geometry"])]
        if len(edges) >= 400:
            node_ids = {e["u"] for e in edges} | {e["v"] for e in edges}
            nodes = [n for n in graph["nodes"] if str(n["id"]) in node_ids]
            sub = {
                "meta": dict(graph.get("meta") or {}, bbox=[W, S, E, N]),
                "nodes": nodes,
                "edges": edges,
            }
            break
        radius += 0.005
    if sub is None:
        raise ApiError(422, "вокруг базы слишком мало дорог для HGS")

    edge_name = {e["id"]: e.get("name") for e in sub["edges"]}
    candidates = [e for e in sub["edges"] if e.get("name") and e.get("priority") == 1]
    candidates.sort(key=lambda item: item.get("length_m", 0.0), reverse=True)
    required = [e["id"] for e in candidates[:450]]
    if len(required) < 50:
        extra = [
            e
            for e in sub["edges"]
            if e.get("name") and e.get("priority", 9) <= 2 and e["id"] not in set(required)
        ]
        extra.sort(key=lambda item: item.get("length_m", 0.0), reverse=True)
        required.extend(e["id"] for e in extra[: 450 - len(required)])

    depot = str(depot_node["id"])

    # One shared dump on the periphery of the core, not at the base.
    adjacency = {}
    for edge in sub["edges"]:
        adjacency.setdefault(str(edge["u"]), set()).add(str(edge["v"]))
        adjacency.setdefault(str(edge["v"]), set()).add(str(edge["u"]))
    seen = {depot}
    queue = [depot]
    while queue:
        current = queue.pop()
        for neighbour in adjacency.get(current, ()):
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    by_id = {str(node["id"]): node for node in sub["nodes"]}
    reachable = [by_id[node_id] for node_id in seen if node_id in by_id]
    center_lat = math.radians(depot_node["lat"])

    def distance_from_depot(node):
        dx = (node["lon"] - depot_node["lon"]) * math.cos(center_lat)
        dy = node["lat"] - depot_node["lat"]
        return dx * dx + dy * dy

    candidates_dump = [node for node in reachable if str(node["id"]) != depot] or [depot_node]
    dump_node = max(candidates_dump, key=distance_from_depot)
    dump_id = str(dump_node["id"])

    scale_start = shift_start or "2026-11-24T08:00"
    if "T" in scale_start and "+" not in scale_start and not scale_start.endswith("Z"):
        scale_start = scale_start + ":00+12:00"
    elif scale_start.count(":") == 2 and "+" not in scale_start and not scale_start.endswith("Z"):
        scale_start = scale_start + "+12:00"

    def plow(index):
        return {
            "id": "П-0%d" % index,
            "blade_width_m": 3.0,
            "width_m": 2.6,
            "v_work_kmh": 15.0,
            "v_empty_kmh": 60.0,
            "snow_ref_cm": 4.0,
            "start_node": depot,
            "end_node": depot,
            "shift_start_s": 0.0,
            "shift_end_s": 28800.0,
        }

    def loader(index):
        return {
            "id": "Погр-%d" % index,
            "bucket_m3": 2.0,
            "cycle_s": 60.0,
            "width_m": 2.0,
            "v_empty_kmh": 40.0,
            "base_node": depot,
            "shift_start_s": 0.0,
            "shift_end_s": 28800.0,
        }

    def truck(index):
        return {
            "id": "С-%d" % index,
            "capacity_m3": 10.0,
            "width_m": 2.5,
            "v_empty_kmh": 40.0,
            "start_node": depot,
            "shift_start_s": 0.0,
            "shift_end_s": 28800.0,
        }

    scenario = {
        "meta": {
            "name": "HGS district core",
            "zone": "Petropavlovsk-Kamchatsky",
            "tz": "Asia/Kamchatka",
            "scale_start_utc": scale_start,
            "clearance_m": 0.5,
            "priority_weights": {"1": 10.0, "2": 3.0, "3": 1.0},
            "snow_cm": float(snow_cm),
        },
        "vehicles": {
            "plows": [plow(i) for i in range(1, plows + 1)],
            "loaders": [loader(i) for i in range(1, loaders + 1)],
            "trucks": [truck(i) for i in range(1, trucks + 1)],
        },
        "dump": {"node": dump_id, "name": "Снегополигон (общий, за городом)", "unload_s": 300.0},
        "load_points": [{"node": depot, "name": "База"}],
        "traffic_lights": [],
        "required": {"edges": required},
    }
    try:
        data, diagnostics = adapter.build_shiftplan_input(sub, scenario, snow_cm=snow_cm)
        with PLAN_LOCK:
            plan = build_plan(
                Problem(data),
                engine="hgs",
                hgs_time_limit_s=6,
                hgs_seed=1,
            )
    except (KeyError, TypeError, ValueError) as error:
        raise ApiError(422, f"HGS не смог построить план: {error}") from None

    for vehicle in plan.get("vehicles", []):
        for segment in vehicle.get("timeline", []):
            if not segment.get("street") and segment.get("edge_id"):
                segment["street"] = edge_name.get(segment["edge_id"])
    passes = [
        s.get("pass")
        for v in plan.get("vehicles", [])
        for s in v.get("timeline", [])
        if s.get("kind") == "work" and isinstance(s.get("pass"), (int, float))
    ]
    if passes and min(passes) >= 1:
        for vehicle in plan.get("vehicles", []):
            for segment in vehicle.get("timeline", []):
                if isinstance(segment.get("pass"), (int, float)):
                    segment["pass"] = segment["pass"] - 1
    dump_lon, dump_lat = dump_node["lon"], dump_node["lat"]
    half = 0.00055
    polygon = [
        [round(dump_lon - half, 7), round(dump_lat - half, 7)],
        [round(dump_lon + half, 7), round(dump_lat - half, 7)],
        [round(dump_lon + half, 7), round(dump_lat + half, 7)],
        [round(dump_lon - half, 7), round(dump_lat + half, 7)],
        [round(dump_lon - half, 7), round(dump_lat - half, 7)],
    ]
    plan["dump"] = {
        "node": int(dump_id) if dump_id.isdigit() else dump_id,
        "name": "Снегополигон (общий, за городом)",
        "lon": round(dump_lon, 7),
        "lat": round(dump_lat, 7),
        "polygon": polygon,
    }
    plan["depot"] = {
        "node": int(depot) if depot.isdigit() else depot,
        "name": "База",
        "lon": round(depot_node["lon"], 7),
        "lat": round(depot_node["lat"], 7),
    }
    plan["load_points"] = [plan["depot"]]

    plan.setdefault("meta", {})
    plan["meta"]["engine"] = "hgs"
    plan["meta"]["snow_cm"] = float(snow_cm)
    normalized_passes = [
        s.get("pass")
        for v in plan.get("vehicles", [])
        for s in v.get("timeline", [])
        if s.get("kind") == "work" and isinstance(s.get("pass"), (int, float))
    ]
    if normalized_passes:
        plan["meta"]["passes"] = int(max(normalized_passes)) + 1
    plan["meta"]["hgs_note"] = (
        "HGS на реальном городском графе: ядро ~%.1f км вокруг базы, %d улиц-рёбер, общий полигон на краю ядра."
        % (radius * 111.0, len(required))
    )
    return plan, diagnostics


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
    loaders = count("loaders", 2, 0, 50)
    trucks = count("trucks", 4, 1, 200)
    ways_per_plow = count("ways_per_plow", 4, 1, 20)

    if engine == "hgs":
        hgs = _hgs_info()
        if not hgs["available"]:
            raise ApiError(
                422,
                "HGS не собран. Соберите native/hgs (см. native/hgs/README.md) "
                "или используйте engine=swgi.",
                {"hgs": hgs},
            )
        plan, diagnostics = _hgs_district_plan(
            graph,
            bbox,
            snow_cm,
            plows,
            loaders,
            trucks,
            payload.get("shift_start"),
        )
        return {
            "ok": True,
            "engine": "hgs",
            "contractor": contractor,
            "bbox": bbox,
            "plan": plan,
            "analytics": {"vehicles": [], "gps": [], "deviations": []},
            "diagnostics": diagnostics,
        }

    try:
        plan = generator.build_plan(
            graph,
            plows,
            loaders,
            trucks,
            ways_per_plow,
            bbox=bbox,
            snow_cm=snow_cm,
        )
        analytics = generator.build_analytics(generator.Router(graph), plan["vehicles"])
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
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "SnegoplanAPI/" + API_VERSION

    # ---------------------------------------------------------------- helpers
    def _cors(self):
        """CORS только для локальных origin (dev-сервер SPA), не для всех.

        ``Access-Control-Allow-Origin: *`` отдавался на все ответы, поэтому
        любой открытый сайт мог читать ``/api/*`` и ``/data/*`` пользователя.
        """
        origin = self.headers.get("Origin")
        if origin and _is_local_origin(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, status, text, content_type="text/plain; charset=utf-8", head_only=False):
        body = text.encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _send_bytes(self, status, body, content_type, cache_control="public, max-age=86400"):
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, head_only=False):
        if not os.path.isfile(path):
            return self._send_text(404, "not found", head_only=head_only)
        ext = os.path.splitext(path)[1].lower()
        explicit = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".csv": "text/csv; charset=utf-8",
            ".md": "text/markdown; charset=utf-8",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }
        ctype = explicit.get(ext) or (mimetypes.guess_type(path)[0] or "application/octet-stream")
        if ctype.startswith("text/") and "charset=" not in ctype:
            ctype += "; charset=utf-8"
        size = os.path.getsize(path)
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if head_only:
            return
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def _method_not_allowed(self, allow, head_only=False):
        self._discard_body()
        body = json.dumps(
            {
                "ok": False,
                "error": {"message": "метод не поддерживается", "details": {"allow": allow}},
            },
            ensure_ascii=False,
        ).encode("utf-8")
        self.send_response(405)
        self._cors()
        self.send_header("Allow", allow)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ApiError(400, "неверный Content-Length") from None
        if length <= 0:
            raise ApiError(400, "пустое тело запроса")
        if length > MAX_BODY:
            raise ApiError(413, f"тело больше {MAX_BODY // (1024 * 1024)} MiB")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ApiError(400, f"тело не JSON: {e}") from None

    def _discard_body(self):
        """Дочитать тело запроса, чтобы при закрытии сокета не ушёл RST."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if length <= 0:
            return
        with contextlib.suppress(OSError):
            self.rfile.read(min(length, MAX_BODY))

    def _check_write_request(self):
        """Отсечь кросс-доменные POST: они иначе проходят без preflight.

        Браузер всегда присылает ``Origin`` на POST. Чужой origin -> 403,
        локальный (или его отсутствие, т.е. не браузер) -> нужен JSON.
        """
        origin = self.headers.get("Origin")
        if origin is None:
            return
        if not _is_local_origin(origin):
            self._discard_body()
            raise ApiError(403, "запрос с чужого Origin запрещён")
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            self._discard_body()
            raise ApiError(415, "Content-Type должен быть application/json")

    def _respond_safely(self, status, payload):
        """Отправить ответ, пережив уже закрытое клиентом соединение."""
        try:
            self._send_json(status, payload)
        except (ConnectionError, TimeoutError):
            return

    # -------------------------------------------------------------------- API
    def _api_get(self, path, query):
        if path == "/api/health":
            return self._send_json(
                200,
                {
                    "status": "ok",
                    "api_version": API_VERSION,
                    "default_engine": self.server.default_engine,
                    "engines": list(ENGINES),
                    "hgs": _hgs_info(),
                    "max_body_mb": MAX_BODY // (1024 * 1024),
                },
            )
        if path == "/api/contractors":
            return self._send_json(200, {"ok": True, "contractors": _contractors()})
        if path == "/api/plans/demo":
            plan_path = os.path.join(EXAMPLES_DIR, "demo_plan_city.json")
            if os.path.isfile(plan_path):
                return self._send_json(
                    200, {"ok": True, "name": "city", "plan": _load_json_file(plan_path)}
                )
            raise ApiError(404, "демо-план не найден: data/examples/demo_plan_city.json")
        if path == "/api/analytics/demo":
            gps_path = os.path.join(EXAMPLES_DIR, "demo_gps_city.json")
            if not os.path.isfile(gps_path):
                raise ApiError(404, "демо-GPS не найден: data/examples/demo_gps_city.json")
            return self._send_json(200, {"ok": True, "demo": _load_json_file(gps_path)})
        if path.startswith("/api/tiles/"):
            parts = path[len("/api/tiles/") :].split("/")
            if len(parts) != 3 or not parts[2].endswith(".png"):
                raise ApiError(404, f"неверный путь тайла: {path}")
            try:
                z = int(parts[0])
                x = int(parts[1])
                y = int(parts[2][:-4])
            except ValueError:
                raise ApiError(400, "номер тайла должен быть числом") from None
            return self._send_bytes(200, _tile_bytes(z, x, y), "image/png")
        if path == "/api/maps":
            items = []
            if os.path.isdir(MAPS_DIR):
                for name in sorted(os.listdir(MAPS_DIR)):
                    full = os.path.join(MAPS_DIR, name)
                    if not os.path.isfile(full):
                        continue
                    if not name.lower().endswith((".js", ".json")):
                        continue
                    if name.startswith("signals_"):
                        kind = "signals-js"
                    elif name.lower().endswith(".js"):
                        kind = "graph-js"
                    else:
                        kind = "json"
                    items.append(
                        {
                            "name": name,
                            "kind": kind,
                            "size_bytes": os.path.getsize(full),
                        }
                    )
            return self._send_json(200, {"ok": True, "maps": items})
        if path.startswith("/api/maps/"):
            name = unquote(path[len("/api/maps/") :])
            full = _safe_join(MAPS_DIR, name)
            if not full or not os.path.isfile(full):
                raise ApiError(404, f"карта не найдена: {name}")
            try:
                graph = _load_graph_cached(full)
            except ValueError as e:
                raise ApiError(400, f"карта не загружается: {e}") from None
            if query.get("summary") == "1":
                return self._send_json(
                    200,
                    {
                        "ok": True,
                        "name": name,
                        "nodes": len(graph.get("nodes", [])),
                        "edges": len(graph.get("edges", [])),
                        "meta": graph.get("meta", {}),
                    },
                )
            if "bbox" in query or query.get("format") == "geojson":
                if query.get("bbox"):
                    bbox = _parse_bbox(query["bbox"])
                else:
                    meta_bbox = graph.get("meta", {}).get("bbox")
                    bbox = [float(value) for value in meta_bbox] if meta_bbox else None
                max_edges = _parse_int(query, "max_edges", 12000, 1, 200000)
                priority_max = _parse_int(query, "priority_max", 3, 1, 3)
                raw_tolerance = query.get("simplify")
                try:
                    tolerance = float(raw_tolerance) if raw_tolerance else 0.00001
                except ValueError:
                    raise ApiError(400, "simplify: ожидается число") from None
                return self._send_json(
                    200,
                    _graph_geojson(
                        graph,
                        bbox=bbox,
                        max_edges=max_edges,
                        priority_max=priority_max,
                        tolerance=max(0.0, tolerance),
                        include_nodes=query.get("nodes") == "1",
                    ),
                )
            if query.get("full") == "1":
                return self._send_json(200, {"ok": True, "name": name, "graph": graph})
            if os.path.getsize(full) > MAX_FULL_GRAPH_BYTES:
                raise ApiError(
                    413,
                    "граф больше %d МБ: используйте format=geojson&bbox=... "
                    "или ?summary=1 (полный граф — только явный ?full=1)"
                    % (MAX_FULL_GRAPH_BYTES // (1024 * 1024)),
                )
            return self._send_json(200, {"ok": True, "name": name, "graph": graph})
        if path == "/api/examples":
            items = []
            if os.path.isdir(EXAMPLES_DIR):
                for name in sorted(os.listdir(EXAMPLES_DIR)):
                    full = os.path.join(EXAMPLES_DIR, name)
                    if os.path.isfile(full):
                        items.append({"name": name, "size_bytes": os.path.getsize(full)})
            return self._send_json(200, {"ok": True, "examples": items})
        if path.startswith("/api/examples/"):
            name = unquote(path[len("/api/examples/") :])
            full = _safe_join(EXAMPLES_DIR, name)
            if not full or not os.path.isfile(full):
                raise ApiError(404, f"пример не найден: {name}")
            if full.lower().endswith(".json"):
                return self._send_json(
                    200, {"ok": True, "name": name, "data": _load_json_file(full)}
                )
            return self._send_file(full)
        raise ApiError(404, f"неизвестный GET-эндпоинт: {path}")

    def _api_post(self, path):
        if path == "/api/plan":
            return self._send_json(
                200,
                _plan_from_payload(
                    self._body(), getattr(self.server, "default_engine", DEFAULT_ENGINE)
                ),
            )
        if path == "/api/city/adapt":
            return self._send_json(200, _adapt_city(self._body()))
        if path == "/api/plans/build":
            return self._send_json(200, _build_demo_plan(self._body()))
        raise ApiError(404, f"неизвестный POST-эндпоинт: {path}")

    # ---------------------------------------------------------------- routing
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _query(self):
        parsed = urlparse(self.path)
        query = {}
        if parsed.query:
            for part in parsed.query.split("&"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    query[unquote(k)] = unquote(v)
        return unquote(parsed.path), query

    def _static_path(self, path):
        """Файл статики для GET/HEAD (frontend, data, index.html по умолчанию)."""
        if path in ("", "/"):
            index = os.path.join(WEB_DIST_DIR, "index.html")
            return index if os.path.isfile(index) else os.path.join(FRONTEND_DIR, "index.html")
        if path.startswith("/data/"):
            return _safe_join(DATA_DIR, path[len("/data/") :])
        dist_file = _safe_join(WEB_DIST_DIR, path.lstrip("/"))
        if dist_file and os.path.isfile(dist_file):
            return dist_file
        full = _safe_join(FRONTEND_DIR, path)
        if full and os.path.isdir(full):
            full = os.path.join(full, "index.html")
        return full

    def _dispatch(self, handler):
        """Общая обвязка: ApiError -> JSON, обрыв соединения -> тишина."""
        try:
            return handler()
        except ApiError as e:
            return self._respond_safely(
                e.status, {"ok": False, "error": {"message": e.message, "details": e.details}}
            )
        except (ConnectionError, TimeoutError):
            # Клиент закрыл сокет посреди ответа (перезагрузка вкладки):
            # отвечать некому, и попытка отправить 500 рождала каскад трейсбеков.
            return
        except Exception as e:  # pragma: no cover - последняя линия защиты
            traceback.print_exc()
            return self._respond_safely(
                500, {"ok": False, "error": {"message": "внутренняя ошибка", "details": str(e)}}
            )

    def do_GET(self):
        def handler():
            path, query = self._query()
            if path.startswith("/api/"):
                return self._api_get(path, query)
            full = self._static_path(path)
            return self._send_file(full) if full else self._send_text(404, "not found")

        return self._dispatch(handler)

    def do_HEAD(self):
        def handler():
            path, _query = self._query()
            if path.startswith("/api/"):
                return self._method_not_allowed("GET, POST, OPTIONS", head_only=True)
            full = self._static_path(path)
            return (
                self._send_file(full, head_only=True)
                if full
                else self._send_text(404, "not found", head_only=True)
            )

        return self._dispatch(handler)

    def do_POST(self):
        def handler():
            path, _query = self._query()
            self._check_write_request()
            if path.startswith("/api/"):
                return self._api_post(path)
            raise ApiError(404, f"неизвестный POST: {path}")

        return self._dispatch(handler)

    def do_PUT(self):
        return self._dispatch(lambda: self._method_not_allowed("GET, POST, OPTIONS"))

    do_PATCH = do_PUT
    do_DELETE = do_PUT

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[api] {self.address_string()} - {fmt % args}\n")


def make_server(host="127.0.0.1", port=8080, engine=DEFAULT_ENGINE):
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.default_engine = engine
    return httpd


def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(description="HTTP API + frontend Снегоплана")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument(
        "--engine",
        choices=ENGINES,
        default=os.environ.get("SHIFTPLAN_API_ENGINE", DEFAULT_ENGINE),
        help="движок по умолчанию для /api/plan (swgi работает без HGS)",
    )
    args = ap.parse_args(argv)
    httpd = make_server(args.host, args.port, args.engine)
    _announce(
        f"Снегоплан API: http://{args.host}:{args.port}/  "
        f"(engine={args.engine}, hgs={'yes' if _hgs_info()['available'] else 'no'})",
        f"Snegoplan API: http://{args.host}:{args.port}/  "
        f"(engine={args.engine}, hgs={'yes' if _hgs_info()['available'] else 'no'})",
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
