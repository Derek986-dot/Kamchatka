"""Tests for the minimal local HTTP API over ``solve_open_route``.

The real map snapshot is loaded once per session and every request reuses it.
Synthetic maps drive the error paths so the API can be checked for ``no_route``,
state-limit and strict-uncertainty separation without touching ``data/input``.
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

from kamchatka.api import DEMO_PROFILES, RouteService, create_server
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
) -> tuple[int, object]:
    headers = {"Content-Type": "application/json; charset=utf-8"} if data is not None else {}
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
    return _request(
        base, "POST", path, data=json.dumps(payload).encode("utf-8")
    )


def _post_raw(base: str, path: str, raw: bytes) -> tuple[int, object]:
    return _request(base, "POST", path, data=raw)


def route_payload(
    profile_id: str,
    start: dict[str, object],
    finish: dict[str, object],
) -> dict[str, object]:
    return {"profile_id": profile_id, "start": start, "finish": finish}


@pytest.fixture(scope="session")
def real_service() -> RouteService:
    """One strict graph over the real snapshot, shared by every request."""
    graph = load_graph(MAP_PATH, strict_restrictions=True)
    return RouteService(graph)


# --------------------------------------------------------------------- profiles


def test_profiles_endpoint_lists_two_distinct_vehicles(
    real_service: RouteService,
) -> None:
    with running_server(real_service) as base:
        status, body = _get(base, "/api/profiles")

    assert status == 200
    assert isinstance(body, list)
    assert len(body) == 2
    expected_fields = {"id", "name", "service_speed_kmh", "transit_speed_kmh"}
    for profile in body:
        assert set(profile) == expected_fields
        assert isinstance(profile["id"], str) and profile["id"]
        assert isinstance(profile["name"], str) and profile["name"]
        assert profile["service_speed_kmh"] > 0
        assert profile["transit_speed_kmh"] > 0
    assert [profile["id"] for profile in body] == [
        profile.id for profile in DEMO_PROFILES
    ]
    assert len({profile["transit_speed_kmh"] for profile in body}) == 2


def test_query_string_is_ignored(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, body = _get(base, "/api/profiles?verbose=1")

    assert status == 200
    assert isinstance(body, list)
    assert len(body) == 2


# ------------------------------------------------------------------ real routes


def test_real_route_is_complete(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, body = _post(
            base, "/api/route", route_payload("snowplow", REAL_START, REAL_FINISH)
        )

    assert status == 200
    assert body["status"] == "complete"
    assert body["distance_m"] == pytest.approx(53.74, abs=0.01)
    assert body["duration_s"] > 0
    coordinates = body["coordinates"]
    assert len(coordinates) == 2
    assert coordinates[0] == pytest.approx([135.0738661, 48.5032519], abs=1e-7)
    assert coordinates[1] == pytest.approx([135.0741263, 48.5037034], abs=1e-7)
    assert coordinates[0] != coordinates[1]


def test_profile_swaps_duration_but_not_geometry(
    real_service: RouteService,
) -> None:
    with running_server(real_service) as base:
        slow_status, slow = _post(
            base, "/api/route", route_payload("snowplow", REAL_START, REAL_FINISH)
        )
        fast_status, fast = _post(
            base, "/api/route", route_payload("rapid", REAL_START, REAL_FINISH)
        )

    assert (slow_status, fast_status) == (200, 200)
    assert slow["status"] == fast["status"] == "complete"
    assert slow["distance_m"] == fast["distance_m"]
    assert slow["coordinates"] == fast["coordinates"]
    assert slow["duration_s"] != fast["duration_s"]
    assert slow["duration_s"] > fast["duration_s"]


def test_same_vertex_returns_empty_route(real_service: RouteService) -> None:
    same = {"way_id": REAL_WAY, "vertex_index": 0}
    with running_server(real_service) as base:
        status, body = _post(
            base, "/api/route", route_payload("snowplow", same, same)
        )

    assert status == 200
    assert body == {
        "status": "complete",
        "distance_m": 0.0,
        "duration_s": 0.0,
        "coordinates": [],
    }


# ----------------------------------------------------------------- input errors


def test_unknown_profile_is_rejected(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        status, body = _post(
            base, "/api/route", route_payload("ghost", REAL_START, REAL_FINISH)
        )

    assert status == 400
    assert body["error"]["code"] == "unknown_profile"


@pytest.mark.parametrize(
    ("start", "finish"),
    [
        ({"way_id": True, "vertex_index": 0}, REAL_FINISH),
        ({"way_id": REAL_WAY + 0.5, "vertex_index": 0}, REAL_FINISH),
        ({"way_id": REAL_WAY, "vertex_index": "0"}, REAL_FINISH),
        ({"way_id": REAL_WAY, "vertex_index": True}, REAL_FINISH),
        ({"way_id": 999999, "vertex_index": 0}, REAL_FINISH),
        ({"way_id": REAL_WAY, "vertex_index": 999}, REAL_FINISH),
        ({"way_id": REAL_WAY}, REAL_FINISH),
        (None, REAL_FINISH),
        (REAL_START, {"way_id": 999999, "vertex_index": 0}),
    ],
)
def test_invalid_references_are_rejected(
    real_service: RouteService,
    start: object,
    finish: object,
) -> None:
    with running_server(real_service) as base:
        status, body = _post(
            base,
            "/api/route",
            {"profile_id": "snowplow", "start": start, "finish": finish},
        )

    assert status == 400
    assert body["error"]["code"] == "invalid_reference"


def test_malformed_json_is_rejected(real_service: RouteService) -> None:
    with running_server(real_service) as base:
        bad_status, bad_body = _post_raw(base, "/api/route", b"{not json")
        empty_status, empty_body = _post_raw(base, "/api/route", b"")

    assert bad_status == 400
    assert bad_body["error"]["code"] == "invalid_json"
    assert empty_status == 400
    assert empty_body["error"]["code"] == "invalid_json"


def test_non_object_and_missing_profile_are_rejected(
    real_service: RouteService,
) -> None:
    with running_server(real_service) as base:
        list_status, list_body = _post(base, "/api/route", [1, 2, 3])
        missing_status, missing_body = _post(
            base, "/api/route", {"start": REAL_START, "finish": REAL_FINISH}
        )

    assert list_status == 400
    assert list_body["error"]["code"] == "invalid_request"
    assert missing_status == 400
    assert missing_body["error"]["code"] == "invalid_request"


def test_unknown_endpoint_and_method_are_reported(
    real_service: RouteService,
) -> None:
    with running_server(real_service) as base:
        not_found_status, not_found = _get(base, "/api/unknown")
        wrong_method_status, wrong_method = _get(base, "/api/route")
        post_profiles_status, post_profiles = _post(base, "/api/profiles", {})

    assert not_found_status == 404
    assert not_found["error"]["code"] == "not_found"
    assert wrong_method_status == 405
    assert wrong_method["error"]["code"] == "method_not_allowed"
    assert post_profiles_status == 405
    assert post_profiles["error"]["code"] == "method_not_allowed"


# ------------------------------------------------------ search error separation


def one_way_chain() -> RoadGraph:
    return RoadGraph(
        MapBuilder()
        .way(
            1,
            [(0.0, 0.0), (0.001, 0.0)],
            direction=Direction.FORWARD,
            osm_nodes=(1, 2),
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


def test_synthetic_no_route_is_explicit() -> None:
    service = RouteService(one_way_chain())
    payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 1},
        {"way_id": 1, "vertex_index": 0},
    )
    with running_server(service) as base:
        status, body = _post(base, "/api/route", payload)

    assert status == 200
    assert body == {"status": "no_route"}
    assert "coordinates" not in body


def test_synthetic_state_limit_is_a_distinct_error() -> None:
    service = RouteService(one_way_chain(), limits=SolveLimits(max_states=1))
    payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 0},
        {"way_id": 1, "vertex_index": 1},
    )
    with running_server(service) as base:
        status, body = _post(base, "/api/route", payload)

    assert status == 422
    assert body["error"]["code"] == "state_limit_exceeded"


def test_synthetic_inconclusive_is_not_no_route() -> None:
    service = RouteService(ambiguous_only_via_graph())
    payload = route_payload(
        "snowplow",
        {"way_id": 1, "vertex_index": 0},
        {"way_id": 3, "vertex_index": 2},
    )
    with running_server(service) as base:
        status, body = _post(base, "/api/route", payload)

    assert status == 422
    assert body["error"]["code"] == "inconclusive_search"
    assert "200" in body["error"]["message"]
