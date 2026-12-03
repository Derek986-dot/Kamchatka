"""HTTP contract for the analytics policy preview (WP2, §2.8)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from shiftplan.analytics.reasons import CANONICAL_REASONS
from shiftplan.api.app import create_app
from shiftplan.domain.policy import validate_policy

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = REPO_ROOT / "data" / "examples" / "analytics_truck_detour.json"
PREVIEW = "/api/analytics/policy/preview"


@pytest.fixture()
def client() -> TestClient:
    with TestClient(create_app()) as test_client:
        return test_client


def _truck_detour() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_preview_truck_detour_builds_edges_and_examples(client: TestClient) -> None:
    payload = {
        "reviews": _truck_detour()["reviews"],
        "min_support": 1,
    }
    response = client.post(PREVIEW, json=payload)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["ok"] is True
    validate_policy(body["policy"])

    planned = body["policy"]["edges"]["101>102"]
    assert planned["travel_multiplier"] == pytest.approx(1.25)
    assert planned["priority_multiplier"] == pytest.approx(1.05)
    assert planned["evidence"]["planned_edges"] == ["101>102"]
    assert planned["evidence"]["actual_edges"] == ["101>103"]
    assert planned["evidence"]["reasons"] == {"wrong_street": 1}

    rows = body["edges"]
    assert len(rows) == 1
    row = rows[0]
    assert row["edge_id"] == "101>102"
    assert row["planned_edge_id"] == "101>102"
    assert row["actual_edge_id"] == "101>103"
    assert row["travel_before"] == 1.0
    assert row["travel_after"] == pytest.approx(1.25)
    assert row["priority_after"] == pytest.approx(1.05)
    assert row["explanation"].startswith("101>102: travel")

    examples = body["examples"]
    assert len(examples) == 1
    assert examples[0]["kind"] == "truck_detour"
    assert examples[0]["planned_edge_id"] == "101>102"
    assert examples[0]["actual_edge_id"] == "101>103"
    assert examples[0]["reason"] == "wrong_street"
    assert examples[0]["vehicle_id"] == "С-01"

    assert body["explanation"] == [row["explanation"]]


def test_preview_echoes_edge_ids_from_client(client: TestClient) -> None:
    """Preview не переводит контуры: клиентские ID возвращаются как есть."""
    payload = {
        "reviews": [
            {
                "edge_id": "way:W12",
                "event_type": "missing_pass",
                "reason": "traffic",
                "shift_id": "demo/1",
            }
        ],
        "min_support": 1,
    }
    body = client.post(PREVIEW, json=payload).json()
    assert "way:W12" in body["policy"]["edges"]
    assert body["policy"]["edges"]["way:W12"]["priority_multiplier"] > 1.0


def test_preview_normalizes_alias_reason(client: TestClient) -> None:
    payload = {
        "reviews": [
            {
                "edge_id": "A>B",
                "planned_edge_id": "A>B",
                "actual_edge_id": "A>C",
                "event_type": "deviation",
                "reason": "wrong_road",
            }
        ],
        "min_support": 1,
    }
    body = client.post(PREVIEW, json=payload).json()
    assert body["policy"]["edges"]["A>B"]["evidence"]["reasons"] == {"wrong_street": 1}
    assert body["examples"][0]["reason"] == "wrong_street"


def test_preview_rejects_unknown_reason(client: TestClient) -> None:
    payload = {"reviews": [{"edge_id": "A>B", "event_type": "deviation", "reason": "nonsense"}]}
    response = client.post(PREVIEW, json=payload)
    assert response.status_code == 400
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "invalid_request"


def test_preview_rejects_unknown_event_type(client: TestClient) -> None:
    payload = {"reviews": [{"edge_id": "A>B", "event_type": "teleport"}]}
    response = client.post(PREVIEW, json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_preview_min_support_filters_unsupported_edges(client: TestClient) -> None:
    payload = {
        "reviews": _truck_detour()["reviews"],
        "min_support": 2,
    }
    body = client.post(PREVIEW, json=payload).json()
    assert body["policy"]["edges"] == {}
    assert body["edges"] == []
    # Пример отклонения показывается независимо от порога подтверждений.
    assert len(body["examples"]) == 1


def test_preview_rejects_invalid_current_policy(client: TestClient) -> None:
    payload = {
        "reviews": [],
        "current_policy": {"version": "EP-x", "status": "approved", "edges": {}},
    }
    # schema_version отсутствует — допустимо; ломаем multiplier.
    payload["current_policy"]["edges"] = {"A": {"travel_multiplier": 0.01}}
    response = client.post(PREVIEW, json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_preview_rejects_bool_min_support(client: TestClient) -> None:
    # bool — подкласс int; `true` не должен приниматься как min_support=1.
    payload = {"reviews": [], "min_support": True}
    response = client.post(PREVIEW, json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


def test_get_reasons_returns_canonical_taxonomy(client: TestClient) -> None:
    response = client.get("/api/analytics/reasons")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert [item["code"] for item in body["reasons"]] == list(CANONICAL_REASONS)
    assert all(item["label"] for item in body["reasons"])
