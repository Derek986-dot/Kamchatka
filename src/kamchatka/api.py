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
import inspect
import json
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Final, cast
from urllib.parse import urlsplit

from .errors import (
    InconclusiveSearchError,
    InvalidSolverInputError,
    InvalidSpanError,
    SpanProblem,
    StateLimitExceeded,
    UnknownWayError,
)
from .exact import SolutionStep, SolveLimits, SolveStatus, Task, solve_open_route
from .export import (
    RouteStep,
    StepKind,
    VehicleRoute,
    to_csv_text,
    to_geojson_text,
    to_gpx_text,
)
from .fleet import FleetVehicle, VehicleCapability, VehicleType
from .geometry import length_m
from .graph import RoadGraph, load_graph
from .haul import DumpSite, HaulPlan, HaulTruck, Pile, plan_haul
from .hgs import (
    FleetPlan,
    FleetPlanStatus,
    HgsBudget,
    HgsUnavailableError,
    VehiclePlanStep,
    plan_fleet,
    span_round_trip_reachable,
)
from .hgs_khabarovsk_demo import build_khabarovsk_plow_fleet
from .jobs import Job, JobManager, JobStatus
from .model import Direction, SpanRef, TravelMode, VertexRef
from .removal import (
    DEFAULT_UNLOAD_SECONDS,
    DumpPoint,
    plan_trips,
    snow_volume_m3,
    split_pile,
)
from .streets import ClusterSummary, StreetIndex, preset_clusters

_DEFAULT_HOST: Final = "127.0.0.1"
_DEFAULT_PORT: Final = 8000
DEFAULT_MAP_PATH: Final = (
    Path(__file__).resolve().parents[2] / "data" / "input" / "khabarovsk.geojson"
)
_JSON_CONTENT_TYPE: Final = "application/json; charset=utf-8"
_JOB_TIME_LIMIT: Final = 30.0
_JOBS_PREFIX: Final = "/api/jobs/"
_EXPORT_CONTENT_TYPES: Final = {
    "geojson": "application/geo+json",
    "gpx": "application/gpx+xml",
    "csv": "text/csv; charset=utf-8",
}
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
    "MAX_MANUAL_TASKS",
    "ApiError",
    "ApiServer",
    "HttpResponse",
    "Profile",
    "RouteService",
    "create_server",
    "fleet_plan_payload",
    "haul_plan_payload",
    "main",
]

# The manual scenario is capped on the server and in the page; both must agree.
MAX_MANUAL_TASKS: Final = 5
_PLAN_BUDGET: Final = HgsBudget(max_iterations=80)
_PLAN_SEED: Final = 42

# Street-cluster limits and the rough figures used for the hauling estimate.
MAX_CLUSTER_TASKS: Final = 120
_CLUSTER_DEFAULT_WIDTH_M: Final = 3.5
_CLUSTER_SNOW_DEPTH_CM: Final = 10.0
_CLUSTER_COMPACTION: Final = 0.6
# Speeds used only to probe whether a depot can reach an oriented span.
_CLUSTER_DEFAULT_SERVICE_KMH: Final = 10.0
_CLUSTER_DEFAULT_TRANSIT_KMH: Final = 25.0
_MAX_CLUSTER_VEHICLES: Final = 20
_SPAN_PROBLEM_TEXT: Final = {
    SpanProblem.UNKNOWN_WAY: "road is not present on the map",
    SpanProblem.VERTEX_OUT_OF_RANGE: "vertex index is outside the road",
    SpanProblem.SAME_VERTEX: "the span starts and ends at the same vertex",
    SpanProblem.FORBIDDEN_DIRECTION: "the road does not allow travel in this direction",
}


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

# kind -> (type, capability, transit_kmh, service_kmh, capacity_m3).
_VEHICLE_KINDS: Final = {
    "tractor": (VehicleType.TRACTOR, VehicleCapability.PLOW, 25.0, 10.0, 0.0),
    "snowplow": (VehicleType.SNOWPLOW, VehicleCapability.PLOW, 36.0, 18.0, 0.0),
    "kamaz": (VehicleType.DUMP_TRUCK, VehicleCapability.HAUL, 45.0, None, 12.0),
    "dump_truck": (VehicleType.DUMP_TRUCK, VehicleCapability.HAUL, 45.0, None, 12.0),
}
_VEHICLE_LABELS: Final = {
    "tractor": "Трактор",
    "snowplow": "Снегоуборщик",
    "kamaz": "Камаз",
    "dump_truck": "Самосвал",
}


def _vehicle_number(
    value: object, default: float, field: str, kind: str
) -> float:
    """Positive finite override of a vehicle default, or the default itself."""
    if value is None:
        return float(default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ApiError(
            "invalid_request", f"{field} must be a positive number for {kind!r}"
        )
    return float(value)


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


def _match_job_path(route_path: str) -> tuple[str, str] | None:
    """Split ``/api/jobs/<id>`` or ``/api/jobs/<id>/cancel`` into id and action."""
    if not route_path.startswith(_JOBS_PREFIX):
        return None
    remainder = route_path[len(_JOBS_PREFIX) :]
    if remainder.endswith("/cancel"):
        job_id = remainder[: -len("/cancel")]
        if job_id and "/" not in job_id:
            return job_id, "cancel"
        return None
    if remainder and "/" not in remainder:
        return remainder, "status"
    return None


def _job_payload(job: Job) -> dict[str, object]:
    """The stable JSON view of one job snapshot."""
    return {
        "job_id": job.job_id,
        "status": job.status.value,
        "progress": job.progress,
        "best_cost": job.best_cost,
        "error": job.error,
    }


def _invoke_with_progress(
    fn: Callable[..., object],
    args: tuple[object, ...],
    kwargs: dict[str, object],
    on_progress: Callable[..., None],
) -> object:
    """Call ``fn``, offering the progress callback only when it accepts one."""
    call_kwargs = dict(kwargs)
    if "on_progress" not in call_kwargs:
        try:
            parameter = inspect.signature(fn).parameters.get("on_progress")
        except (TypeError, ValueError):
            parameter = None
        if parameter is not None and parameter.kind in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        ):
            call_kwargs["on_progress"] = on_progress
    return fn(*args, **call_kwargs)


