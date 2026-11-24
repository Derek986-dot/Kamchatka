# -*- coding: utf-8 -*-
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
import importlib.util
import json
import math
import mimetypes
import os
import shutil
import sys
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
TILES_DIR = os.path.join(DATA_DIR, "tiles")
TILE_URL = os.environ.get("SNEGOPLAN_TILE_URL",
                          "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
TILE_USER_AGENT = "Snegoplan/0.1 (local pilot; Derek986-dot/Kamchatka)"
TILE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"RIFF")  # PNG / JPEG / WebP
TILE_CACHE_MAX_PER_DIR = 5000

sys.path.insert(0, os.path.join(BACKEND_DIR, "shiftplan"))

from shiftplan import __version__  # noqa: E402
from shiftplan.console import configure_stdio  # noqa: E402
from shiftplan.hgs_plows import (  # noqa: E402
    HgsBinaryNotFoundError, HgsError, resolve_hgs_binary)
from shiftplan.model import Problem  # noqa: E402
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
    """Ленивая загрузка канонического backend/city_map.py по пути."""
    path = os.path.join(BACKEND_DIR, "city_map.py")
    spec = importlib.util.spec_from_file_location("kamchatka_city_map", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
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
        return {"available": True, "path": path}
    except HgsBinaryNotFoundError:
        return {"available": False, "path": None}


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
        TILE_URL.format(z=z, x=x, y=y),
        headers={"User-Agent": TILE_USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = response.read()
    except (urllib.error.URLError, TimeoutError) as e:
        raise ApiError(502, "тайл-сервер недоступен: %s" % e) from None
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
    for pi, qi in zip(p, q):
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
    return [point for point, keep_point in zip(coords, keep) if keep_point]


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
        features.append({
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
        })
    if include_nodes:
        # Узлы не входят в лимит max_edges: он про рёбра (контракт test_graph_viewport).
        for node in graph.get("nodes", []):
            lon, lat = node.get("lon"), node.get("lat")
            if lon is None or lat is None:
                continue
            if bbox is not None and not _point_in_bbox(lon, lat, bbox):
                continue
            features.append({
                "type": "Feature",
                "properties": {"id": node.get("id"), "kind": "node"},
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
            })
    return {
        "type": "FeatureCollection",
        "features": features,
        "truncated": truncated,
        "bbox": bbox,
    }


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
            400, "options.hgs должен указывать внутрь репозитория "
                 "(например backend/hgs/core/build/hgs)")
    return candidate


def _plan_from_payload(payload, default_engine=DEFAULT_ENGINE):
    if not isinstance(payload, dict):
        raise ApiError(400, "тело запроса должно быть JSON-объектом")
    data = payload.get("input")
    if data is None and payload.get("input_path"):
        path = _safe_join(EXAMPLES_DIR, payload["input_path"])
        if not path or not os.path.isfile(path):
            raise ApiError(400, "input_path не найден в data/examples")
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
            "HGS не собран. Соберите backend/hgs/core (см. backend/hgs/core/README.md) "
            "или используйте engine=swgi.",
            {"hgs": hgs})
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
        data, diagnostics = adapter.build_shiftplan_input(
            graph, scenario, snow_cm=snow_cm)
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

    raw_bbox = payload.get("bbox") or contractor.get("district")
    try:
        bbox = [float(value) for value in raw_bbox]
    except (TypeError, ValueError):
        raise ApiError(400, "bbox: ожидается minlon,minlat,maxlon,maxlat") from None
    if len(bbox) != 4 or not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
        raise ApiError(400, "bbox: нужен порядок minlon<maxlon, minlat<maxlat")

    graph_path = os.path.join(MAPS_DIR, "graph_city_data.js")
    if not os.path.isfile(graph_path):
        raise ApiError(404, "граф города не найден")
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

    def _send_text(self, status, text, content_type="text/plain; charset=utf-8",
                   head_only=False):
        body = text.encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _send_bytes(self, status, body, content_type,
                    cache_control="public, max-age=86400"):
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
        ctype = explicit.get(ext) or (mimetypes.guess_type(path)[0]
                                     or "application/octet-stream")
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
        body = json.dumps(
            {"ok": False,
             "error": {"message": "метод не поддерживается",
                       "details": {"allow": allow}}},
            ensure_ascii=False).encode("utf-8")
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

    def _check_write_request(self):
        """Отсечь кросс-доменные POST: они иначе проходят без preflight.

        Браузер всегда присылает ``Origin`` на POST. Чужой origin -> 403,
        локальный (или его отсутствие, т.е. не браузер) -> нужен JSON.
        """
        origin = self.headers.get("Origin")
        if origin is None:
            return
        if not _is_local_origin(origin):
            raise ApiError(403, "запрос с чужого Origin запрещён")
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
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
            return self._send_json(200, {
                "status": "ok",
                "api_version": API_VERSION,
                "default_engine": self.server.default_engine,
                "engines": list(ENGINES),
                "hgs": _hgs_info(),
                "max_body_mb": MAX_BODY // (1024 * 1024),
            })
        if path == "/api/contractors":
            return self._send_json(200, {"ok": True, "contractors": _contractors()})
        if path == "/api/plans/demo":
            plan_path = os.path.join(EXAMPLES_DIR, "demo_plan_city.json")
            if os.path.isfile(plan_path):
                return self._send_json(200, {"ok": True, "name": "city",
                                             "plan": _load_json_file(plan_path)})
            raise ApiError(404, "демо-план не найден: data/examples/demo_plan_city.json")
        if path == "/api/analytics/demo":
            gps_path = os.path.join(EXAMPLES_DIR, "demo_gps_city.json")
            if not os.path.isfile(gps_path):
                raise ApiError(404, "демо-GPS не найден: data/examples/demo_gps_city.json")
            return self._send_json(200, {"ok": True,
                                         "demo": _load_json_file(gps_path)})
        if path.startswith("/api/tiles/"):
            parts = path[len("/api/tiles/"):].split("/")
            if len(parts) != 3 or not parts[2].endswith(".png"):
                raise ApiError(404, "неверный путь тайла: %s" % path)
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
                    items.append({
                        "name": name,
                        "kind": kind,
                        "size_bytes": os.path.getsize(full),
                    })
            return self._send_json(200, {"ok": True, "maps": items})
        if path.startswith("/api/maps/"):
            name = unquote(path[len("/api/maps/"):])
            full = _safe_join(MAPS_DIR, name)
            if not full or not os.path.isfile(full):
                raise ApiError(404, f"карта не найдена: {name}")
            try:
                graph = _load_graph_cached(full)
            except ValueError as e:
                raise ApiError(400, f"карта не загружается: {e}") from None
            if query.get("summary") == "1":
                return self._send_json(200, {
                    "ok": True, "name": name,
                    "nodes": len(graph.get("nodes", [])),
                    "edges": len(graph.get("edges", [])),
                    "meta": graph.get("meta", {}),
                })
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
                return self._send_json(200, _graph_geojson(
                    graph,
                    bbox=bbox,
                    max_edges=max_edges,
                    priority_max=priority_max,
                    tolerance=max(0.0, tolerance),
                    include_nodes=query.get("nodes") == "1",
                ))
            if query.get("full") == "1":
                return self._send_json(200, {"ok": True, "name": name,
                                             "graph": graph})
            if os.path.getsize(full) > MAX_FULL_GRAPH_BYTES:
                raise ApiError(
                    413,
                    "граф больше %d МБ: используйте format=geojson&bbox=... "
                    "или ?summary=1 (полный граф — только явный ?full=1)"
                    % (MAX_FULL_GRAPH_BYTES // (1024 * 1024)))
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
            name = unquote(path[len("/api/examples/"):])
            full = _safe_join(EXAMPLES_DIR, name)
            if not full or not os.path.isfile(full):
                raise ApiError(404, f"пример не найден: {name}")
            if full.lower().endswith(".json"):
                return self._send_json(200, {"ok": True, "name": name,
                                             "data": _load_json_file(full)})
            return self._send_file(full)
        raise ApiError(404, f"неизвестный GET-эндпоинт: {path}")

    def _api_post(self, path):
        if path == "/api/plan":
            return self._send_json(200, _plan_from_payload(
                self._body(), getattr(self.server, "default_engine", DEFAULT_ENGINE)))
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
        """Путь статики для GET/HEAD (frontend, data, index.html по умолчанию)."""
        if path in ("", "/"):
            return os.path.join(FRONTEND_DIR, "index.html")
        if path.startswith("/data/"):
            return _safe_join(DATA_DIR, path[len("/data/"):])
        full = _safe_join(FRONTEND_DIR, path)
        if full and os.path.isdir(full):
            full = os.path.join(full, "index.html")
        return full

    def _dispatch(self, handler):
        """Общая обвязка: ApiError -> JSON, обрыв соединения -> тишина."""
        try:
            return handler()
        except ApiError as e:
            return self._respond_safely(e.status, {
                "ok": False,
                "error": {"message": e.message, "details": e.details}})
        except (ConnectionError, TimeoutError):
            # Клиент закрыл сокет посреди ответа (перезагрузка вкладки):
            # отвечать некому, и попытка отправить 500 рождала каскад трейсбеков.
            return
        except Exception as e:  # pragma: no cover - последняя линия защиты
            traceback.print_exc()
            return self._respond_safely(500, {
                "ok": False,
                "error": {"message": "внутренняя ошибка", "details": str(e)}})

    def do_GET(self):
        def handler():
            path, query = self._query()
            if path.startswith("/api/"):
                return self._api_get(path, query)
            full = self._static_path(path)
            return (self._send_file(full) if full
                    else self._send_text(404, "not found"))
        return self._dispatch(handler)

    def do_HEAD(self):
        def handler():
            path, _query = self._query()
            if path.startswith("/api/"):
                return self._method_not_allowed("GET, POST, OPTIONS",
                                                head_only=True)
            full = self._static_path(path)
            return (self._send_file(full, head_only=True) if full
                    else self._send_text(404, "not found", head_only=True))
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
        sys.stderr.write("[api] %s - %s\n" % (self.address_string(), fmt % args))


def make_server(host="127.0.0.1", port=8080, engine=DEFAULT_ENGINE):
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.default_engine = engine
    return httpd


def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(description="HTTP API + frontend Снегоплана")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--engine", choices=ENGINES, default=os.environ.get(
        "SHIFTPLAN_API_ENGINE", DEFAULT_ENGINE),
        help="движок по умолчанию для /api/plan (swgi работает без HGS)")
    args = ap.parse_args(argv)
    httpd = make_server(args.host, args.port, args.engine)
    _announce(
        f"Снегоплан API: http://{args.host}:{args.port}/  "
        f"(engine={args.engine}, hgs={'yes' if _hgs_info()['available'] else 'no'})",
        f"Snegoplan API: http://{args.host}:{args.port}/  "
        f"(engine={args.engine}, hgs={'yes' if _hgs_info()['available'] else 'no'})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
