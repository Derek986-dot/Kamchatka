"""Tests for the ``/api/haul`` mode B endpoint.

The same lightweight HTTP harness as ``test_api_jobs`` runs a tiny eastbound
line so every hauling request finishes in milliseconds. Planning checks are
skipped without PyVRP; the request-validation checks always run because
:func:`kamchatka.haul.plan_haul` validates its inputs before importing PyVRP.
"""

from __future__ import annotations

import importlib.util
import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from routing_factories import MapBuilder

from kamchatka.api import RouteService, create_server
from kamchatka.graph import RoadGraph

PYVRP_INSTALLED = importlib.util.find_spec("pyvrp") is not None

DEPOT = {"way_id": 1, "vertex_index": 0}
PILE = {"way_id": 1, "vertex_index": 1}
NEAR_DUMP = {"way_id": 1, "vertex_index": 2}
FAR_DUMP = {"way_id": 1, "vertex_index": 3}


def line_graph() -> RoadGraph:
    """A straight two-way line with four vertices at ~0/111/222/444 m."""
    return RoadGraph(
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0), (0.004, 0.0)],
            osm_nodes=(1, 2, 3, 4),
        )
        .build()
    )


@contextmanager
def running_server(service: RouteService) -> Iterator[str]:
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
    base: str, method: str, path: str, *, data: bytes | None = None
) -> tuple[int, object]:
    headers = (
        {"Content-Type": "application/json; charset=utf-8"} if data is not None else {}
    )
    request = urllib.request.Request(
        base + path, data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def _get(base: str, path: str) -> tuple[int, object]:
    return _request(base, "GET", path)


def _post(base: str, path: str, payload: object) -> tuple[int, object]:
    return _request(base, "POST", path, data=json.dumps(payload).encode("utf-8"))


def _payload(service: RouteService, **overrides: object) -> dict[str, object]:
    graph = service._graph
    payload: dict[str, object] = {
        "map_sha256": graph.map_sha256,
        "depot": DEPOT,
        "piles": [{"pile_id": "p1", **PILE, "volume_m3": 50.0}],
        "dumps": [{"dump_id": "near", **NEAR_DUMP, "unload_seconds": 300}],
        "trucks": [
            {
                "truck_id": "tipper",
                "transit_speed_kmh": 30,
                "capacity_m3": 20,
                "num_available": 1,
            }
        ],
        "seed": 0,
    }
    payload.update(overrides)
    return payload


@pytest.fixture()
def service() -> RouteService:
    return RouteService(line_graph())


# ------------------------------------------------------------------- planning


@pytest.mark.skipif(not PYVRP_INSTALLED, reason="PyVRP is not installed")
def test_haul_completes_and_reports_trips(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _post(base, "/api/haul", _payload(service))

    assert status == 200
    assert body["status"] == "complete"
    assert body["total_volume_m3"] == pytest.approx(50.0)
    assert body["trip_count"] == 3
    loads = [trip["load_m3"] for vehicle in body["vehicles"] for trip in vehicle["trips"]]
    assert sorted(loads) == pytest.approx([10.0, 20.0, 20.0])
    assert sum(loads) == pytest.approx(50.0)
    for vehicle in body["vehicles"]:
        for trip in vehicle["trips"]:
            assert trip["load_m3"] <= vehicle["capacity_m3"] + 1e-9
            assert trip["dump_id"] == "near"


@pytest.mark.skipif(not PYVRP_INSTALLED, reason="PyVRP is not installed")
def test_haul_prefers_the_nearest_dump(service: RouteService) -> None:
    payload = _payload(
        service,
        piles=[{"pile_id": "p1", **PILE, "volume_m3": 15.0}],
        dumps=[
            {"dump_id": "far", **FAR_DUMP},
            {"dump_id": "near", **NEAR_DUMP},
        ],
    )
    with running_server(service) as base:
        status, body = _post(base, "/api/haul", payload)

    assert status == 200
    assert body["status"] == "complete"
    dumps = {trip["dump_id"] for vehicle in body["vehicles"] for trip in vehicle["trips"]}
    assert dumps == {"near"}


@pytest.mark.skipif(PYVRP_INSTALLED, reason="PyVRP is installed")
def test_haul_requires_pyvrp(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _post(base, "/api/haul", _payload(service))

    assert status == 501
    assert body["error"]["code"] == "hgs_unavailable"


# --------------------------------------------------------------- validation


def test_haul_rejects_a_stale_map(service: RouteService) -> None:
    payload = _payload(service, map_sha256="deadbeef")

    with running_server(service) as base:
        status, body = _post(base, "/api/haul", payload)

    assert status == 409
    assert body["error"]["code"] == "map_mismatch"


@pytest.mark.parametrize(
    "overrides",
    [
        {"piles": []},
        {"dumps": []},
        {"trucks": []},
        {"map_sha256": ""},
        {"seed": True},
        {"max_reloads": -1},
    ],
)
def test_haul_rejects_invalid_requests(
    service: RouteService, overrides: dict[str, object]
) -> None:
    payload = _payload(service, **overrides)

    with running_server(service) as base:
        status, body = _post(base, "/api/haul", payload)

    assert status == 400
    assert body["error"]["code"] == "invalid_haul_request"


def test_haul_rejects_an_unknown_dump_reference(service: RouteService) -> None:
    payload = _payload(service, dumps=[{"dump_id": "x", "way_id": 9, "vertex_index": 0}])

    with running_server(service) as base:
        status, body = _post(base, "/api/haul", payload)

    assert status == 400
    assert body["error"]["code"] == "invalid_haul_request"


def test_haul_rejects_a_negative_volume(service: RouteService) -> None:
    payload = _payload(service, piles=[{"pile_id": "p1", **PILE, "volume_m3": -5.0}])

    with running_server(service) as base:
        status, body = _post(base, "/api/haul", payload)

    assert status == 400
    assert body["error"]["code"] == "invalid_haul_request"


def test_haul_rejects_get(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _get(base, "/api/haul")

    assert status == 405
    assert body["error"]["code"] == "method_not_allowed"
