"""Tests for the health probe and the asynchronous solve endpoints.

The same HTTP harness as ``test_api.py`` is reused against a tiny synthetic map,
so every job finishes in milliseconds and nothing touches ``data/input``.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from routing_factories import MapBuilder

from kamchatka.api import RouteService, create_server
from kamchatka.graph import RoadGraph

START = {"way_id": 1, "vertex_index": 0}
FINISH = {"way_id": 1, "vertex_index": 2}
TERMINAL_STATUSES = {"done", "failed", "cancelled"}


# --------------------------------------------------------------------- harness


def straight_graph() -> RoadGraph:
    """A short two-way line: ``vertex 0 -> vertex 2`` is a two-edge solve."""
    return RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)], osm_nodes=(1, 2, 3))
        .build()
    )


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


def _wait_for_terminal(base: str, job_id: str, *, timeout: float = 5.0) -> dict:
    """Poll a job until it reaches a terminal status or the deadline expires."""
    deadline = time.monotonic() + timeout
    snapshot: dict = {}
    while time.monotonic() < deadline:
        status, body = _get(base, f"/api/jobs/{job_id}")
        assert status == 200
        assert isinstance(body, dict)
        snapshot = body
        if snapshot["status"] in TERMINAL_STATUSES:
            return snapshot
        time.sleep(0.01)
    raise AssertionError(f"job {job_id} did not finish in time: {snapshot!r}")


@pytest.fixture()
def service() -> RouteService:
    return RouteService(straight_graph())


def route_payload(
    profile_id: str,
    start: dict[str, object],
    finish: dict[str, object],
) -> dict[str, object]:
    return {"profile_id": profile_id, "start": start, "finish": finish}


# ---------------------------------------------------------------------- health


def test_health_reports_ok(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _get(base, "/health")

    assert status == 200
    assert body == {"status": "ok"}


def test_health_rejects_post(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _post(base, "/health", {})

    assert status == 405
    assert body["error"]["code"] == "method_not_allowed"


# ------------------------------------------------------------------------ jobs


def test_job_completes_and_matches_direct_route(service: RouteService) -> None:
    payload = route_payload("snowplow", START, FINISH)
    with running_server(service) as base:
        route_status, expected = _post(base, "/api/route", payload)
        submit_status, submitted = _post(base, "/api/jobs", payload)
        assert isinstance(submitted, dict)
        job_id = submitted["job_id"]
        snapshot = _wait_for_terminal(base, job_id)

    assert route_status == 200
    assert expected["status"] == "complete"
    assert submit_status == 200
    assert submitted["status"] == "queued"
    assert isinstance(job_id, str) and job_id
    assert set(snapshot) == {"job_id", "status", "progress", "best_cost", "error"}
    assert snapshot["job_id"] == job_id
    assert snapshot["status"] == "done"
    assert snapshot["progress"] == 1.0
    assert snapshot["error"] is None
    # The solve payload is kept by the manager rather than in this snapshot.
    assert service.jobs.result(job_id) == expected


def test_cancelling_a_finished_job_is_a_noop(service: RouteService) -> None:
    payload = route_payload("snowplow", START, FINISH)
    with running_server(service) as base:
        _, submitted = _post(base, "/api/jobs", payload)
        job_id = submitted["job_id"]
        _wait_for_terminal(base, job_id)
        status, body = _post(base, f"/api/jobs/{job_id}/cancel", {})

    assert status == 200
    assert body == {"job_id": job_id, "status": "done"}


def test_unknown_job_id_is_not_found(service: RouteService) -> None:
    with running_server(service) as base:
        status, body = _get(base, "/api/jobs/missing-job")
        cancel_status, cancel_body = _post(base, "/api/jobs/missing-job/cancel", {})

    assert status == 404
    assert body["error"]["code"] == "not_found"
    assert cancel_status == 404
    assert cancel_body["error"]["code"] == "not_found"


def test_wrong_method_is_reported(service: RouteService) -> None:
    with running_server(service) as base:
        get_jobs_status, get_jobs_body = _get(base, "/api/jobs")
        post_job_status, post_job_body = _post(base, "/api/jobs/missing-job", {})

    assert get_jobs_status == 405
    assert get_jobs_body["error"]["code"] == "method_not_allowed"
    assert post_job_status == 405
    assert post_job_body["error"]["code"] == "method_not_allowed"
