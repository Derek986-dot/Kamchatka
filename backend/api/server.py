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

sys.path.insert(0, os.path.join(BACKEND_DIR, "shiftplan"))

from shiftplan import __version__  # noqa: E402
from shiftplan.hgs_plows import (  # noqa: E402
    HgsBinaryNotFoundError, HgsError, resolve_hgs_binary)
from shiftplan.model import Problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402

API_VERSION = __version__
MAX_BODY = 64 * 1024 * 1024  # 64 MiB: достаточно для city input.json
PLAN_LOCK = threading.Lock()
ENGINES = ("swgi", "hgs")
DEFAULT_ENGINE = "swgi"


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
    os.makedirs(folder, exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "wb") as f:
        f.write(data)
    os.replace(temp, path)
    return data


def _safe_join(root, relative):
    """Абсолютный путь внутри root или None (защита от ../)."""
    relative = unquote(str(relative)).replace("\\", "/").lstrip("/")
    candidate = os.path.abspath(os.path.join(root, relative))
    root_abs = os.path.abspath(root)
    try:
        if os.path.commonpath([candidate, root_abs]) != root_abs:
            return None
    except ValueError:  # разные диски на Windows
        return None
    return candidate


def _load_json_file(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _plan_from_payload(payload):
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
    engine = payload.get("engine") or DEFAULT_ENGINE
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
    try:
        problem = Problem(data)
    except (KeyError, TypeError, ValueError) as e:
        raise ApiError(400, f"невалидный input.json: {e}") from None
    try:
        with PLAN_LOCK:
            plan = build_plan(
                problem,
                engine=engine,
                hgs_binary=options.get("hgs"),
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


class Handler(BaseHTTPRequestHandler):
    server_version = "SnegoplanAPI/" + API_VERSION

    # ---------------------------------------------------------------- helpers
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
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

    def _send_text(self, status, text, content_type="text/plain; charset=utf-8"):
        body = text.encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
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

    def _send_file(self, path):
        if not os.path.isfile(path):
            return self._send_text(404, "not found")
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
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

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
            adapter = _city_adapter()
            try:
                graph = adapter.load_city_graph(full)
            except ValueError as e:
                raise ApiError(400, f"карта не разобрана: {e}") from None
            if query.get("summary") == "1":
                return self._send_json(200, {
                    "ok": True, "name": name,
                    "nodes": len(graph.get("nodes", [])),
                    "edges": len(graph.get("edges", [])),
                    "meta": graph.get("meta", {}),
                })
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
            return self._send_json(200, _plan_from_payload(self._body()))
        if path == "/api/city/adapt":
            return self._send_json(200, _adapt_city(self._body()))
        raise ApiError(404, f"неизвестный POST-эндпоинт: {path}")

    # ---------------------------------------------------------------- routing
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = {}
        if parsed.query:
            for part in parsed.query.split("&"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    query[unquote(k)] = unquote(v)
        try:
            if path.startswith("/api/"):
                return self._api_get(path, query)
            if path in ("", "/"):
                return self._send_file(os.path.join(FRONTEND_DIR, "index.html"))
            if path.startswith("/data/"):
                full = _safe_join(DATA_DIR, path[len("/data/"):])
                return self._send_file(full) if full else self._send_text(404, "not found")
            full = _safe_join(FRONTEND_DIR, path)
            if full and os.path.isdir(full):
                full = os.path.join(full, "index.html")
            return self._send_file(full) if full else self._send_text(404, "not found")
        except ApiError as e:
            return self._send_json(e.status, {"ok": False,
                                              "error": {"message": e.message,
                                                        "details": e.details}})
        except Exception as e:  # pragma: no cover - последняя линия защиты
            traceback.print_exc()
            return self._send_json(500, {"ok": False,
                                         "error": {"message": "внутренняя ошибка",
                                                   "details": str(e)}})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if path.startswith("/api/"):
                return self._api_post(path)
            raise ApiError(404, f"неизвестный POST: {path}")
        except ApiError as e:
            return self._send_json(e.status, {"ok": False,
                                              "error": {"message": e.message,
                                                        "details": e.details}})
        except Exception as e:  # pragma: no cover
            traceback.print_exc()
            return self._send_json(500, {"ok": False,
                                         "error": {"message": "внутренняя ошибка",
                                                   "details": str(e)}})

    def log_message(self, fmt, *args):
        sys.stderr.write("[api] %s - %s\n" % (self.address_string(), fmt % args))


def make_server(host="127.0.0.1", port=8080, engine=DEFAULT_ENGINE):
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.default_engine = engine
    return httpd


def main(argv=None):
    ap = argparse.ArgumentParser(description="HTTP API + frontend Снегоплана")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--engine", choices=ENGINES, default=os.environ.get(
        "SHIFTPLAN_API_ENGINE", DEFAULT_ENGINE),
        help="движок по умолчанию для /api/plan (swgi работает без HGS)")
    args = ap.parse_args(argv)
    httpd = make_server(args.host, args.port, args.engine)
    print(f"Снегоплан API: http://{args.host}:{args.port}/  "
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
