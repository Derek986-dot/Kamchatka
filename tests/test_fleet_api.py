"""HTTP contract tests for the pinned Khabarovsk fleet-plan endpoint.

The heavy PyVRP run is reused through the shared session graph; the contract,
shared-graph, mismatch, ``no_plan`` and missing-PyVRP checks use fake plans so
they run in the base environment without the optional extra.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from routing_factories import MapBuilder

from kamchatka import api
from kamchatka.api import RouteService, create_server
from kamchatka.errors import InconclusiveSearchError, StateLimitExceeded
from kamchatka.graph import RoadGraph, load_graph
from kamchatka.hgs import (
    FleetPlan,
    FleetPlanStatus,
    HgsBudget,
    HgsUnavailableError,
    VehiclePlan,
    VehiclePlanStep,
)
from kamchatka.hgs_khabarovsk_demo import DEPOT, KHV_TASKS
from kamchatka.model import Direction, SpanRef, TravelMode

MAP_PATH = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"
REAL_WAY = 27242767


# --------------------------------------------------------------------- harness


@contextmanager
def running_server(service: RouteService) -> Iterator[str]:
    """Start the API on a free loopback port and yield its base URL."""
    server = create_server(service, port=0)
    host, port = server.server_address[:2]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _request(
    base: str,
    method: str,
    path: str,
    *,
    data: bytes | None = None,
) -> tuple[int, bytes, str]:
    headers = (
        {"Content-Type": "application/json; charset=utf-8"}
        if data is not None
        else {}
    )
    request = urllib.request.Request(
        base + path, data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return (
                response.status,
                response.read(),
                response.headers.get("Content-Type", ""),
            )
    except urllib.error.HTTPError as error:
        return error.code, error.read(), error.headers.get("Content-Type", "")


def _get_json(base: str, path: str) -> tuple[int, object]:
    status, body, _ = _request(base, "GET", path)
    return status, json.loads(body.decode("utf-8"))


def _post_json(base: str, path: str, payload: object) -> tuple[int, object]:
    status, body, _ = _request(
        base, "POST", path, data=json.dumps(payload).encode("utf-8")
    )
    return status, json.loads(body.decode("utf-8"))


@pytest.fixture(scope="session")
def real_service() -> RouteService:
    return RouteService(load_graph(MAP_PATH, strict_restrictions=True))


# --------------------------------------------------------------- synthetic maps


def one_way_chain() -> RoadGraph:
    return RoadGraph(
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(1, 2),
        )
        .way(
            2,
            [(0.001, 0.0), (0.002, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(2, 3),
        )
        .build()
    )


def _fake_complete_plan() -> FleetPlan:
    steps = (
        VehiclePlanStep(
            TravelMode.TRANSIT, SpanRef(REAL_WAY, 0, 1), None, 1000, 2_000_000
        ),
        VehiclePlanStep(
            TravelMode.SERVICE, SpanRef(REAL_WAY, 1, 2), "khv-1", 2000, 3_000_000
        ),
        VehiclePlanStep(
            TravelMode.TRANSIT, SpanRef(REAL_WAY, 2, 3), None, 3000, 4_000_000
        ),
    )
    duration_us = sum(step.duration_us for step in steps)
    distance_mm = sum(step.distance_mm for step in steps)
    vehicle = VehiclePlan(
        "plow-01", ("khv-1",), steps, distance_mm, duration_us
    )
    return FleetPlan(
        status=FleetPlanStatus.COMPLETE,
        vehicles=(vehicle,),
        makespan_us=duration_us,
        seed=42,
        budget=HgsBudget(max_iterations=80),
        message=None,
        pyvrp_version="0.12.2",
    )


# -------------------------------------------------------- step coordinates


def graph_slice(
    coordinates: tuple[tuple[float, float], ...], start: int, stop: int
) -> list[list[float]]:
    return [[float(lon), float(lat)] for lon, lat in coordinates[start:stop]]


def test_step_coordinates_follow_travel_direction() -> None:
    graph = RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)])
        .build()
    )
    forward_step = VehiclePlanStep(
        TravelMode.TRANSIT, SpanRef(1, 0, 2), None, 0, 0
    )
    reverse_step = VehiclePlanStep(
        TravelMode.TRANSIT, SpanRef(1, 2, 0), None, 0, 0
    )

    forward = api._fleet_step_coordinates(graph, forward_step)
    reverse = api._fleet_step_coordinates(graph, reverse_step)

    assert forward == graph_slice(graph.get_way(1).coordinates, 0, 3)
    assert reverse == list(reversed(forward))


# ----------------------------------------------------------------- unavailability


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (InconclusiveSearchError(relation_id=7, reason="ambiguous"), "inconclusive_search"),
        (StateLimitExceeded(limit=10), "state_limit_exceeded"),
    ],
)
def test_search_errors_are_not_plan_failures(
    monkeypatch: pytest.MonkeyPatch,
    real_service: RouteService,
    error: Exception,
    code: str,
) -> None:
    def fake_plan(*args: object, **kwargs: object) -> FleetPlan:
        raise error

    monkeypatch.setattr(api, "plan_fleet", fake_plan)
    request_body = {
        "map_sha256": real_service.graph.map_sha256,
        "depot": {"way_id": DEPOT.way_id, "vertex_index": DEPOT.vertex_index},
        "tasks": [
            {"way_id": REAL_WAY, "from_vertex": 0, "to_vertex": 1},
            {"way_id": REAL_WAY, "from_vertex": 1, "to_vertex": 2},
        ],
    }
    with running_server(real_service) as base:
        status, payload = _post_json(base, "/api/fleet/plan", request_body)

    assert status == 422
    assert payload["error"]["code"] == code
    assert "no_plan" not in json.dumps(payload)


# ------------------------------------------------------------------ surface misc


def test_page_opens_in_manual_mode(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, body, _ = _request(base, "GET", "/")

    assert status == 200
    text = body.decode("utf-8")
    # The manual scenario is the default surface: its controls and panel are
    # visible immediately, while the route toolbar starts hidden.
    assert 'id="mode-manual" class="active"' in text
    assert 'id="mode-route"' in text
    assert 'id="pick-depot"' in text
    assert 'id="add-span"' in text
    assert 'id="manual-calculate"' in text
    assert 'id="manual-panel"' in text
    assert 'id="manual-panel" hidden' not in text
    assert 'id="manual-controls" hidden' not in text
    assert 'id="route-controls" hidden' in text
    # The fixed web demo is gone from the page.
    assert 'id="show-fleet"' not in text
    assert "Показать план уборки" not in text
    # The plan panel is still used to show a manual plan's legend.
    assert 'id="fleet-panel"' in text


def test_fixed_demo_endpoint_is_gone(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        post_status, post_body = _post_json(base, "/api/fleet/demo", {})
        get_status, get_body = _get_json(base, "/api/fleet/demo")

    assert post_status == 404
    assert get_status == 404
    assert post_body["error"]["code"] == "not_found"
    assert get_body["error"]["code"] == "not_found"


def test_route_mode_endpoint_still_works(real_service: RouteService) -> None:
    request_body = {
        "profile_id": "snowplow",
        "start": {"way_id": REAL_WAY, "vertex_index": 0},
        "finish": {"way_id": REAL_WAY, "vertex_index": 1},
    }
    with running_server(real_service) as base:
        status, route = _post_json(base, "/api/route", request_body)

    assert status == 200
    assert route["status"] == "complete"
    assert route["distance_m"] == pytest.approx(53.74, abs=0.01)


def test_wrong_method_is_rejected(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, payload = _get_json(base, "/api/fleet/plan")

    assert status == 405
    assert payload["error"]["code"] == "method_not_allowed"


# ------------------------------------------------------- manual plan endpoint

PINNED_DEPOT = {"way_id": DEPOT.way_id, "vertex_index": DEPOT.vertex_index}
PINNED_TASKS = [
    {"way_id": REAL_WAY, "from_vertex": 0, "to_vertex": 1},
    {"way_id": REAL_WAY, "from_vertex": 1, "to_vertex": 2},
]


def _manual_payload(
    sha: str,
    depot: object,
    tasks: object,
) -> dict[str, object]:
    return {"map_sha256": sha, "depot": depot, "tasks": tasks}


def _no_plan(message: str) -> FleetPlan:
    return FleetPlan(
        status=FleetPlanStatus.NO_PLAN,
        vehicles=(),
        makespan_us=None,
        seed=42,
        budget=HgsBudget(max_iterations=80),
        message=message,
        pyvrp_version=None,
    )


def test_manual_plan_runs_on_loaded_graph_with_ordered_tasks(
    monkeypatch: pytest.MonkeyPatch, real_service: RouteService
) -> None:
    captured: dict[str, object] = {}

    def fake_plan(
        graph: RoadGraph,
        vehicles: object,
        depot: object,
        tasks: object,
        *,
        budget: HgsBudget | None = None,
        seed: int = 0,
    ) -> FleetPlan:
        captured["graph"] = graph
        captured["vehicles"] = tuple(vehicle.id for vehicle in vehicles)
        captured["depot"] = depot
        captured["tasks"] = tuple((task.task_id, task.span) for task in tasks)
        captured["seed"] = seed
        captured["iterations"] = None if budget is None else budget.max_iterations
        return _fake_complete_plan()

    monkeypatch.setattr(api, "plan_fleet", fake_plan)
    payload = _manual_payload(
        real_service.graph.map_sha256, PINNED_DEPOT, PINNED_TASKS
    )
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 200
    assert body["status"] == "complete"
    assert captured["graph"] is real_service.graph
    assert captured["vehicles"] == ("tractor-01", "plow-01")
    assert captured["depot"] == DEPOT
    assert captured["seed"] == 42
    assert captured["iterations"] == 80
    assert [task_id for task_id, _ in captured["tasks"]] == ["task-1", "task-2"]
    assert [span for _, span in captured["tasks"]] == [
        SpanRef(REAL_WAY, 0, 1),
        SpanRef(REAL_WAY, 1, 2),
    ]


def test_manual_plan_refuses_stale_map_before_hgs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = RouteService(one_way_chain())
    calls: list[object] = []

    def boom(*args: object, **kwargs: object) -> FleetPlan:
        calls.append((args, kwargs))
        raise AssertionError("plan_fleet must not run on a stale map")

    monkeypatch.setattr(api, "plan_fleet", boom)
    payload = _manual_payload(
        "deadbeef",
        {"way_id": 1, "vertex_index": 0},
        [{"way_id": 1, "from_vertex": 0, "to_vertex": 1}],
    )
    with running_server(service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 409
    assert body["error"]["code"] == "map_mismatch"
    assert body["error"]["message"]
    assert calls == []


@pytest.mark.parametrize("count", [0, 6])
def test_manual_plan_rejects_out_of_range_task_counts(
    monkeypatch: pytest.MonkeyPatch, real_service: RouteService, count: int
) -> None:
    calls: list[object] = []

    def boom(*args: object, **kwargs: object) -> FleetPlan:
        calls.append((args, kwargs))
        raise AssertionError("plan_fleet must not run for an invalid task count")

    monkeypatch.setattr(api, "plan_fleet", boom)
    spans = [
        {"way_id": REAL_WAY, "from_vertex": index, "to_vertex": index + 1}
        for index in range(count)
    ]
    payload = _manual_payload(
        real_service.graph.map_sha256, PINNED_DEPOT, spans
    )
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 400
    assert body["error"]["code"] == "invalid_plan_request"
    assert str(count) in body["error"]["message"]
    assert calls == []


def test_manual_plan_task_ids_are_stable_for_the_same_request(
    monkeypatch: pytest.MonkeyPatch, real_service: RouteService
) -> None:
    seen: list[tuple[str, ...]] = []

    def fake_plan(
        graph: RoadGraph,
        vehicles: object,
        depot: object,
        tasks: object,
        *,
        budget: HgsBudget | None = None,
        seed: int = 0,
    ) -> FleetPlan:
        seen.append(tuple(task.task_id for task in tasks))
        return _no_plan("no verified plan")

    monkeypatch.setattr(api, "plan_fleet", fake_plan)
    payload = _manual_payload(
        real_service.graph.map_sha256,
        PINNED_DEPOT,
        [
            {"way_id": REAL_WAY, "from_vertex": 0, "to_vertex": 2},
            {"way_id": REAL_WAY, "from_vertex": 4, "to_vertex": 5},
        ],
    )
    with running_server(real_service) as base:
        first_status, first_body = _post_json(base, "/api/fleet/plan", payload)
        second_status, second_body = _post_json(base, "/api/fleet/plan", payload)

    assert first_status == 200
    assert second_status == 200
    assert first_body == {"status": "no_plan", "message": "no verified plan"}
    assert second_body == first_body
    assert seen[0] == seen[1] == ("task-1", "task-2")


@pytest.mark.parametrize(
    ("depot", "tasks"),
    [
        ({"way_id": 999_999_999, "vertex_index": 0}, PINNED_TASKS),
        ({"way_id": REAL_WAY, "vertex_index": 999}, PINNED_TASKS),
        (PINNED_DEPOT, [{"way_id": 999_999_999, "from_vertex": 0, "to_vertex": 1}]),
        (PINNED_DEPOT, [{"way_id": REAL_WAY, "from_vertex": 0, "to_vertex": 999}]),
        (PINNED_DEPOT, [{"way_id": REAL_WAY, "from_vertex": 1, "to_vertex": 1}]),
    ],
    ids=["depot-unknown-way", "depot-vertex-range", "task-unknown-way",
         "task-vertex-range", "task-same-vertex"],
)
def test_manual_plan_rejects_invalid_references(
    monkeypatch: pytest.MonkeyPatch,
    real_service: RouteService,
    depot: object,
    tasks: object,
) -> None:
    calls: list[object] = []

    def boom(*args: object, **kwargs: object) -> FleetPlan:
        calls.append((args, kwargs))
        raise AssertionError("plan_fleet must not run on an invalid reference")

    monkeypatch.setattr(api, "plan_fleet", boom)
    payload = _manual_payload(real_service.graph.map_sha256, depot, tasks)
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 400
    assert body["error"]["code"] == "invalid_plan_request"
    assert calls == []


def test_manual_plan_rejects_forbidden_direction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = RouteService(one_way_chain())
    calls: list[object] = []

    def boom(*args: object, **kwargs: object) -> FleetPlan:
        calls.append((args, kwargs))
        raise AssertionError("plan_fleet must not run on a forbidden direction")

    monkeypatch.setattr(api, "plan_fleet", boom)
    payload = _manual_payload(
        service.graph.map_sha256,
        {"way_id": 1, "vertex_index": 0},
        [{"way_id": 1, "from_vertex": 1, "to_vertex": 0}],
    )
    with running_server(service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 400
    assert body["error"]["code"] == "invalid_plan_request"
    assert "direction" in body["error"]["message"].lower()
    assert calls == []


def test_manual_plan_second_request_uses_the_updated_task_list(
    monkeypatch: pytest.MonkeyPatch, real_service: RouteService
) -> None:
    seen: list[tuple[tuple[str, SpanRef], ...]] = []

    def fake_plan(
        graph: RoadGraph,
        vehicles: object,
        depot: object,
        tasks: object,
        *,
        budget: HgsBudget | None = None,
        seed: int = 0,
    ) -> FleetPlan:
        seen.append(tuple((task.task_id, task.span) for task in tasks))
        return _fake_complete_plan()

    monkeypatch.setattr(api, "plan_fleet", fake_plan)
    two_tasks = [
        {"way_id": REAL_WAY, "from_vertex": 0, "to_vertex": 1},
        {"way_id": REAL_WAY, "from_vertex": 2, "to_vertex": 3},
    ]
    one_task = [{"way_id": REAL_WAY, "from_vertex": 2, "to_vertex": 3}]
    with running_server(real_service) as base:
        first_status, _ = _post_json(
            base,
            "/api/fleet/plan",
            _manual_payload(real_service.graph.map_sha256, PINNED_DEPOT, two_tasks),
        )
        second_status, _ = _post_json(
            base,
            "/api/fleet/plan",
            _manual_payload(real_service.graph.map_sha256, PINNED_DEPOT, one_task),
        )

    assert first_status == 200
    assert second_status == 200
    assert [task_id for task_id, _ in seen[0]] == ["task-1", "task-2"]
    assert [task_id for task_id, _ in seen[1]] == ["task-1"]
    assert seen[1][0][1] == SpanRef(REAL_WAY, 2, 3)


def test_manual_plan_reports_missing_pyvrp(
    monkeypatch: pytest.MonkeyPatch, real_service: RouteService
) -> None:
    def fake_plan(*args: object, **kwargs: object) -> FleetPlan:
        raise HgsUnavailableError("PyVRP is not installed")

    monkeypatch.setattr(api, "plan_fleet", fake_plan)
    payload = _manual_payload(
        real_service.graph.map_sha256, PINNED_DEPOT, PINNED_TASKS
    )
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 501
    assert body["error"]["code"] == "hgs_unavailable"


def test_manual_plan_keeps_no_plan_separate_from_input_errors(
    monkeypatch: pytest.MonkeyPatch, real_service: RouteService
) -> None:
    def fake_plan(*args: object, **kwargs: object) -> FleetPlan:
        return _no_plan("no verified plan within the budget")

    monkeypatch.setattr(api, "plan_fleet", fake_plan)
    payload = _manual_payload(
        real_service.graph.map_sha256, PINNED_DEPOT, PINNED_TASKS
    )
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 200
    assert body == {
        "status": "no_plan",
        "message": "no verified plan within the budget",
    }
    assert "error" not in body


def test_map_document_publishes_the_map_sha256(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, document = _get_json(base, "/api/map")

    assert status == 200
    assert document["map_sha256"] == real_service.graph.map_sha256
    assert "center" in document
    assert "bbox" in document
    assert "ways" in document


def test_real_manual_plan_matches_the_pinned_run(real_service: RouteService) -> None:
    pytest.importorskip("pyvrp")
    payload = _manual_payload(
        real_service.graph.map_sha256,
        PINNED_DEPOT,
        [
            {
                "way_id": task.span.way_id,
                "from_vertex": task.span.from_vertex,
                "to_vertex": task.span.to_vertex,
            }
            for task in KHV_TASKS
        ],
    )
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 200
    assert body["status"] == "complete"
    assert body["makespan_s"] == pytest.approx(116.26, abs=1.0)

    covered: list[str] = []
    for vehicle in body["vehicles"]:
        covered.extend(vehicle["task_ids"])
    assert sorted(covered) == ["task-1", "task-2", "task-3", "task-4"]
    assert len(covered) == len(set(covered))


def test_real_manual_plan_builds_from_depot_and_two_spans(
    real_service: RouteService,
) -> None:
    """A depot plus two ordered spans still plans end to end after the demo removal."""
    pytest.importorskip("pyvrp")
    payload = _manual_payload(
        real_service.graph.map_sha256, PINNED_DEPOT, PINNED_TASKS
    )
    with running_server(real_service) as base:
        status, body = _post_json(base, "/api/fleet/plan", payload)

    assert status == 200
    assert body["status"] == "complete"
    assert body["makespan_s"] > 0
    assert body["depot"]["way_id"] == REAL_WAY
    assert body["depot"]["vertex_index"] == DEPOT.vertex_index

    covered: list[str] = []
    for vehicle in body["vehicles"]:
        covered.extend(vehicle["task_ids"])
    assert sorted(covered) == ["task-1", "task-2"]
