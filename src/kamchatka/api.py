"""Minimal local HTTP API and browser MVP over the open-route solver.

The module is deliberately standard-library only: it wraps
:func:`kamchatka.exact.solve_open_route` in a small JSON surface, serves the
single-page client from ``src/kamchatka/web`` and hands the road geometry built
from the same :class:`~kamchatka.graph.RoadGraph` to that page. It does not
change the algorithm, does not persist runs and never parses the map twice.

Run it with ``python -m kamchatka.api``; the map snapshot is loaded exactly
once at start-up and every request builds a fresh immutable
:class:`~kamchatka.scenario.Scenario` for the chosen profile, because the
solver requires both vehicle speeds to be present.
"""

from __future__ import annotations

import argparse
import contextlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

from .errors import (
    InconclusiveSearchError,
    InvalidSolverInputError,
    StateLimitExceeded,
    UnknownWayError,
)
from .exact import SolutionStep, SolveLimits, SolveStatus, solve_open_route
from .graph import RoadGraph, load_graph
from .model import VertexRef

_DEFAULT_HOST: Final = "127.0.0.1"
_DEFAULT_PORT: Final = 8000
DEFAULT_MAP_PATH: Final = (
    Path(__file__).resolve().parents[2] / "data" / "input" / "khabarovsk.geojson"
)
_JSON_CONTENT_TYPE: Final = "application/json; charset=utf-8"
_WEB_DIR: Final = Path(__file__).resolve().parent / "web"
_STATIC_ROUTES: Final = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/static/app.css": ("app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
}

__all__ = [
    "DEFAULT_MAP_PATH",
    "DEMO_PROFILES",
    "ApiError",
    "ApiServer",
    "HttpResponse",
    "Profile",
    "RouteService",
    "create_server",
    "main",
]


@dataclass(frozen=True, slots=True)
class Profile:
    """One server-defined vehicle: identity plus both static speeds."""

    id: str
    name: str
    service_speed_kmh: float
    transit_speed_kmh: float

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "service_speed_kmh": self.service_speed_kmh,
            "transit_speed_kmh": self.transit_speed_kmh,
        }


DEMO_PROFILES: Final = (
    Profile("snowplow", "Снегоуборщик", service_speed_kmh=18.0, transit_speed_kmh=36.0),
    Profile("rapid", "Быстрый обход", service_speed_kmh=24.0, transit_speed_kmh=50.0),
)


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """A fully materialised response: raw bytes plus the content type."""

    status: int
    body: bytes
    content_type: str


