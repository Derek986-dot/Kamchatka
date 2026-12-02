"""Plan-building endpoints (TZ 4.3)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends

from shiftplan.api.deps import get_settings
from shiftplan.core.config import Settings
from shiftplan.services import api_logic

router = APIRouter(tags=["plans"])


@router.post("/api/plan", summary="Build a plan from input/Excel")
def build_plan(
    settings: Annotated[Settings, Depends(get_settings)],
    payload: Annotated[dict[str, Any], Body()],
) -> Any:
    return api_logic._plan_from_payload(payload, settings.default_engine)


@router.post("/api/plans/build", summary="Build a district demo plan")
def build_demo(payload: Annotated[dict[str, Any], Body()]) -> Any:
    return api_logic._build_demo_plan(payload)
