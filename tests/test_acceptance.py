"""Consolidated acceptance checks for the guide's "критерии приёмки" (§8).

Each test names the criterion it covers and exercises the HTTP API end to end on
a tiny synthetic map. Criteria that need a real browser (the "five minute"
walkthrough), a real navigator (opening GPX), a populated fleet on a real city,
or Docker are covered elsewhere or are environment-blocked; this module keeps
the ones that can be asserted deterministically without heavy fixtures:

* health probe is live;
* a route starts on the chosen base and ends on the chosen finish;
* one-way roads are never driven against;
* GeoJSON, CSV and GPX exports are well formed;
* an asynchronous job reaches ``done``;
* two runs are repeatable;
* no hauling trip exceeds the truck body (mode B, skipped without PyVRP).
"""

from __future__ import annotations

import importlib.util
import json
import threading
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from routing_factories import MapBuilder

from kamchatka.api import RouteService, create_server
from kamchatka.export import CSV_HEADER, GPX_NAMESPACE
from kamchatka.graph import RoadGraph
from kamchatka.model import Direction

PYVRP_INSTALLED = importlib.util.find_spec("pyvrp") is not None

START = {"way_id": 1, "vertex_index": 0}
FINISH = {"way_id": 1, "vertex_index": 2}


# --------------------------------------------------------------------- harness


def straight_graph(*, direction: Direction = Direction.BOTH) -> RoadGraph:
    """A short line through three nodes; ``BOTH`` also serves hauling tests."""
    return RoadGraph(
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)],
            direction=direction,
            osm_nodes=(1, 2, 3),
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
) -> tuple[int, str, bytes]:
    headers = (
        {"Content-Type": "application/json; charset=utf-8"} if data is not None else {}
    )
    request = urllib.request.Request(
        base + path, data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return (
                response.status,
                response.headers.get("Content-Type", ""),
                response.read(),
            )
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type", ""), error.read()


def _get_json(base: str, path: str) -> tuple[int, object]:
    status, _content_type, body = _request(base, "GET", path)
    return status, json.loads(body.decode("utf-8"))


def _post_json(base: str, path: str, payload: object) -> tuple[int, object]:
    status, _content_type, body = _request(
        base, "POST", path, data=json.dumps(payload).encode("utf-8")
    )
    return status, json.loads(body.decode("utf-8"))


@pytest.fixture()
def service() -> RouteService:
    return RouteService(straight_graph())


def _route_payload() -> dict[str, object]:
    return {"profile_id": "snowplow", "start": START, "finish": FINISH}


# --------------------------------------------------------------------- checks


def test_criterion_health_is_live(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _get_json(base, "/health")

    assert status == 200
    assert body == {"status": "ok"}


def test_criterion_route_starts_and_finishes_where_chosen(
    service: RouteService,
) -> None:
    with running_server(service) as base:
        status, body = _post_json(base, "/api/route", _route_payload())

    assert status == 200
    assert body["status"] == "complete"
    coordinates = body["coordinates"]
    assert coordinates[0] == [0.0, 0.0]  # the chosen start vertex
    assert coordinates[-1] == [0.002, 0.0]  # the chosen finish vertex


def test_criterion_oneway_is_never_driven_against() -> None:
    service = RouteService(straight_graph(direction=Direction.FORWARD))
    payload = {
        "profile_id": "snowplow",
        "start": FINISH,
        "finish": START,
    }

    with running_server(service) as base:
        status, body = _post_json(base, "/api/route", payload)

    assert status == 200
    assert body["status"] == "no_route"


def test_criterion_exports_are_well_formed(service: RouteService) -> None:
    payload = _route_payload()
    with running_server(service) as base:
        geo_status, geo_type, geo_body = _request(
            base,
            "POST",
            "/api/export",
            data=json.dumps({**payload, "format": "geojson"}).encode("utf-8"),
        )
        csv_status, csv_type, csv_body = _request(
            base,
            "POST",
            "/api/export",
            data=json.dumps({**payload, "format": "csv"}).encode("utf-8"),
        )
        gpx_status, gpx_type, gpx_body = _request(
            base,
            "POST",
            "/api/export",
            data=json.dumps({**payload, "format": "gpx"}).encode("utf-8"),
        )

    assert geo_status == 200
    assert geo_type == "application/geo+json"
    assert json.loads(geo_body.decode("utf-8"))["type"] == "FeatureCollection"

    assert csv_status == 200
    assert csv_type == "text/csv; charset=utf-8"
    assert csv_body.decode("utf-8").splitlines()[0] == ",".join(CSV_HEADER)

    assert gpx_status == 200
    assert gpx_type == "application/gpx+xml"
    root = ET.fromstring(gpx_body)
    assert root.findall(f"{{{GPX_NAMESPACE}}}trk")


def test_criterion_job_runs_to_done(service: RouteService) -> None:
    payload = _route_payload()
    with running_server(service) as base:
        _route_status, expected = _post_json(base, "/api/route", payload)
        submit_status, submitted = _post_json(base, "/api/jobs", payload)
        assert submit_status == 200
        job_id = submitted["job_id"]

        status = "queued"
        for _ in range(500):
            _job_status, snapshot = _get_json(base, f"/api/jobs/{job_id}")
            status = snapshot["status"]
            if status in {"done", "failed", "cancelled"}:
                break
        else:  # pragma: no cover - the tiny solve always finishes fast
            pytest.fail(f"job {job_id} did not finish: {snapshot!r}")

    assert status == "done"
    assert service.jobs.result(job_id) == expected


def test_criterion_two_runs_are_repeatable(service: RouteService) -> None:
    with running_server(service) as base:
        _first_status, first = _post_json(base, "/api/route", _route_payload())
        _second_status, second = _post_json(base, "/api/route", _route_payload())

    assert first == second


@pytest.mark.skipif(not PYVRP_INSTALLED, reason="PyVRP is not installed")
def test_criterion_hauling_never_exceeds_the_body(service: RouteService) -> None:
    graph = service._graph
    payload = {
        "map_sha256": graph.map_sha256,
        "depot": {"way_id": 1, "vertex_index": 0},
        "piles": [{"pile_id": "p1", "way_id": 1, "vertex_index": 1, "volume_m3": 50.0}],
        "dumps": [{"dump_id": "d1", "way_id": 1, "vertex_index": 2}],
        "trucks": [
            {
                "truck_id": "tipper",
                "transit_speed_kmh": 30,
                "capacity_m3": 20,
            }
        ],
        "seed": 0,
    }

    with running_server(service) as base:
        status, body = _post_json(base, "/api/haul", payload)

    assert status == 200
    assert body["status"] == "complete"
    assert body["total_volume_m3"] == pytest.approx(50.0)
    for vehicle in body["vehicles"]:
        for trip in vehicle["trips"]:
            assert trip["load_m3"] <= vehicle["capacity_m3"] + 1e-9
