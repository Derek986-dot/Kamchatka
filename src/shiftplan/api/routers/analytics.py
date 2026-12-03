"""Analytics policy preview endpoints (WP2).

The preview is stateless: it never writes to SQLite and does not require a
``ProtocolStore``. It turns operator reviews (edge + event + reason) into the
same edge-policy structure the planner consumes, plus a before/after view for
the SPA. Edge identifiers are echoed exactly as sent by the client: the demo
contour (``way:...``/``u>v``) and the snapshot contour (``E3``) are not
translated here.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body

from shiftplan.analytics.policy_explain import explain_edge_rule
from shiftplan.analytics.reasons import (
    CANONICAL_REASONS,
    REASON_ALIASES,
    normalize_reason,
    reason_choices,
)
from shiftplan.api.errors import ApiError
from shiftplan.domain.policy import PolicyError, build_edge_policy, rule, validate_policy

router = APIRouter(tags=["analytics"])

_KIND_BY_EVENT = {
    "missing_pass": "missing",
    "extra_pass": "extra",
    "deviation": "deviation",
}


def _validate_reason(value: Any) -> str:
    """Канонизировать причину; неизвестный код — 400 (не ``unknown``)."""
    if value is None:
        return "unknown"
    code = str(value).strip().lower()
    if not code:
        return "unknown"
    if code in CANONICAL_REASONS or code in REASON_ALIASES:
        return str(normalize_reason(code))
    raise ApiError(400, "invalid_request", f"неизвестная причина: {value!r}")


def _review_to_detail(review: dict[str, Any]) -> dict[str, Any] | None:
    event_type = str(review.get("event_type") or "")
    kind = _KIND_BY_EVENT.get(event_type)
    if kind is None:
        raise ApiError(400, "invalid_request", f"неизвестный event_type: {event_type!r}")
    reason = _validate_reason(review.get("reason"))
    planned = review.get("planned_edge_id") or review.get("edge_id")
    actual = review.get("actual_edge_id")
    if kind == "deviation":
        edge_id = planned
        actual_edge_id = actual or review.get("edge_id")
        role = "planned" if review.get("planned_edge_id") else "actual"
    elif kind == "extra":
        edge_id = review.get("edge_id") or actual
        actual_edge_id = actual or edge_id
        role = "actual"
    else:  # missing
        edge_id = review.get("edge_id") or planned
        actual_edge_id = None
        role = "planned"
    if not edge_id:
        return None
    return {
        "kind": kind,
        "role": role,
        "edge_id": str(edge_id),
        "actual_edge_id": str(actual_edge_id) if actual_edge_id else None,
        "reason": reason,
        "vehicle_id": review.get("vehicle_id"),
    }


def _reviews_to_signals(reviews: list[Any]) -> list[dict[str, Any]]:
    by_shift: dict[str, list[dict[str, Any]]] = {}
    for review in reviews:
        if not isinstance(review, dict):
            raise ApiError(400, "invalid_request", "каждый review должен быть объектом")
        detail = _review_to_detail(review)
        if detail is None:
            continue
        shift_id = str(review.get("shift_id") or "preview")
        by_shift.setdefault(shift_id, []).append(detail)
    return [{"shift_id": shift_id, "details": details} for shift_id, details in by_shift.items()]


def _examples(reviews: list[Any]) -> list[dict[str, Any]]:
    """Отклонения с плановым и фактическим ребром для карточек UI."""
    examples: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for review in reviews:
        if not isinstance(review, dict) or review.get("event_type") != "deviation":
            continue
        planned = review.get("planned_edge_id") or review.get("edge_id")
        actual = review.get("actual_edge_id")
        if not planned or not actual or str(planned) == str(actual):
            continue
        reason = _validate_reason(review.get("reason"))
        key = (str(planned), str(actual), reason)
        if key in seen:
            continue
        seen.add(key)
        vehicle = str(review.get("vehicle_id") or "")
        kind = (
            "truck_detour"
            if vehicle.startswith("С-") or vehicle.lower().startswith("truck")
            else "deviation"
        )
        examples.append(
            {
                "kind": kind,
                "vehicle_id": review.get("vehicle_id"),
                "planned_edge_id": str(planned),
                "actual_edge_id": str(actual),
                "planned_street": review.get("planned_street"),
                "actual_street": review.get("actual_street"),
                "reason": reason,
            }
        )
    return examples


def _edge_rows(policy: dict[str, Any], current_policy: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for edge_id, settings in sorted((policy.get("edges") or {}).items()):
        before = rule(current_policy, edge_id)
        evidence = settings.get("evidence") or {}
        planned = evidence.get("planned_edges") or []
        actual = evidence.get("actual_edges") or []
        rows.append(
            {
                "edge_id": edge_id,
                "planned_edge_id": planned[0] if planned else None,
                "actual_edge_id": actual[0] if actual else None,
                "travel_before": float(before.get("travel_multiplier", 1.0)),
                "travel_after": float(settings.get("travel_multiplier", 1.0)),
                "priority_before": float(before.get("priority_multiplier", 1.0)),
                "priority_after": float(settings.get("priority_multiplier", 1.0)),
                "skip_service": bool(settings.get("skip_service", False)),
                "reasons": dict(evidence.get("reasons") or {}),
                "explanation": explain_edge_rule(edge_id, settings),
            }
        )
    return rows


@router.post(
    "/api/analytics/policy/preview",
    summary="Preview edge weights from operator reasons",
)
def preview_policy(payload: Annotated[dict[str, Any], Body()]) -> dict[str, Any]:
    reviews_raw = payload.get("reviews")
    if reviews_raw is None:
        reviews: list[Any] = []
    elif isinstance(reviews_raw, list):
        reviews = list(reviews_raw)
    else:
        raise ApiError(400, "invalid_request", "reviews должен быть массивом")
    raw_min_support = payload.get("min_support", 1)
    if isinstance(raw_min_support, bool):
        raise ApiError(400, "invalid_request", "min_support должен быть целым числом")
    try:
        min_support = int(raw_min_support)
    except (TypeError, ValueError):
        raise ApiError(400, "invalid_request", "min_support должен быть целым числом") from None
    if min_support < 1:
        raise ApiError(400, "invalid_request", "min_support должен быть >= 1")
    current_policy = payload.get("current_policy")
    if current_policy is not None:
        try:
            validate_policy(current_policy)
        except PolicyError as error:
            raise ApiError(400, "invalid_request", str(error)) from None
    signals = _reviews_to_signals(reviews)
    based_on = [signal["shift_id"] for signal in signals]
    try:
        policy = build_edge_policy(signals, min_support=min_support, based_on=based_on)
    except PolicyError as error:
        raise ApiError(400, "invalid_request", str(error)) from None
    rows = _edge_rows(policy, current_policy)
    return {
        "ok": True,
        "policy": policy,
        "edges": rows,
        "examples": _examples(reviews),
        "explanation": [row["explanation"] for row in rows],
    }


@router.get("/api/analytics/reasons", summary="Canonical operator reasons")
def reasons() -> dict[str, Any]:
    return {"ok": True, "reasons": reason_choices()}
