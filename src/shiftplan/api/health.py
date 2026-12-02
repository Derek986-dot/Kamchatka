"""``GET /api/health`` (TZ 4.3)."""

from __future__ import annotations

import importlib.util
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from shiftplan import __version__
from shiftplan.api.deps import get_settings
from shiftplan.core.config import WEB_DIST_DIR, Settings
from shiftplan.engines.hgs_cpp import (
    HgsBinaryNotFoundError,
    hgs_build_info,
    resolve_hgs_binary,
)

API_VERSION = "1"

router = APIRouter(tags=["health"])


class EngineStatus(BaseModel):
    name: str
    available: bool
    version: str | None = None
    path: str | None = None


class HealthResponse(BaseModel):
    status: str
    api_version: str
    version: str
    default_engine: str
    engines: list[EngineStatus]
    excel: bool
    ui: bool
    graph: str
    max_body_mb: int


def _hgs_status(settings: Settings) -> EngineStatus:
    try:
        binary = resolve_hgs_binary(settings.hgs_bin)  # type: ignore[no-untyped-call]
    except HgsBinaryNotFoundError:
        return EngineStatus(name="hgs", available=False)
    info = hgs_build_info(settings.hgs_bin) or {}  # type: ignore[no-untyped-call]
    version = info.get("git_sha") or info.get("source_hash")
    return EngineStatus(
        name="hgs",
        available=True,
        version=str(version) if version else None,
        path=binary,
    )


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _engine_statuses(settings: Settings) -> list[EngineStatus]:
    return [
        EngineStatus(name="swgi", available=True),
        _hgs_status(settings),
        EngineStatus(name="lns", available=_module_available("shiftplan.engines.lns")),
    ]


@router.get(
    "/api/health",
    response_model=HealthResponse,
    response_model_exclude_none=True,
    summary="Health and capabilities",
)
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Report API/engine/UI readiness without raising when pieces are missing."""
    return HealthResponse(
        status="ok",
        api_version=API_VERSION,
        version=__version__,
        default_engine=settings.default_engine,
        engines=_engine_statuses(settings),
        excel=_module_available("openpyxl"),
        ui=(WEB_DIST_DIR / "index.html").is_file(),
        graph="ready",
        max_body_mb=settings.max_body_mb,
    )
