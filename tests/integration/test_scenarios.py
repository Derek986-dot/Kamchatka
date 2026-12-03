"""End-to-end scenarios for the district HGS API and static demo data.

    PYTHONPATH=src python -m pytest tests/integration/test_scenarios.py -v

Plan building (``POST /api/plans/build``) runs the real HGS binary on the city
graph, so those tests are marked ``requires_hgs``. Endpoints served from static
artifacts (health, contractors, graph viewport, demo data, request validation)
run without the binary.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from shiftplan.api.app import create_app

BUILD = "/api/plans/build"


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def _post(client, body):
    return client.post(BUILD, json=body)


def _build(client, **payload):
    payload.setdefault("contractor_id", "mup")
    response = _post(client, payload)
    return response.status_code, response.json()


# ------------------------------------------------------------------- no HGS
def test_health_and_contractors(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    health = response.json()
    assert health["status"] == "ok"
    assert health["default_engine"] == "hgs"
    assert [engine["name"] for engine in health["engines"]] == ["hgs"]

    response = client.get("/api/contractors")
    assert response.status_code == 200
    contractors = response.json()["contractors"]
    assert len(contractors) == 3
    for contractor in contractors:
        assert len(contractor["district"]) == 4
        west, south, east, north = contractor["district"]
        assert west < east
        assert south < north


def test_graph_viewport(client: TestClient) -> None:
    response = client.get(
        "/api/maps/graph_city_data.js?format=geojson"
        "&bbox=158.55,53.00,158.65,53.05&max_edges=1&priority_max=2"
    )
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["features"]) == 1
    assert payload["truncated"]
    assert all(f["geometry"]["type"] == "LineString" for f in payload["features"])

    response = client.get(
        "/api/maps/graph_city_data.js?format=geojson"
        "&bbox=158.63,53.00,158.67,53.04&max_edges=5000&nodes=1"
    )
    assert response.status_code == 200
    assert any(f["geometry"]["type"] == "Point" for f in response.json()["features"])


def test_demo_endpoints(client: TestClient) -> None:
    response = client.get("/api/plans/demo")
    assert response.status_code == 200
    assert response.json()["plan"]["vehicles"]

    response = client.get("/api/analytics/demo")
    assert response.status_code == 200
    assert response.json()["demo"]["gps"]


def test_bad_graph_query(client: TestClient) -> None:
    for query in (
        "?format=geojson&bbox=1,2,3",
        "?format=geojson&bbox=158.72,53.06,158.60,53.0",
        "?format=geojson&bbox=158.6,53.0,158.62,53.02&simplify=abc",
    ):
        response = client.get("/api/maps/graph_city_data.js" + query)
        assert response.status_code == 400, query


def test_bad_payloads_before_engine(client: TestClient) -> None:
    """Validation that happens before the HGS availability check."""
    cases = [
        ({}, 404),
        ({"contractor_id": "nope"}, 404),
        ({"contractor_id": "mup", "bbox": [158.6, 53.0, 158.62]}, 400),
        ({"contractor_id": "mup", "bbox": [158.72, 53.06, 158.60, 53.0]}, 400),
        ({"contractor_id": "mup", "snow_cm": "толстый"}, 400),
        ({"contractor_id": "mup", "plows": 0}, 400),
        ({"contractor_id": "mup", "plows": 51}, 400),
        ({"contractor_id": "mup", "trucks": 0}, 400),
        ({"contractor_id": "mup", "trucks": 201}, 400),
        ({"contractor_id": "mup", "loaders": 0, "trucks": 4}, 400),
    ]
    for body, expected in cases:
        response = _post(client, body)
        assert response.status_code == expected, body


# ------------------------------------------------------------------- with HGS
@pytest.mark.requires_hgs
def test_build_contractor_with_hgs(client: TestClient) -> None:
    status, body = _build(client, contractor_id="mup", snow_cm=8)
    assert status == 200, body
    assert body["engine"] == "hgs"
    assert body["plan"]["vehicles"]
    assert body["plan"]["depot"]["node"] is not None
    assert body["plan"]["dump"]["polygon"]
    # У HGS-плана района нет GPS-телеметрии; API отвечает явной диагностикой.
    assert body["analytics"] is None
    assert body["diagnostics"][0]["code"] == "analytics_not_available"


@pytest.mark.requires_hgs
def test_bad_payloads_needing_hgs(client: TestClient) -> None:
    for body in (
        {"contractor_id": "mup", "ways_per_plow": 0},
        {"contractor_id": "mup", "ways_per_plow": 21},
    ):
        response = _post(client, body)
        assert response.status_code == 400, body

    response = _post(client, {"contractor_id": "mup", "bbox": [0, 0, 1, 1]})
    assert response.status_code == 422