class _ThreadRunnerHandle:
    """A ``jobs.RunnerHandle`` backed by a future and one worker thread."""

    def __init__(self, future: Future) -> None:
        self._future = future

    def result(self, timeout: float | None = None) -> object:
        return self._future.result(timeout)

    def cancel(self) -> bool:
        return self._future.cancel()

    def done(self) -> bool:
        return self._future.done()


class _ThreadRunner:
    """Run jobs on local threads so the loaded graph is reused by identity.

    The default :class:`~kamchatka.jobs.ProcessRunner` would have to pickle the
    whole :class:`~kamchatka.graph.RoadGraph` for every solve, so the HTTP layer
    injects this in-process runner instead. Cancellation is best effort: a solve
    that already started keeps running, while :class:`JobManager` still reports
    the job as ``cancelled``.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._futures: set[Future] = set()

    def submit(
        self,
        fn: Callable[..., object],
        args: tuple[object, ...],
        kwargs: dict[str, object],
        on_progress: Callable[..., None],
    ) -> _ThreadRunnerHandle:
        future: Future = Future()
        with self._lock:
            self._futures.add(future)
        future.add_done_callback(self._discard)

        def target() -> None:
            if not future.set_running_or_notify_cancel():
                return
            try:
                future.set_result(_invoke_with_progress(fn, args, kwargs, on_progress))
            except BaseException as error:  # relay it to the manager
                future.set_exception(error)

        threading.Thread(target=target, daemon=True, name="kamchatka-job").start()
        return _ThreadRunnerHandle(future)

    def cancel(self) -> None:
        with self._lock:
            futures = tuple(self._futures)
        for future in futures:
            future.cancel()

    def shutdown(self) -> None:
        # Worker threads are daemons and short-lived, so nothing needs joining.
        self.cancel()

    def _discard(self, future: Future) -> None:
        with self._lock:
            self._futures.discard(future)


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


def _fleet_step_coordinates(
    graph: RoadGraph,
    step: VehiclePlanStep,
) -> list[list[float]]:
    """Geometry of one verified fleet step, already oriented in travel order."""
    ref = step.ref
    span = graph.resolve_span(ref.way_id, ref.from_vertex, ref.to_vertex)
    return [[float(longitude), float(latitude)] for longitude, latitude in span.geometry]


def _depot_payload(graph: RoadGraph, depot: VertexRef) -> dict[str, object]:
    """Depot identity plus its longitude/latitude when the map carries it."""
    coordinates: list[float] | None = None
    try:
        way = graph.get_way(depot.way_id)
        longitude, latitude = way.coordinates[depot.vertex_index]
    except (UnknownWayError, IndexError):
        coordinates = None
    else:
        coordinates = [float(longitude), float(latitude)]
    return {
        "way_id": depot.way_id,
        "vertex_index": depot.vertex_index,
        "coordinates": coordinates,
    }


def _span_problem_text(error: InvalidSpanError) -> str:
    """A readable reason for a rejected ``(way_id, from, to)`` reference."""
    return _SPAN_PROBLEM_TEXT.get(error.problem, str(error))


def fleet_plan_payload(
    graph: RoadGraph, plan: FleetPlan, depot: VertexRef
) -> dict[str, object]:
    """JSON body for a verified fleet plan or an explicit ``no_plan`` outcome."""
    if plan.status is not FleetPlanStatus.COMPLETE or plan.makespan_s is None:
        return {
            "status": FleetPlanStatus.NO_PLAN.value,
            "message": plan.message or "no verified plan within the configured budget",
        }
    vehicles: list[dict[str, object]] = []
    for vehicle in plan.vehicles:
        transit_us = sum(
            step.duration_us
            for step in vehicle.steps
            if step.mode is TravelMode.TRANSIT
        )
        service_us = sum(
            step.duration_us
            for step in vehicle.steps
            if step.mode is TravelMode.SERVICE
        )
        steps: list[dict[str, object]] = []
        for step in vehicle.steps:
            entry: dict[str, object] = {
                "mode": step.mode.value,
                "coordinates": _fleet_step_coordinates(graph, step),
            }
            if step.task_id is not None:
                entry["task_id"] = step.task_id
            steps.append(entry)
        vehicles.append(
            {
                "vehicle_id": vehicle.vehicle_id,
                "task_ids": list(vehicle.task_ids),
                "transit_s": transit_us / 1_000_000.0,
                "service_s": service_us / 1_000_000.0,
                "total_s": (transit_us + service_us) / 1_000_000.0,
                "distance_m": vehicle.distance_m,
                "steps": steps,
            }
        )
    return {
        "status": FleetPlanStatus.COMPLETE.value,
        "makespan_s": plan.makespan_s,
        "depot": _depot_payload(graph, depot),
        "vehicles": vehicles,
    }


def haul_plan_payload(plan: HaulPlan) -> dict[str, object]:
    """JSON body for a verified hauling plan or an explicit ``no_plan`` outcome."""
    if plan.status is not FleetPlanStatus.COMPLETE:
        return {
            "status": FleetPlanStatus.NO_PLAN.value,
            "message": plan.message or "no verified hauling plan within the configured budget",
        }
    vehicles: list[dict[str, object]] = []
    for vehicle in plan.vehicles:
        trips = [
            {
                "trip_id": trip.trip_id,
                "portion_ids": list(trip.portion_ids),
                "load_m3": trip.load_m3,
                "dump_id": trip.dump_id,
                "travel_s": trip.travel_s,
                "unload_seconds": trip.unload_seconds,
                "duration_s": trip.duration_s,
                "distance_m": trip.distance_mm / 1000.0,
            }
            for trip in vehicle.trips
        ]
        vehicles.append(
            {
                "vehicle_id": vehicle.vehicle_id,
                "capacity_m3": vehicle.capacity_m3,
                "trip_count": vehicle.trip_count,
                "total_loaded_m3": vehicle.total_loaded_m3,
                "total_duration_s": vehicle.total_duration_s,
                "total_distance_m": vehicle.total_distance_m,
                "trips": trips,
            }
        )
    return {
        "status": FleetPlanStatus.COMPLETE.value,
        "total_volume_m3": plan.total_volume_m3,
        "trip_count": plan.trip_count,
        "seed": plan.seed,
        "pyvrp_version": plan.pyvrp_version,
        "vehicles": vehicles,
    }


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
        self._jobs = JobManager(runner=_ThreadRunner())
        self._map_body: bytes | None = None
        self._fleet: tuple[FleetVehicle, ...] | None = None
        self._streets = StreetIndex(graph)

    @property
    def graph(self) -> RoadGraph:
        return self._graph

    @property
    def limits(self) -> SolveLimits:
        return self._limits

    @property
    def profiles(self) -> tuple[Profile, ...]:
        return self._profiles

    @property
    def jobs(self) -> JobManager:
        """The job manager shared by every request of this service."""
        return self._jobs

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
        return {
            "map_sha256": self._graph.map_sha256,
            "center": center,
            "bbox": bbox,
            "ways": ways,
        }

    def map_body(self) -> bytes:
        """Cached JSON bytes of :meth:`map_document` for the shared graph."""
        body = self._map_body
        if body is None:
            body = json.dumps(self.map_document(), ensure_ascii=False).encode("utf-8")
            self._map_body = body
        return body

    def route(self, payload: object) -> dict[str, object]:
        """Validate one route request and return the JSON response body."""
        profile, start, finish = self._route_inputs(payload)
        return self._solve_route(profile, start, finish)

    def _route_inputs(
        self, payload: object
    ) -> tuple[Profile, VertexRef, VertexRef]:
        """Validate the body shared by ``/api/route`` and ``/api/jobs``."""
        if not isinstance(payload, Mapping):
            raise ApiError("invalid_request", "request body must be a JSON object")
        profile_id = payload.get("profile_id")
        if not isinstance(profile_id, str) or not profile_id:
            raise ApiError("invalid_request", "profile_id must be a non-empty string")
        profile = self._profile(profile_id)
        start = self._reference(payload.get("start"), "start")
        finish = self._reference(payload.get("finish"), "finish")
        return profile, start, finish

    def _solve_route(
        self,
        profile: Profile,
        start: VertexRef,
        finish: VertexRef,
    ) -> dict[str, object]:
        """Run the open-route solver and shape its payload for both surfaces."""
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

    def export(self, payload: object) -> tuple[str, str]:
        """Render one solved route as export text plus its content type."""
        if not isinstance(payload, Mapping):
            raise ApiError("invalid_request", "request body must be a JSON object")
        export_format = payload.get("format", "geojson")
        if (
            not isinstance(export_format, str)
            or export_format not in _EXPORT_CONTENT_TYPES
        ):
            raise ApiError(
                "invalid_format",
                "format must be one of " + ", ".join(sorted(_EXPORT_CONTENT_TYPES)),
                status=422,
            )
        profile, start, finish = self._route_inputs(payload)
        solved = self._solve_route(profile, start, finish)
        if solved.get("status") != "complete":
            raise ApiError(
                "route_not_found",
                "no route connects the requested points",
                status=422,
            )
        route = self._export_route(profile, start, finish, solved)
        content_type = _EXPORT_CONTENT_TYPES[export_format]
        if export_format == "geojson":
            return to_geojson_text(route), content_type
        if export_format == "gpx":
            return to_gpx_text(route), content_type
        return to_csv_text(route), content_type

    def _export_route(
        self,
        profile: Profile,
        start: VertexRef,
        finish: VertexRef,
        solved: Mapping[str, object],
    ) -> VehicleRoute:
        """Normalize the solved route into one ordered deadhead export step."""
        raw_coordinates = solved.get("coordinates")
        pairs = (
            cast(Sequence[Sequence[float]], raw_coordinates)
            if isinstance(raw_coordinates, list)
            else ()
        )
        step = RouteStep(
            vehicle=profile.id,
            order=1,
            kind=StepKind.DEADHEAD,
            way_id=start.way_id,
            from_vertex=start.vertex_index,
            to_vertex=finish.vertex_index,
            length_m=float(cast(float, solved["distance_m"])),
            start_s=0.0,
            end_s=float(cast(float, solved["duration_s"])),
            geometry=tuple((float(lon), float(lat)) for lon, lat in pairs),
        )
        return VehicleRoute(vehicle_id=profile.id, steps=(step,))

    def handle_export(self, method: str, body: bytes) -> HttpResponse:
        """Answer ``/api/export`` with a raw file instead of a JSON body."""
        if method != "POST":
            raise ApiError("method_not_allowed", "use POST for /api/export", status=405)
        text, content_type = self.export(_parse_json(body))
        return HttpResponse(
            status=200,
            body=text.encode("utf-8"),
            content_type=content_type,
        )

    def submit_job(self, payload: object) -> dict[str, object]:
        """Validate a route body, queue the solve and return its job id."""
        profile, start, finish = self._route_inputs(payload)
        job_id = self._jobs.submit(
            self._solve_route,
            profile,
            start,
            finish,
            time_limit_sec=_JOB_TIME_LIMIT,
        )
        return {"job_id": job_id, "status": JobStatus.QUEUED.value}

    def job_snapshot(self, job_id: str) -> dict[str, object]:
        """The status view of one queued or finished job."""
        try:
            job = self._jobs.get(job_id)
        except KeyError as error:
            raise ApiError("not_found", str(error), status=404) from error
        return _job_payload(job)

    def cancel_job(self, job_id: str) -> dict[str, object]:
        """Cancel a live job, leaving terminal jobs at their current status."""
        try:
            job = self._jobs.cancel(job_id)
        except KeyError as error:
            raise ApiError("not_found", str(error), status=404) from error
        return {"job_id": job.job_id, "status": job.status.value}

    def _fleet_vehicles(self) -> tuple[FleetVehicle, ...]:
        """Load the plow-capable demo fleet once and cache it for later calls."""
        vehicles = self._fleet
        if vehicles is None:
            vehicles = build_khabarovsk_plow_fleet()
            self._fleet = vehicles
        return vehicles

    def fleet_plan(self, payload: object) -> dict[str, object]:
        """Validate one manual scenario and plan it on the already loaded graph.

        The ``map_sha256`` check happens before HGS so a request built for a
        stale snapshot is refused with its own error instead of being planned
        against different roads. Task ids are derived from the request order
        (``task-1``, ``task-2``, ...), so the same request is reproducible.
        """
        if not isinstance(payload, Mapping):
            raise ApiError("invalid_plan_request", "request body must be a JSON object")

        request_sha = payload.get("map_sha256")
        if not isinstance(request_sha, str) or not request_sha:
            raise ApiError(
                "invalid_plan_request", "map_sha256 must be a non-empty string"
            )
        if request_sha != self._graph.map_sha256:
            raise ApiError(
                "map_mismatch",
                "the request was built for a different map snapshot than the one "
                "currently loaded; reload the map and try again",
                status=409,
            )

        depot = self._plan_vertex(payload.get("depot"), "depot")
        raw_tasks = payload.get("tasks")
        if not isinstance(raw_tasks, list):
            raise ApiError("invalid_plan_request", "tasks must be a JSON array")
        if not 1 <= len(raw_tasks) <= MAX_MANUAL_TASKS:
            raise ApiError(
                "invalid_plan_request",
                f"tasks must contain between 1 and {MAX_MANUAL_TASKS} spans, "
                f"got {len(raw_tasks)}",
            )

        tasks = tuple(
            self._plan_task(index, raw)
            for index, raw in enumerate(raw_tasks, start=1)
        )
        plan = self._run_plan(depot, tasks)
        return fleet_plan_payload(self._graph, plan, depot)

    def haul_plan(self, payload: object) -> dict[str, object]:
        """Validate one hauling (mode B) request and plan it on the loaded graph.

        Piles are split into portions no larger than the smallest truck, trucks
        unload at the closest dump site, and every trip is reported with its
        load and the dump it ends at. A request built for a stale map snapshot
        is refused before HGS runs.
        """
        code = "invalid_haul_request"
        if not isinstance(payload, Mapping):
            raise ApiError(code, "request body must be a JSON object")

        request_sha = payload.get("map_sha256")
        if not isinstance(request_sha, str) or not request_sha:
            raise ApiError(code, "map_sha256 must be a non-empty string")
        if request_sha != self._graph.map_sha256:
            raise ApiError(
                "map_mismatch",
                "the request was built for a different map snapshot than the one "
                "currently loaded; reload the map and try again",
                status=409,
            )

        depot = self._plan_vertex(payload.get("depot"), "depot", code=code)

        raw_piles = payload.get("piles")
        if not isinstance(raw_piles, list) or not raw_piles:
            raise ApiError(code, "piles must be a non-empty JSON array")
        piles = tuple(
            self._haul_pile(index, raw)
            for index, raw in enumerate(raw_piles, start=1)
        )

        raw_dumps = payload.get("dumps")
        if not isinstance(raw_dumps, list) or not raw_dumps:
            raise ApiError(code, "dumps must be a non-empty JSON array")
        dumps = tuple(
            self._haul_dump(index, raw)
            for index, raw in enumerate(raw_dumps, start=1)
        )

        raw_trucks = payload.get("trucks")
        if not isinstance(raw_trucks, list) or not raw_trucks:
            raise ApiError(code, "trucks must be a non-empty JSON array")
        trucks = tuple(
            self._haul_truck(index, raw)
            for index, raw in enumerate(raw_trucks, start=1)
        )

        seed = payload.get("seed", 0)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ApiError(code, "seed must be an integer")

        max_reloads = payload.get("max_reloads")
        if max_reloads is not None and (
            isinstance(max_reloads, bool)
            or not isinstance(max_reloads, int)
            or max_reloads < 0
        ):
            raise ApiError(code, "max_reloads must be an integer >= 0 or null")

        try:
            plan = plan_haul(
                self._graph,
                trucks,
                depot,
                piles,
                dumps,
                budget=_PLAN_BUDGET,
                seed=seed,
                max_reloads=max_reloads,
            )
        except HgsUnavailableError as error:
            raise ApiError("hgs_unavailable", str(error), status=501) from error
        except InvalidSolverInputError as error:
            raise ApiError(code, str(error)) from error
        return haul_plan_payload(plan)

    # ------------------------------------------------------- streets & clusters

    def streets_payload(self) -> dict[str, object]:
        """Every named street on the loaded map with its aggregate statistics."""
        return {"streets": [street.as_dict() for street in self._streets.list_streets()]}

    def clusters_payload(self) -> dict[str, object]:
        """The curated street clusters offered to clients."""
        return {
            "map_sha256": self._graph.map_sha256,
            "clusters": list(preset_clusters()),
        }

    def plan_cluster(self, payload: object) -> dict[str, object]:
        """Plan one street cluster with a user-supplied vehicle mix.

        ``cluster_id`` selects a curated set of exact street names; ``streets``
        supplies explicit names instead. ``vehicles`` is optional and defaults
        to one tractor, one snowplow and one dump truck. The response is the
        usual fleet-plan body (``status``, ``makespan_s``, ``depot``,
        ``vehicles``) extended with the resolved ``cluster`` and a ``haul``
        estimate computed from the plowed area.
        """
        code = "invalid_cluster"
        if not isinstance(payload, Mapping):
            raise ApiError(code, "request body must be a JSON object")

        request_sha = payload.get("map_sha256")
        if not isinstance(request_sha, str) or not request_sha:
            raise ApiError(code, "map_sha256 must be a non-empty string")
        if request_sha != self._graph.map_sha256:
            raise ApiError(
                "map_mismatch",
                "the request was built for a different map snapshot than the one "
                "currently loaded; reload the map and try again",
                status=409,
            )

        cluster_id = payload.get("cluster_id")
        if cluster_id is not None and not isinstance(cluster_id, str):
            raise ApiError(code, "cluster_id must be a string")
        raw_streets = payload.get("streets")
        if raw_streets is not None and (
            not isinstance(raw_streets, list)
            or not all(isinstance(name, str) and name for name in raw_streets)
        ):
            raise ApiError(code, "streets must be an array of non-empty names")
        if not cluster_id and not raw_streets:
            raise ApiError(code, "provide cluster_id or a non-empty streets list")

        try:
            names = self._streets.resolve_names(
                cluster_id=cluster_id or None, streets=raw_streets
            )
        except KeyError as error:
            raise ApiError(
                code, f"unknown street or cluster: {error.args[0]!r}"
            ) from error

        plows, haulers = self._cluster_vehicles(payload.get("vehicles"))
        if not plows:
            raise ApiError(
                "invalid_request",
                "at least one plow-capable vehicle is required (tractor or snowplow)",
            )

        summary = self._streets.build_tasks(names)
        summary, excluded = self._orient_tasks(summary)
        if summary.task_count == 0:
            raise ApiError(code, "the selected streets have no traversable ways")
        if summary.task_count > MAX_CLUSTER_TASKS:
            raise ApiError(
                "cluster_too_large",
                f"the cluster has {summary.task_count} tasks, more than the "
                f"limit of {MAX_CLUSTER_TASKS}; narrow the streets",
                status=422,
            )

        plan = self._run_cluster_fleet(summary.depot, summary.tasks, plows)
        body = fleet_plan_payload(self._graph, plan, summary.depot)
        body["cluster"] = self._cluster_document(cluster_id, names, summary, excluded)
        body["haul"] = (
            self._cluster_haul(names, summary.depot, haulers)
            if plan.status is FleetPlanStatus.COMPLETE
            else None
        )
        return body

    def _orient_tasks(
        self, summary: ClusterSummary
    ) -> tuple[ClusterSummary, tuple[Task, ...]]:
        """Orient tasks legally and drop the few trapped by turn restrictions.

        A whole-street task is a directed span. The plaza is only placeable if a
        vehicle can reach its start from the depot *and* get back to the depot
        afterwards; on a two-way street the opposite direction is often the legal
        one, so it is tried when the nominal direction fails. A span that cannot be
        entered-and-returned in either direction sits behind contradictory turn
        restrictions (an ``only_*`` pair or a dead-end ``no_*`` set) and can never
        belong to a returning tour, so it is excluded from the plan and reported
        instead of failing the whole cluster.
        """
        scenario = self._graph.new_scenario(
            service_speed_kmh=_CLUSTER_DEFAULT_SERVICE_KMH,
            transit_speed_kmh=_CLUSTER_DEFAULT_TRANSIT_KMH,
        )
        depot_node = self._graph.get_way(summary.depot.way_id).node_id(
            summary.depot.vertex_index
        )

        def round_trip(span: SpanRef) -> bool:
            return span_round_trip_reachable(self._graph, scenario, depot_node, span)

        tasks: list[Task] = []
        excluded: list[Task] = []
        changed = False
        for task in summary.tasks:
            if round_trip(task.span):
                tasks.append(task)
                continue
            alternate = self._streets.alternate_span_ref(task.span)
            if alternate is not None and round_trip(alternate):
                tasks.append(
                    Task(task_id=task.task_id, span=alternate, priority=task.priority)
                )
                changed = True
                continue
            excluded.append(task)
            changed = True
        if not changed:
            return summary, ()
        prepared = ClusterSummary(
            tasks=tuple(tasks),
            depot=summary.depot,
            geometry=summary.geometry,
            segments=summary.segments,
            total_length_m=summary.total_length_m,
        )
        return prepared, tuple(excluded)

    def _run_cluster_fleet(
        self,
        depot: VertexRef,
        tasks: Sequence[Task],
        vehicles: Sequence[FleetVehicle],
    ) -> FleetPlan:
        """Call HGS for a cluster plan, mapping failures onto API errors."""
        try:
            return plan_fleet(
                self._graph,
                vehicles,
                depot,
                tasks,
                budget=_PLAN_BUDGET,
                seed=_PLAN_SEED,
            )
        except HgsUnavailableError as error:
            raise ApiError("hgs_unavailable", str(error), status=501) from error
        except InconclusiveSearchError as error:
            raise ApiError("inconclusive_search", str(error), status=422) from error
        except StateLimitExceeded as error:
            raise ApiError("state_limit_exceeded", str(error), status=422) from error

    def _cluster_document(
        self,
        cluster_id: str | None,
        names: Sequence[str],
        summary: ClusterSummary,
        excluded: Sequence[Task] = (),
    ) -> dict[str, object]:
        """Resolved cluster identity plus its drawn geometry."""
        title = "Сборный район"
        if cluster_id:
            title = next(
                (
                    str(record["label"])
                    for record in preset_clusters()
                    if record["cluster_id"] == cluster_id
                ),
                cluster_id,
            )
        return {
            "id": cluster_id or "custom",
            "title": title,
            "streets": list(names),
            "task_count": summary.task_count,
            "total_length_m": summary.total_length_m,
            "geometry": [
                [float(longitude), float(latitude)]
                for longitude, latitude in summary.geometry
            ],
            "lines": [
                [
                    [float(longitude), float(latitude)]
                    for longitude, latitude in segment
                ]
                for segment in summary.segments
            ],
            "excluded": [self._excluded_entry(task) for task in excluded],
            "excluded_count": len(excluded),
        }

    def _excluded_entry(self, task: Task) -> dict[str, object]:
        """Describe a span left out of the plan because turns trap it."""
        points: list[list[float]] = []
        try:
            span = self._graph.resolve_span(
                task.span.way_id, task.span.from_vertex, task.span.to_vertex
            )
        except (InvalidSpanError, ValueError):
            span = None
        if span is not None:
            for edge in span.edges:
                for longitude, latitude in edge.geometry:
                    point = [float(longitude), float(latitude)]
                    if not points or points[-1] != point:
                        points.append(point)
        return {
            "task_id": task.task_id,
            "way_id": task.span.way_id,
            "from_vertex": task.span.from_vertex,
            "to_vertex": task.span.to_vertex,
            "line": points,
        }

    def _cluster_vehicles(
        self, value: object
    ) -> tuple[tuple[FleetVehicle, ...], tuple[tuple[FleetVehicle, float], ...]]:
        """Parse the optional ``vehicles`` array into plows and haulers."""
        if value is None:
            value = [
                {"kind": "tractor", "count": 1},
                {"kind": "snowplow", "count": 1},
                {"kind": "kamaz", "count": 1},
            ]
        if not isinstance(value, list) or not value:
            raise ApiError("invalid_request", "vehicles must be a non-empty array")

        plows: list[FleetVehicle] = []
        haulers: list[tuple[FleetVehicle, float]] = []
        total = 0
        for entry in value:
            if not isinstance(entry, Mapping):
                raise ApiError("invalid_request", "each vehicle must be an object")
            kind = entry.get("kind")
            spec = _VEHICLE_KINDS.get(kind) if isinstance(kind, str) else None
            if spec is None:
                raise ApiError("invalid_request", f"unknown vehicle kind {kind!r}")
            vehicle_type, capability, transit_default, service_default, capacity_default = spec
            count = entry.get("count", 1)
            if isinstance(count, bool) or not isinstance(count, int) or count < 1:
                raise ApiError(
                    "invalid_request",
                    f"vehicle count must be an integer >= 1 for {kind!r}",
                )
            total += count
            if total > _MAX_CLUSTER_VEHICLES:
                raise ApiError(
                    "invalid_request",
                    f"at most {_MAX_CLUSTER_VEHICLES} vehicles per request",
                )
            transit = _vehicle_number(
                entry.get("transit_speed_kmh"), transit_default, "transit_speed_kmh", kind
            )
            service_value = entry.get("service_speed_kmh")
            if service_value is None:
                service = service_default
            else:
                service = _vehicle_number(
                    service_value,
                    service_default if service_default is not None else 1.0,
                    "service_speed_kmh",
                    kind,
                )
            capacity = _vehicle_number(
                entry.get("capacity_m3"), capacity_default, "capacity_m3", kind
            )
            for _ in range(count):
                vehicle = FleetVehicle(
                    id=f"{kind}-{len(plows) + len(haulers) + 1}",
                    type=vehicle_type,
                    name=_VEHICLE_LABELS[kind],
                    capabilities=frozenset({capability}),
                    transit_speed_kmh=transit,
                    service_speed_kmh=service,
                )
                if capability is VehicleCapability.PLOW:
                    plows.append(vehicle)
                else:
                    haulers.append((vehicle, capacity))
        return tuple(plows), tuple(haulers)

    def _cluster_haul(
        self,
        names: Sequence[str],
        depot: VertexRef,
        haulers: Sequence[tuple[FleetVehicle, float]],
    ) -> dict[str, object] | None:
        """Rough hauling estimate for the plowed area, using the removal model."""
        if not haulers:
            return None
        area = 0.0
        for _, way in self._streets.ways_for(names):
            if way.direction is Direction.UNKNOWN:
                continue
            width = way.width_m if way.width_m else _CLUSTER_DEFAULT_WIDTH_M
            area += length_m(way.coordinates) * width
        volume = snow_volume_m3(
            area, _CLUSTER_SNOW_DEPTH_CM, compaction_factor=_CLUSTER_COMPACTION
        )
        capacity = min(cap for _, cap in haulers)
        count = len(haulers)
        counts = [0] * count
        loads = [0.0] * count

        if volume >= 1e-3:
            portions = split_pile("cluster", volume, capacity)
            dump_coordinates = None
            try:
                way = self._graph.get_way(depot.way_id)
                dump_coordinates = way.coordinates[depot.vertex_index]
            except (UnknownWayError, IndexError):
                dump_coordinates = None
            dump = DumpPoint("cluster-dump", coordinates=dump_coordinates)
            trip_plan = plan_trips(
                portions, capacity, (dump,), travel_time=lambda point: 0.0
            )
            for index, trip in enumerate(trip_plan.trips):
                slot = index % count
                counts[slot] += 1
                loads[slot] += trip.load_m3
            trip_count = trip_plan.trip_count
            unload_seconds = trip_plan.total_service_seconds
        else:
            trip_count = 0
            unload_seconds = 0.0

        return {
            "status": "complete",
            "total_volume_m3": round(volume, 3),
            "capacity_m3": capacity,
            "trip_count": trip_count,
            "total_unload_s": unload_seconds,
            "trucks": [
                {
                    "truck_id": vehicle.id,
                    "trips": counts[index],
                    "loaded_m3": round(loads[index], 3),
                }
                for index, (vehicle, _) in enumerate(haulers)
            ],
        }

    def _run_plan(
        self, depot: VertexRef, tasks: Sequence[Task]
    ) -> FleetPlan:
        """Call HGS with the server-defined budget and seed, mapping failures."""
        vehicles = self._fleet_vehicles()
        try:
            return plan_fleet(
                self._graph,
                vehicles,
                depot,
                tasks,
                budget=_PLAN_BUDGET,
                seed=_PLAN_SEED,
            )
        except HgsUnavailableError as error:
            raise ApiError("hgs_unavailable", str(error), status=501) from error
        except InconclusiveSearchError as error:
            raise ApiError("inconclusive_search", str(error), status=422) from error
        except StateLimitExceeded as error:
            raise ApiError("state_limit_exceeded", str(error), status=422) from error

    def _plan_vertex(
        self, value: object, role: str, *, code: str = "invalid_plan_request"
    ) -> VertexRef:
        """Parse and validate the depot of a manual scenario request."""
        if not isinstance(value, Mapping):
            raise ApiError(
                code,
                f"{role} must be an object with integer way_id and vertex_index",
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
                code,
                f"{role} must use integer way_id and vertex_index",
            )
        try:
            way = self._graph.get_way(way_id)
        except UnknownWayError as error:
            raise ApiError(
                code,
                f"{role} road {way_id!r} is not present on the map",
            ) from error
        if not 0 <= vertex_index < way.vertex_count:
            raise ApiError(
                code,
                f"{role} vertex {vertex_index!r} is outside road {way_id!r}",
            )
        return VertexRef(way_id, vertex_index)

    def _plan_task(self, index: int, value: object) -> Task:
        """Parse one directed span and give it the stable positional id."""
        task_id = f"task-{index}"
        if not isinstance(value, Mapping):
            raise ApiError(
                "invalid_plan_request",
                f"{task_id} must be an object with way_id, from_vertex and to_vertex",
            )
        way_id = value.get("way_id")
        from_vertex = value.get("from_vertex")
        to_vertex = value.get("to_vertex")
        for name, item in (
            ("way_id", way_id),
            ("from_vertex", from_vertex),
            ("to_vertex", to_vertex),
        ):
            if isinstance(item, bool) or not isinstance(item, int):
                raise ApiError(
                    "invalid_plan_request", f"{task_id} must use integer {name}"
                )
        span = SpanRef(way_id, from_vertex, to_vertex)
        try:
            self._graph.resolve_span(way_id, from_vertex, to_vertex)
        except InvalidSpanError as error:
            raise ApiError(
                "invalid_plan_request",
                f"{task_id} ({from_vertex} -> {to_vertex}): "
                f"{_span_problem_text(error)}",
            ) from error
        return Task(task_id, span)

    def _haul_pile(self, index: int, value: object) -> Pile:
        """Parse one pile: an id, a volume and a graph reference."""
        code = "invalid_haul_request"
        if not isinstance(value, Mapping):
            raise ApiError(code, f"pile {index} must be a JSON object")
        pile_id = value.get("pile_id")
        if (
            isinstance(pile_id, bool)
            or not isinstance(pile_id, int | str)
            or (isinstance(pile_id, str) and not pile_id)
        ):
            raise ApiError(code, f"pile {index} pile_id must be a non-empty integer or string")
        volume_m3 = value.get("volume_m3")
        if isinstance(volume_m3, bool) or not isinstance(volume_m3, int | float):
            raise ApiError(code, f"pile {index} volume_m3 must be a number")
        ref = self._plan_vertex(value, f"pile {pile_id!r}", code=code)
        try:
            return Pile(pile_id, ref, float(volume_m3))
        except InvalidSolverInputError as error:
            raise ApiError(code, str(error)) from error

    def _haul_dump(self, index: int, value: object) -> DumpSite:
        """Parse one dump site: an id, an optional unload time and a reference."""
        code = "invalid_haul_request"
        if not isinstance(value, Mapping):
            raise ApiError(code, f"dump {index} must be a JSON object")
        dump_id = value.get("dump_id")
        if (
            isinstance(dump_id, bool)
            or not isinstance(dump_id, int | str)
            or (isinstance(dump_id, str) and not dump_id)
        ):
            raise ApiError(code, f"dump {index} dump_id must be a non-empty integer or string")
        unload_seconds = value.get("unload_seconds", DEFAULT_UNLOAD_SECONDS)
        if isinstance(unload_seconds, bool) or not isinstance(unload_seconds, int | float):
            raise ApiError(code, f"dump {index} unload_seconds must be a number")
        ref = self._plan_vertex(value, f"dump {dump_id!r}", code=code)
        try:
            return DumpSite(dump_id, ref, float(unload_seconds))
        except InvalidSolverInputError as error:
            raise ApiError(code, str(error)) from error

    def _haul_truck(self, index: int, value: object) -> HaulTruck:
        """Parse one truck type: id, transit speed, capacity and availability."""
        code = "invalid_haul_request"
        if not isinstance(value, Mapping):
            raise ApiError(code, f"truck {index} must be a JSON object")
        truck_id = value.get("truck_id")
        if not isinstance(truck_id, str) or not truck_id:
            raise ApiError(code, f"truck {index} truck_id must be a non-empty string")
        transit_speed_kmh = value.get("transit_speed_kmh")
        if isinstance(transit_speed_kmh, bool) or not isinstance(
            transit_speed_kmh, int | float
        ):
            raise ApiError(code, f"truck {index} transit_speed_kmh must be a number")
        capacity_m3 = value.get("capacity_m3")
        if isinstance(capacity_m3, bool) or not isinstance(capacity_m3, int | float):
            raise ApiError(code, f"truck {index} capacity_m3 must be a number")
        num_available = value.get("num_available", 1)
        if isinstance(num_available, bool) or not isinstance(num_available, int):
            raise ApiError(code, f"truck {index} num_available must be an integer")
        try:
            return HaulTruck(
                truck_id,
                float(transit_speed_kmh),
                float(capacity_m3),
                num_available,
            )
        except InvalidSolverInputError as error:
            raise ApiError(code, str(error)) from error

    def handle_http(
        self,
        method: str,
        path: str,
        body: bytes = b"",
    ) -> HttpResponse:
        """Dispatch one request, serving the page, assets and map as raw bytes."""
        route_path = urlsplit(path).path
        try:
            if route_path == "/health":
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed", "use GET for /health", status=405
                    )
                return _json_response(200, {"status": "ok"})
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
            if route_path == "/api/export":
                return self.handle_export(method, body)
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
            if route_path == "/api/fleet/plan":
                if method != "POST":
                    raise ApiError(
                        "method_not_allowed", "use POST for /api/fleet/plan", status=405
                    )
                return 200, self.fleet_plan(_parse_json(body))
            if route_path == "/api/haul":
                if method != "POST":
                    raise ApiError(
                        "method_not_allowed", "use POST for /api/haul", status=405
                    )
                return 200, self.haul_plan(_parse_json(body))
            if route_path == "/api/streets":
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed", "use GET for /api/streets", status=405
                    )
                return 200, self.streets_payload()
            if route_path == "/api/clusters":
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed", "use GET for /api/clusters", status=405
                    )
                return 200, self.clusters_payload()
            if route_path == "/api/plan/cluster":
                if method != "POST":
                    raise ApiError(
                        "method_not_allowed",
                        "use POST for /api/plan/cluster",
                        status=405,
                    )
                return 200, self.plan_cluster(_parse_json(body))
            if route_path == "/api/jobs":
                if method != "POST":
                    raise ApiError(
                        "method_not_allowed", "use POST for /api/jobs", status=405
                    )
                return 200, self.submit_job(_parse_json(body))
            job_match = _match_job_path(route_path)
            if job_match is not None:
                job_id, action = job_match
                if action == "cancel":
                    if method != "POST":
                        raise ApiError(
                            "method_not_allowed",
                            f"use POST for /api/jobs/{job_id}/cancel",
                            status=405,
                        )
                    return 200, self.cancel_job(job_id)
                if method != "GET":
                    raise ApiError(
                        "method_not_allowed",
                        f"use GET for /api/jobs/{job_id}",
                        status=405,
                    )
                return 200, self.job_snapshot(job_id)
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