class ApiError(Exception):
    """A request failure that maps onto one JSON error payload."""

    def __init__(self, code: str, message: str, *, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status

    def as_payload(self) -> dict[str, object]:
        return {"error": {"code": self.code, "message": self.message}}


def _parse_json(body: bytes) -> object:
    """Decode a request body, reporting malformed input as a clear error."""
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ApiError("invalid_json", f"malformed JSON body: {error}") from error


def _internal_error_payload() -> dict[str, object]:
    """A fresh generic error body, so callers cannot corrupt future replies."""
    return {"error": {"code": "internal_error", "message": "unexpected server error"}}


def _json_response(status: int, payload: object) -> HttpResponse:
    """Encode one JSON payload into a raw HTTP response."""
    return HttpResponse(
        status=status,
        body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        content_type=_JSON_CONTENT_TYPE,
    )


def _static_response(route_path: str) -> HttpResponse:
    """Read one bundled page asset, reporting a missing file as a server error."""
    filename, content_type = _STATIC_ROUTES[route_path]
    try:
        data = (_WEB_DIR / filename).read_bytes()
    except OSError as error:
        raise ApiError(
            "static_unavailable",
            f"cannot read {filename!r} from the web directory",
            status=500,
        ) from error
    return HttpResponse(status=200, body=data, content_type=content_type)


def _route_coordinates(
    graph: RoadGraph,
    steps: Sequence[SolutionStep],
) -> list[list[float]]:
    """Join directed step geometry, dropping the shared joints between steps."""
    coordinates: list[list[float]] = []
    for step in steps:
        span = graph.resolve_span(
            step.ref.way_id, step.ref.from_vertex, step.ref.to_vertex
        )
        for longitude, latitude in span.geometry:
            point = [float(longitude), float(latitude)]
            if not coordinates or coordinates[-1] != point:
                coordinates.append(point)
    return coordinates


class RouteService:
    """Request handling independent of the HTTP transport."""

    def __init__(
        self,
        graph: RoadGraph,
        *,
        profiles: Sequence[Profile] = DEMO_PROFILES,
        limits: SolveLimits | None = None,
    ) -> None:
        self._graph = graph
        self._profiles = tuple(profiles)
        self._limits = SolveLimits() if limits is None else limits
        self._map_body: bytes | None = None

    @property
    def graph(self) -> RoadGraph:
        return self._graph

    @property
    def limits(self) -> SolveLimits:
        return self._limits

    @property
    def profiles(self) -> tuple[Profile, ...]:
        return self._profiles

    def profiles_payload(self) -> list[dict[str, object]]:
        """The fixed list of demo vehicles offered to clients."""
        return [profile.as_dict() for profile in self._profiles]

    def map_document(self) -> dict[str, object]:
        """Road lines of the loaded graph, in the original coordinate order."""
        ways: list[dict[str, object]] = []
        min_lon: float | None = None
        min_lat: float | None = None
        max_lon: float | None = None
        max_lat: float | None = None
        for way_id, way in self._graph.ways.items():
            vertices: list[list[float]] = []
            for longitude, latitude in way.coordinates:
                lon = float(longitude)
                lat = float(latitude)
                vertices.append([lon, lat])
                min_lon = lon if min_lon is None else min(min_lon, lon)
                min_lat = lat if min_lat is None else min(min_lat, lat)
                max_lon = lon if max_lon is None else max(max_lon, lon)
                max_lat = lat if max_lat is None else max(max_lat, lat)
            ways.append({"way_id": way_id, "vertices": vertices})
        if min_lon is None or min_lat is None or max_lon is None or max_lat is None:
            bbox = [0.0, 0.0, 0.0, 0.0]
            center = [0.0, 0.0]
        else:
            bbox = [min_lon, min_lat, max_lon, max_lat]
            center = [(min_lon + max_lon) / 2.0, (min_lat + max_lat) / 2.0]
        return {"center": center, "bbox": bbox, "ways": ways}

    def map_body(self) -> bytes:
        """Cached JSON bytes of :meth:`map_document` for the shared graph."""
        body = self._map_body
        if body is None:
            body = json.dumps(self.map_document(), ensure_ascii=False).encode("utf-8")
            self._map_body = body
        return body

    def route(self, payload: object) -> dict[str, object]:
        """Validate one route request and return the JSON response body."""
        if not isinstance(payload, Mapping):
            raise ApiError("invalid_request", "request body must be a JSON object")
        profile_id = payload.get("profile_id")
        if not isinstance(profile_id, str) or not profile_id:
            raise ApiError("invalid_request", "profile_id must be a non-empty string")
        profile = self._profile(profile_id)
        start = self._reference(payload.get("start"), "start")
        finish = self._reference(payload.get("finish"), "finish")

        scenario = self._graph.new_scenario(
            service_speed_kmh=profile.service_speed_kmh,
            transit_speed_kmh=profile.transit_speed_kmh,
        )
        try:
            route = solve_open_route(
                self._graph, scenario, start, finish, limits=self._limits
            )
        except InconclusiveSearchError as error:
            raise ApiError("inconclusive_search", str(error), status=422) from error
        except StateLimitExceeded as error:
            raise ApiError("state_limit_exceeded", str(error), status=422) from error
        except InvalidSolverInputError as error:
            raise ApiError("invalid_reference", str(error)) from error

        if route.status is SolveStatus.NO_ROUTE:
            return {"status": "no_route"}
        return {
            "status": "complete",
            "distance_m": route.distance_m,
            "duration_s": route.duration_s,
            "coordinates": _route_coordinates(self._graph, route.steps),
        }

    def handle_http(
        self,
        method: str,
        path: str,
        body: bytes = b"",
    ) -> HttpResponse:
        """Dispatch one request, serving the page, assets and map as raw bytes."""
        route_path = urlsplit(path).path
        try:
            if route_path in _STATIC_ROUTES:
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed", f"use GET for {route_path}", status=405
                    )
                return _static_response(route_path)
            if route_path == "/api/map":
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed", "use GET for /api/map", status=405
                    )
                return HttpResponse(
                    status=200,
                    body=self.map_body(),
                    content_type=_JSON_CONTENT_TYPE,
                )
        except ApiError as error:
            return _json_response(error.status, error.as_payload())
        except Exception:  # the static branch must never leak a traceback
            return _json_response(500, _internal_error_payload())
        status, payload = self.handle_request(method, path, body)
        return _json_response(status, payload)

    def handle_request(
        self,
        method: str,
        path: str,
        body: bytes = b"",
    ) -> tuple[int, object]:
        """Dispatch one HTTP-shaped request into ``(status, payload)``."""
        route_path = urlsplit(path).path
        try:
            if route_path == "/api/profiles":
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed", "use GET for /api/profiles", status=405
                    )
                return 200, self.profiles_payload()
            if route_path == "/api/route":
                if method != "POST":
                    raise ApiError(
                        "method_not_allowed", "use POST for /api/route", status=405
                    )
                return 200, self.route(_parse_json(body))
            raise ApiError("not_found", f"no API endpoint at {route_path!r}", status=404)
        except ApiError as error:
            return error.status, error.as_payload()
        except Exception:  # the HTTP boundary must never leak a traceback
            return 500, _internal_error_payload()

    def _profile(self, profile_id: str) -> Profile:
        for profile in self._profiles:
            if profile.id == profile_id:
                return profile
        raise ApiError("unknown_profile", f"unknown profile {profile_id!r}")

    def _reference(self, value: object, role: str) -> VertexRef:
        if not isinstance(value, Mapping):
            raise ApiError(
                "invalid_reference",
                f"{role} must be an object with way_id and vertex_index",
            )
        way_id = value.get("way_id")
        vertex_index = value.get("vertex_index")
        if (
            isinstance(way_id, bool)
            or not isinstance(way_id, int)
            or isinstance(vertex_index, bool)
            or not isinstance(vertex_index, int)
        ):
            raise ApiError(
                "invalid_reference",
                f"{role} must use integer way_id and vertex_index",
            )
        try:
            way = self._graph.get_way(way_id)
        except UnknownWayError as error:
            raise ApiError(
                "invalid_reference",
                f"{role} way {way_id!r} is not present in the map",
            ) from error
        if not 0 <= vertex_index < way.vertex_count:
            raise ApiError(
                "invalid_reference",
                f"{role} vertex {vertex_index!r} is outside way {way_id!r}",
            )
        return VertexRef(way_id, vertex_index)


