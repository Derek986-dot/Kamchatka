#!/usr/bin/env python3
"""Реальный пример смены на городской карте -> data/examples.

Берёт городской граф (``data/maps/graph_city_data.js``), вырезает
прямоугольный участок центра Петропавловска-Камчатского, выбирает
именованные priority-1 улицы как required и собирает вход планировщика по
контракту. Результат — ``city_shift_center.json`` и ``city_shift_center.xlsx``:
пример для импорта Excel в SPA на реальных координатах (не синтетика).

Запуск::

    PYTHONPATH=src .venv/Scripts/python.exe scripts/make_city_example.py
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from shiftplan.domain.city_graph import build_shiftplan_input  # noqa: E402
from shiftplan.services import api_logic, excel  # noqa: E402

# Центр Петропавловска-Камчатского: ~2 x 2 км, ~900 узлов / ~1800 рёбер.
CENTER_BBOX = (158.640, 53.010, 158.665, 53.030)
REQUIRED_LIMIT = 36
SNOW_CM = 8.0
SHIFT_END_S = 28800.0
NAME = "city_shift_center"


def _subgraph(graph: dict, bbox: tuple[float, float, float, float]):
    west, south, east, north = bbox
    inside = {
        str(node["id"])
        for node in graph["nodes"]
        if west <= float(node["lon"]) <= east and south <= float(node["lat"]) <= north
    }
    nodes = [node for node in graph["nodes"] if str(node["id"]) in inside]
    edges = [
        edge
        for edge in graph["edges"]
        if str(edge.get("u")) in inside and str(edge.get("v")) in inside
    ]
    return nodes, edges


def _required_edges(edges: list[dict]) -> list[dict]:
    named = [edge for edge in edges if edge.get("name") and int(edge.get("priority") or 3) == 1]
    named.sort(key=lambda edge: float(edge.get("length_m") or 0.0), reverse=True)
    return named[:REQUIRED_LIMIT]


def _scenario(required: list[dict], depot: int) -> dict:
    def plow(index: int, blade: float, width: float, speed: float) -> dict:
        return {
            "id": f"П-{index:02d}",
            "blade_width_m": blade,
            "width_m": width,
            "v_work_kmh": speed,
            "v_empty_kmh": 60.0,
            "snow_ref_cm": 4.0,
            "start_node": depot,
            "end_node": depot,
            "shift_start_s": 0.0,
            "shift_end_s": SHIFT_END_S,
        }

    def loader(index: int) -> dict:
        return {
            "id": f"Погр-{index}",
            "bucket_m3": 2.0,
            "cycle_s": 60.0,
            "width_m": 2.4,
            "v_empty_kmh": 40.0,
            "base_node": depot,
            "shift_start_s": 0.0,
            "shift_end_s": SHIFT_END_S,
        }

    def truck(index: int, capacity: float) -> dict:
        return {
            "id": f"С-{index:02d}",
            "capacity_m3": capacity,
            "width_m": 2.5,
            "v_empty_kmh": 50.0,
            "start_node": depot,
            "shift_start_s": 0.0,
            "shift_end_s": SHIFT_END_S,
        }

    return {
        "meta": {
            "name": "Центр Петропавловска-Камчатского (реальная карта)",
            "comment": "Пример смены на реальном городском графе, OSM-координаты",
            "zone": "Petropavlovsk-Kamchatsky",
            "tz": "Asia/Kamchatka",
            "scale_start_utc": "2026-11-24T08:00:00+12:00",
            "clearance_m": 0.5,
            "priority_weights": {"1": 10.0, "2": 3.0, "3": 1.0},
            "snow_cm": SNOW_CM,
        },
        "vehicles": {
            "plows": [
                plow(1, 3.0, 2.6, 15.0),
                plow(2, 2.5, 2.2, 14.0),
                plow(3, 2.5, 2.2, 14.0),
                plow(4, 2.0, 2.0, 12.0),
            ],
            "loaders": [loader(1), loader(2)],
            "trucks": [truck(1, 10.0), truck(2, 10.0), truck(3, 8.0)],
        },
        "dump": {"node": depot, "name": "Снегополигон (центр)", "unload_s": 300.0},
        "load_points": [{"node": depot, "name": "База"}],
        "traffic_lights": [],
        "required": {"edges": [edge["id"] for edge in required]},
    }


def main() -> int:
    graph = api_logic._load_graph_cached(os.path.join(api_logic.MAPS_DIR, "graph_city_data.js"))
    nodes, edges = _subgraph(graph, CENTER_BBOX)
    required = _required_edges(edges)
    if not required:
        raise SystemExit("в выбранном bbox нет именованных priority-1 рёбер")
    depot = int(str(required[0]["u"]))
    subgraph = {
        "meta": graph.get("meta") or {},
        "nodes": nodes,
        "edges": edges,
    }
    data, diagnostics = build_shiftplan_input(subgraph, _scenario(required, depot), snow_cm=SNOW_CM)

    json_path = os.path.join(api_logic.EXAMPLES_DIR, f"{NAME}.json")
    with open(json_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    xlsx_path = os.path.join(api_logic.EXAMPLES_DIR, f"{NAME}.xlsx")
    excel.export(json_path, xlsx_path)
    print(
        f"{NAME}: nodes={len(data['nodes'])} edges={len(data['edges'])} "
        f"required={diagnostics['required_selected']} depot={depot}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
