"""`POST /api/plans/build` применяет утверждённую edge policy (WP2, §2.9)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from shiftplan.api.app import create_app

BUILD = "/api/plans/build"

pytestmark = pytest.mark.requires_hgs


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def _request(**extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "contractor_id": "mup",
        "plows": 1,
        "loaders": 1,
        "trucks": 1,
        "snow_cm": 4,
    }
    payload.update(extra)
    return payload


def _policy(*, status: str = "approved", edges: dict[str, Any] | None = None) -> dict:
    return {
        "schema_version": "shiftplan-edge-policy/1",
        "version": "EP-test",
        "status": status,
        "defaults": {},
        "edges": edges or {},
    }


def test_build_without_policy_is_not_applied(client: TestClient) -> None:
    response = client.post(BUILD, json=_request())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["edge_policy_applied"] is False
    assert body["edge_policy_version"] is None
    assert body["plan"]["vehicles"]


def test_build_with_candidate_policy_is_ignored(client: TestClient) -> None:
    base = client.post(BUILD, json=_request()).json()
    candidate = client.post(BUILD, json=_request(edge_policy=_policy(status="candidate"))).json()

    assert candidate["edge_policy_applied"] is False
    assert candidate["edge_policy_version"] is None
    # Кандидат не влияет на план: обе сборки завершаются и дают машины.
    assert base["plan"]["vehicles"]
    assert candidate["plan"]["vehicles"]


def test_build_with_approved_policy_marks_applied(client: TestClient) -> None:
    body = client.post(BUILD, json=_request(edge_policy=_policy())).json()
    assert body["edge_policy_applied"] is True
    assert body["edge_policy_version"] == "EP-test"
    assert body["plan"]["vehicles"]


def test_build_with_invalid_policy_is_400(client: TestClient) -> None:
    response = client.post(
        BUILD,
        json=_request(edge_policy=_policy(edges={"A": {"travel_multiplier": 0.01}})),
    )
    assert response.status_code == 400
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"
