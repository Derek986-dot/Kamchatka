"""Smoke tests for the FastAPI skeleton and ``GET /api/health`` (T4.2/T4.3/T4.4)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import shiftplan
from shiftplan.api.app import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
HEALTH_KEYS = {
    "status",
    "api_version",
    "version",
    "default_engine",
    "engines",
    "excel",
    "ui",
    "graph",
    "max_body_mb",
}


@pytest.fixture()
def client() -> TestClient:
    with TestClient(create_app()) as test_client:
        return test_client


def test_health_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()

    assert set(body) >= HEALTH_KEYS
    assert body["status"] == "ok"
    assert body["api_version"] == "1"
    assert body["version"] == shiftplan.__version__
    assert body["default_engine"] == "swgi"

    engines = body["engines"]
    assert [engine["name"] for engine in engines] == ["swgi", "hgs", "lns"]
    assert engines[0]["available"] is True
    assert all(isinstance(engine["available"], bool) for engine in engines)

    assert isinstance(body["excel"], bool)
    assert isinstance(body["ui"], bool)
    assert body["graph"] in {"ready", "loading"}
    assert body["max_body_mb"] > 0

    assert response.headers.get("x-request-id")


def test_ui_matches_dist(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["ui"] is (REPO_ROOT / "web" / "dist" / "index.html").is_file()


def test_head_health_is_405_with_allow(client: TestClient) -> None:
    response = client.head("/api/health")
    assert response.status_code == 405
    allow = response.headers.get("allow", "")
    for method in ("GET", "POST", "OPTIONS"):
        assert method in allow


def test_unknown_api_path_is_404_envelope(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404

    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "not_found"
    assert body["error"]["request_id"]
    assert response.headers.get("x-request-id")


def test_request_id_is_propagated(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "test-request-id"})
    assert response.headers["x-request-id"] == "test-request-id"
    assert response.json()["status"] == "ok"
