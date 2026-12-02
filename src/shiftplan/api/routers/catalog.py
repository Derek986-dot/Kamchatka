"""Read-only catalog endpoints: contractors, demo plans, examples (TZ 4.3)."""

from __future__ import annotations

import mimetypes
import os
from typing import Annotated, Any

from fastapi import APIRouter, Body
from fastapi.responses import Response

from shiftplan.services import api_logic

router = APIRouter(tags=["catalog"])

_EXPLICIT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def _content_type(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    ctype = _EXPLICIT_TYPES.get(ext) or (
        mimetypes.guess_type(path)[0] or "application/octet-stream"
    )
    if ctype.startswith("text/") and "charset=" not in ctype:
        ctype += "; charset=utf-8"
    return ctype


@router.get("/api/contractors", summary="District contractors")
def contractors() -> dict[str, Any]:
    return {"ok": True, "contractors": api_logic._contractors()}


@router.get("/api/plans/demo", summary="Pre-computed demo city plan")
def demo_plan() -> dict[str, Any]:
    path = os.path.join(api_logic.EXAMPLES_DIR, "demo_plan_city.json")
    if not os.path.isfile(path):
        raise api_logic.ApiError(404, "демо-план не найден: data/examples/demo_plan_city.json")
    return {"ok": True, "name": "city", "plan": api_logic._load_json_file(path)}


@router.get("/api/analytics/demo", summary="Pre-computed demo GPS tracks")
def demo_analytics() -> dict[str, Any]:
    path = os.path.join(api_logic.EXAMPLES_DIR, "demo_gps_city.json")
    if not os.path.isfile(path):
        raise api_logic.ApiError(404, "демо-GPS не найден: data/examples/demo_gps_city.json")
    return {"ok": True, "demo": api_logic._load_json_file(path)}


@router.get("/api/examples", summary="List bundled example inputs")
def examples() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    if os.path.isdir(api_logic.EXAMPLES_DIR):
        for name in sorted(os.listdir(api_logic.EXAMPLES_DIR)):
            full = os.path.join(api_logic.EXAMPLES_DIR, name)
            if os.path.isfile(full):
                items.append({"name": name, "size_bytes": os.path.getsize(full)})
    return {"ok": True, "examples": items}


@router.get("/api/examples/{name}", summary="Download a bundled example")
def example(name: str) -> Any:
    full = api_logic._safe_join(api_logic.EXAMPLES_DIR, name)
    if not full or not os.path.isfile(full):
        raise api_logic.ApiError(404, f"пример не найден: {name}")
    if full.lower().endswith(".json"):
        return {"ok": True, "name": name, "data": api_logic._load_json_file(full)}
    with open(full, "rb") as handle:
        body = handle.read()
    return Response(content=body, media_type=_content_type(full))


@router.post("/api/city/adapt", summary="Adapt a city graph to shiftplan input")
def adapt_city(payload: Annotated[dict[str, Any], Body()]) -> Any:
    return api_logic._adapt_city(payload)