class ApiServer(ThreadingHTTPServer):
    """Threaded server carrying the request service."""

    service: RouteService

    def __init__(
        self,
        address: tuple[str, int],
        handler: type[BaseHTTPRequestHandler],
        service: RouteService,
    ) -> None:
        super().__init__(address, handler)
        self.service = service


class _RequestHandler(BaseHTTPRequestHandler):
    """Translate one HTTP exchange into a service call and a JSON reply."""

    server: ApiServer

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        body = self._read_body()
        response = self.server.service.handle_http(method, self.path, body)
        self.send_response(response.status)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Content-Length", str(len(response.body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(response.body)

    def _read_body(self) -> bytes:
        length_header = self.headers.get("Content-Length")
        try:
            length = int(length_header) if length_header else 0
        except (TypeError, ValueError):
            return b""
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def log_message(self, format: str, *args: object) -> None:
        """Silence the default per-request stderr logging."""


def create_server(
    service: RouteService,
    *,
    host: str = _DEFAULT_HOST,
    port: int = 0,
) -> ApiServer:
    """Bind a server to ``host:port``; ``port=0`` picks a free loopback port."""
    return ApiServer((host, port), _RequestHandler, service)


def main(argv: Sequence[str] | None = None) -> int:
    """Load the map once, start the HTTP server and serve until interrupted."""
    parser = argparse.ArgumentParser(
        prog="kamchatka.api", description="Local Kamchatka routing API"
    )
    parser.add_argument("--host", default=_DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=_DEFAULT_PORT)
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP_PATH)
    parser.add_argument(
        "--max-states",
        type=int,
        default=None,
        help="override the exact search state limit",
    )
    args = parser.parse_args(argv)

    graph = load_graph(args.map, strict_restrictions=True)
    limits = SolveLimits() if args.max_states is None else SolveLimits(
        max_states=args.max_states
    )
    service = RouteService(graph, limits=limits)
    server = create_server(service, host=args.host, port=args.port)
    host, port = server.server_address[:2]
    print(f"Kamchatka API listening on http://{host}:{port}")
    try:
        with contextlib.suppress(KeyboardInterrupt):
            server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
