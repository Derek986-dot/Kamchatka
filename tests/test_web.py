"""HTTP contract tests for the browser MVP, its assets and the map endpoint.

The real snapshot is loaded once per session; every request reuses that graph.
A synthetic graph proves the map endpoint and the solver share the same
``RoadGraph`` object, including when it was passed through ``--map``.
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
from kamchatka.exact import SolveLimits
from kamchatka.graph import RoadGraph, load_graph
from kamchatka.model import Direction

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
        with urllib.request.urlopen(request, timeout=30) as response:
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


def _post_raw(base: str, path: str, raw: bytes) -> tuple[int, object]:
    status, body, _ = _request(base, "POST", path, data=raw)
    return status, json.loads(body.decode("utf-8"))


def route_payload(
    profile_id: str,
    start: dict[str, object],
    finish: dict[str, object],
) -> dict[str, object]:
    return {"profile_id": profile_id, "start": start, "finish": finish}


@pytest.fixture(scope="session")
def real_service() -> RouteService:
    """One strict graph over the real snapshot, shared by every request."""
    return RouteService(load_graph(MAP_PATH, strict_restrictions=True))


# ----------------------------------------------------------------- synthetic maps


def one_way_chain() -> RoadGraph:
    """Two forward-only lines ``A -> B -> C`` sharing OSM nodes."""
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


def ambiguous_only_via_graph() -> RoadGraph:
    """``only_straight_on`` via way 2 that strict mode cannot disambiguate."""
    return RoadGraph(
        MapBuilder()
        .way(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=(1, 2))
        .way(
            2,
            [(0.001, 0.0), (0.002, 0.0), (0.003, 0.0)],
            osm_nodes=(2, 3, 4),
        )
        .way(
            3,
            [(0.002, 0.0), (0.002, 0.001), (0.003, 0.0)],
            osm_nodes=(3, 5, 4),
        )
        .restriction(200, "only_straight_on", from_way=1, to_way=3, via_way=2)
        .build(),
        strict_restrictions=True,
    )


# ------------------------------------------------------------------- page/assets


PAGE_MARKERS = (
    'id="map"',
    'id="pick-start"',
    'id="pick-finish"',
    'id="profile"',
    'id="calculate"',
    'id="status"',
    'id="result"',
)


def test_index_page_serves_the_browser_controls(
    real_service: RouteService,
) -> None:
    with running_server(real_service) as base:
        status, body, content_type = _request(base, "GET", "/")
        alias_status, alias_body, alias_type = _request(base, "GET", "/index.html")

    assert status == 200
    assert content_type.startswith("text/html")
    assert alias_status == 200
    assert alias_type.startswith("text/html")
    assert alias_body == body

    text = body.decode("utf-8")
    for marker in PAGE_MARKERS:
        assert marker in text
    assert "/static/app.js" in text
    assert "/static/app.css" in text


def test_static_assets_are_served(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        css_status, css_body, css_type = _request(base, "GET", "/static/app.css")
        js_status, js_body, js_type = _request(base, "GET", "/static/app.js")

    assert css_status == 200
    assert css_type.startswith("text/css")
    assert b"#map" in css_body
    assert js_status == 200
    assert js_type.startswith(("text/javascript", "application/javascript"))
    assert b"KamchatkaCore" in js_body


# ------------------------------------------------------------------------ map API


def test_map_endpoint_reuses_the_loaded_graph(
    real_service: RouteService,
) -> None:
    graph = real_service.graph
    with running_server(real_service) as base:
        status, body, content_type = _request(base, "GET", "/api/map")
        again_status, document = _get_json(base, "/api/map")

    assert status == 200
    assert content_type.startswith("application/json")
    assert again_status == 200
    assert document == json.loads(body.decode("utf-8"))
    assert isinstance(document, dict)

    ways = document["ways"]
    assert [way["way_id"] for way in ways] == list(graph.ways)
    assert all(isinstance(way["way_id"], int) for way in ways)

    documented = {way["way_id"]: way["vertices"] for way in ways}
    way = graph.get_way(REAL_WAY)
    vertices = documented[REAL_WAY]
    assert len(vertices) == way.vertex_count == 17
    for actual, expected in zip(vertices, way.coordinates, strict=True):
        assert actual == pytest.approx([expected[0], expected[1]], abs=1e-9)

    bbox = document["bbox"]
    assert bbox[0] < bbox[2]
    assert bbox[1] < bbox[3]
    assert document["center"] == pytest.approx(
        [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2]
    )


def test_map_and_solver_share_the_passed_graph() -> None:
    graph = one_way_chain()
    service = RouteService(graph)
    payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 0},
        {"way_id": 2, "vertex_index": 1},
    )
    with running_server(service) as base:
        map_status, document = _get_json(base, "/api/map")
        route_status, route = _post_json(base, "/api/route", payload)

    assert map_status == 200
    assert [way["way_id"] for way in document["ways"]] == [1, 2]
    assert route_status == 200
    assert route["status"] == "complete"
    assert len(route["coordinates"]) == 3


def test_main_loads_the_map_once_for_both_surfaces(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    graph = one_way_chain()
    loaded: list[tuple[Path, bool]] = []

    def fake_load(path: Path, *, strict_restrictions: bool = False) -> RoadGraph:
        loaded.append((Path(path), strict_restrictions))
        return graph

    captured: dict[str, object] = {}

    class DummyServer:
        def __init__(self, service: RouteService) -> None:
            captured["service"] = service
            self.server_address = ("127.0.0.1", 8000)

        def serve_forever(self) -> None:
            raise KeyboardInterrupt

        def server_close(self) -> None:
            captured["closed"] = True

    def fake_create_server(
        service: RouteService,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> DummyServer:
        captured["host"] = host
        captured["port"] = port
        return DummyServer(service)

    monkeypatch.setattr(api, "load_graph", fake_load)
    monkeypatch.setattr(api, "create_server", fake_create_server)

    map_path = tmp_path / "custom.geojson"
    result = api.main(["--map", str(map_path), "--port", "0"])

    assert result == 0
    assert loaded == [(map_path, True)]
    service = captured["service"]
    assert isinstance(service, RouteService)
    assert service.graph is graph
    assert captured["closed"] is True


# --------------------------------------------------------------- existing surface


def test_profiles_and_route_keep_their_format(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        profiles_status, profiles = _get_json(base, "/api/profiles")
        route_status, route = _post_json(
            base, "/api/route", route_payload("snowplow", REAL_START, REAL_FINISH)
        )

    assert profiles_status == 200
    assert [profile["id"] for profile in profiles] == ["snowplow", "rapid"]
    assert route_status == 200
    assert route["status"] == "complete"
    assert route["distance_m"] == pytest.approx(53.74, abs=0.01)
    assert len(route["coordinates"]) == 2


def test_browser_flow_over_http(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        page_status, page, _ = _request(base, "GET", "/")
        assert page_status == 200
        assert b'id="map"' in page

        map_status, document = _get_json(base, "/api/map")
        assert map_status == 200
        way = next(
            item for item in document["ways"] if item["way_id"] == REAL_WAY
        )
        start_vertex = way["vertices"][0]
        assert start_vertex == pytest.approx([135.0738661, 48.5032519], abs=1e-7)

        start = {"way_id": REAL_WAY, "vertex_index": 0}
        finish = {"way_id": REAL_WAY, "vertex_index": 1}
        durations: dict[str, float] = {}
        distances: list[float] = []
        geometries: list[list[list[float]]] = []
        for profile_id in ("snowplow", "rapid"):
            status, route = _post_json(
                base, "/api/route", route_payload(profile_id, start, finish)
            )
            assert status == 200
            assert route["status"] == "complete"
            assert route["distance_m"] == pytest.approx(53.74, abs=0.01)
            assert len(route["coordinates"]) == 2
            durations[profile_id] = route["duration_s"]
            distances.append(route["distance_m"])
            geometries.append(route["coordinates"])

        # Re-pick only the finish; the recorded start must stay the same.
        status, rerouted = _post_json(
            base,
            "/api/route",
            route_payload(
                "snowplow",
                start,
                {"way_id": REAL_WAY, "vertex_index": 2},
            ),
        )
        expected = real_service.graph.resolve_span(REAL_WAY, 0, 2).length_m

    assert durations["snowplow"] > durations["rapid"]
    assert distances[0] == distances[1]
    assert geometries[0] == geometries[1]
    assert status == 200
    assert rerouted["status"] == "complete"
    assert rerouted["distance_m"] == pytest.approx(expected, abs=0.05)
    assert len(rerouted["coordinates"]) == 3
    assert rerouted["coordinates"][0] == pytest.approx(start_vertex, abs=1e-7)


def test_same_points_return_an_empty_route(real_service: RouteService) -> None:
    same = {"way_id": REAL_WAY, "vertex_index": 0}
    with running_server(real_service) as base:
        status, route = _post_json(
            base, "/api/route", route_payload("snowplow", same, same)
        )

    assert status == 200
    assert route == {
        "status": "complete",
        "distance_m": 0.0,
        "duration_s": 0.0,
        "coordinates": [],
    }


def test_synthetic_no_route_is_explicit() -> None:
    service = RouteService(one_way_chain())
    payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 1},
        {"way_id": 1, "vertex_index": 0},
    )
    with running_server(service) as base:
        status, route = _post_json(base, "/api/route", payload)

    assert status == 200
    assert route == {"status": "no_route"}
    assert "coordinates" not in route


def test_search_errors_never_become_no_route() -> None:
    limited = RouteService(one_way_chain(), limits=SolveLimits(max_states=1))
    ambiguous = RouteService(ambiguous_only_via_graph())
    chain_payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 0},
        {"way_id": 1, "vertex_index": 1},
    )
    ambiguous_payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 0},
        {"way_id": 3, "vertex_index": 2},
    )
    with running_server(limited) as base:
        limit_status, limit_body = _post_json(base, "/api/route", chain_payload)
    with running_server(ambiguous) as base:
        unclear_status, unclear_body = _post_json(
            base, "/api/route", ambiguous_payload
        )

    assert (limit_status, limit_body["error"]["code"]) == (
        422,
        "state_limit_exceeded",
    )
    assert (unclear_status, unclear_body["error"]["code"]) == (
        422,
        "inconclusive_search",
    )
    assert "no_route" not in json.dumps(limit_body)
    assert "no_route" not in json.dumps(unclear_body)


def test_wrong_methods_are_rejected(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        page_status, page_body = _post_raw(base, "/", b"")
        map_status, map_body = _post_json(base, "/api/map", {})

    assert page_status == 405
    assert page_body["error"]["code"] == "method_not_allowed"
    assert map_status == 405
    assert map_body["error"]["code"] == "method_not_allowed"


def test_missing_static_file_is_reported(
    monkeypatch: pytest.MonkeyPatch,
    real_service: RouteService,
) -> None:
    monkeypatch.setattr(api, "_WEB_DIR", Path("does-not-exist"))
    with running_server(real_service) as base:
        status, body = _get_json(base, "/")

    assert status == 500
    assert body["error"]["code"] == "static_unavailable"
