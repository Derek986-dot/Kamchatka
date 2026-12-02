"""Map graph and tile endpoints (TZ 4.3)."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import Response

from shiftplan.services import api_logic

router = APIRouter(tags=["maps"])


@router.get("/api/maps", summary="List map files")
def list_maps() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    if os.path.isdir(api_logic.MAPS_DIR):
        for name in sorted(os.listdir(api_logic.MAPS_DIR)):
            full = os.path.join(api_logic.MAPS_DIR, name)
            if not os.path.isfile(full):
                continue
            lowered = name.lower()
            if not lowered.endswith((".js", ".json")):
                continue
            if name.startswith("signals_"):
                kind = "signals-js"
            elif lowered.endswith(".js"):
                kind = "graph-js"
            else:
                kind = "json"
            items.append({"name": name, "kind": kind, "size_bytes": os.path.getsize(full)})
    return {"ok": True, "maps": items}


@router.get("/api/maps/{name}", summary="Graph summary, GeoJSON slice or full graph")
def get_map(name: str, request: Request) -> Any:
    query = request.query_params
    full = api_logic._safe_join(api_logic.MAPS_DIR, name)
    if not full or not os.path.isfile(full):
        raise api_logic.ApiError(404, f"карта не найдена: {name}")
    try:
        graph = api_logic._load_graph_cached(full)
    except ValueError as error:
        raise api_logic.ApiError(400, f"карта не загружается: {error}") from None

    if query.get("summary") == "1":
        return {
            "ok": True,
            "name": name,
            "nodes": len(graph.get("nodes", [])),
            "edges": len(graph.get("edges", [])),
            "meta": graph.get("meta", {}),
        }

    if "bbox" in query or query.get("format") == "geojson":
        if query.get("bbox"):
            bbox = api_logic._parse_bbox(query["bbox"])
        else:
            meta_bbox = graph.get("meta", {}).get("bbox")
            bbox = [float(value) for value in meta_bbox] if meta_bbox else None
        max_edges = api_logic._parse_int(query, "max_edges", 12000, 1, 200000)
        priority_max = api_logic._parse_int(query, "priority_max", 3, 1, 3)
        raw_tolerance = query.get("simplify")
        try:
            tolerance = float(raw_tolerance) if raw_tolerance else 0.00001
        except ValueError:
            raise api_logic.ApiError(400, "simplify: ожидается число") from None
        return api_logic._graph_geojson(
            graph,
            bbox=bbox,
            max_edges=max_edges,
            priority_max=priority_max,
            tolerance=max(0.0, tolerance),
            include_nodes=query.get("nodes") == "1",
        )

    if query.get("full") == "1":
        return {"ok": True, "name": name, "graph": graph}

    if os.path.getsize(full) > api_logic.MAX_FULL_GRAPH_BYTES:
        raise api_logic.ApiError(
            413,
            f"граф больше {api_logic.MAX_FULL_GRAPH_BYTES // (1024 * 1024)} МБ: "
            "используйте format=geojson&bbox=... или ?summary=1 "
            "(полный граф — только явный ?full=1)",
        )
    return {"ok": True, "name": name, "graph": graph}


@router.get("/api/tiles/{z}/{x}/{y}", summary="Proxied raster map tile")
def tile(z: str, x: str, y: str) -> Response:
    if not y.endswith(".png"):
        raise api_logic.ApiError(404, f"неверный путь тайла: /api/tiles/{z}/{x}/{y}")
    try:
        zoom = int(z)
        column = int(x)
        row = int(y[:-4])
    except ValueError:
        raise api_logic.ApiError(400, "номер тайла должен быть числом") from None
    data = api_logic._tile_bytes(zoom, column, row)
    return Response(
        content=data,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )
