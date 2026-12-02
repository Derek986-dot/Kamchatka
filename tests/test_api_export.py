"""Tests for the ``/api/export`` HTTP endpoint.

The real map snapshot is loaded once per session, so the endpoint is checked
against the same valid route that ``tests/test_api.py`` exercises.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from kamchatka.api import RouteService, create_server
from kamchatka.export import CSV_HEADER, GPX_NAMESPACE
from kamchatka.graph import load_graph

MAP_PATH = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"
REAL_WAY = 27242767
REAL_START = {"way_id": REAL_WAY, "vertex_index": 0}
REAL_FINISH = {"way_id": REAL_WAY, "vertex_index": 1}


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
        return (
            error.code,
            error.headers.get("Content-Type", ""),
            error.read(),
        )


def _post_export(base: str, payload: object) -> tuple[int, str, bytes]:
    return _request(
        base, "POST", "/api/export", data=json.dumps(payload).encode("utf-8")
    )


def _export_payload(**extra: object) -> dict[str, object]:
    return {
        "profile_id": "snowplow",
        "start": REAL_START,
        "finish": REAL_FINISH,
        **extra,
    }


@pytest.fixture(scope="session")
def real_service() -> RouteService:
    """One strict graph over the real snapshot, shared by every request."""
    graph = load_graph(MAP_PATH, strict_restrictions=True)
    return RouteService(graph)


# -------------------------------------------------------------------- exports


def test_export_geojson_returns_a_line_string(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, content_type, body = _post_export(base, _export_payload(format="geojson"))

    assert status == 200
    assert content_type == "application/geo+json"
    document = json.loads(body.decode("utf-8"))
    assert document["type"] == "FeatureCollection"
    geometries = [feature["geometry"]["type"] for feature in document["features"]]
    assert "LineString" in geometries


def test_export_gpx_returns_a_track(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, content_type, body = _post_export(base, _export_payload(format="gpx"))

    assert status == 200
    assert content_type == "application/gpx+xml"
    root = ET.fromstring(body)
    tracks = root.findall(f"{{{GPX_NAMESPACE}}}trk")
    assert len(tracks) == 1
    assert tracks[0].find(f"{{{GPX_NAMESPACE}}}trkseg") is not None


def test_export_csv_uses_the_export_header(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, content_type, body = _post_export(base, _export_payload(format="csv"))

    assert status == 200
    assert content_type == "text/csv; charset=utf-8"
    lines = body.decode("utf-8").splitlines()
    assert lines[0] == ",".join(CSV_HEADER)


def test_export_defaults_to_geojson(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, content_type, body = _post_export(base, _export_payload())

    assert status == 200
    assert content_type == "application/geo+json"
    assert json.loads(body.decode("utf-8"))["type"] == "FeatureCollection"


# --------------------------------------------------------------------- errors


def test_export_rejects_unknown_format(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, content_type, body = _post_export(base, _export_payload(format="svg"))

    assert status == 422
    assert content_type == "application/json; charset=utf-8"
    assert json.loads(body.decode("utf-8"))["error"]["code"] == "invalid_format"


def test_export_rejects_wrong_method(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, content_type, body = _request(base, "GET", "/api/export")

    assert status == 405
    assert content_type == "application/json; charset=utf-8"
    assert json.loads(body.decode("utf-8"))["error"]["code"] == "method_not_allowed"
