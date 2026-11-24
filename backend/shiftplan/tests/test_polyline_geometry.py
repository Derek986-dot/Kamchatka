# -*- coding: utf-8 -*-
"""MAP-05: полилиния ребра используется в плане, валах и сдвиге вправо."""
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.model import Problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.router import Router  # noqa: E402

# Прямая улица из трёх точек: 1 -> 2 -> 3, ~400 м на восток.
CURVED = [[158.6000, 53.0000], [158.6030, 53.0000], [158.6060, 53.0000]]
# Угол ~90°: 1 -> 2 (восток), 2 -> 3 (север).
CORNER = [[158.6000, 53.0000], [158.6030, 53.0000], [158.6030, 53.0020]]


def _input(geometry=CURVED):
    return {
        "meta": {"name": "polyline test", "zone": "polyline",
                 "priority_weights": {"1": 10.0, "3": 1.0},
                 "clearance_m": 0.5},
        "nodes": [
            {"id": 1, "lon": 158.6000, "lat": 53.0000},
            {"id": 2, "lon": 158.6030, "lat": 53.0000},
            {"id": 3, "lon": 158.6060, "lat": 53.0000},
        ],
        "edges": [
            {"id": "E1", "from_node": 1, "to_node": 2, "length_m": 200.0,
             "lanes": 1, "width_m": 6.0, "snow_cm": 5.0, "slope_pct": 0.0,
             "priority": 1, "required": True, "geometry": geometry},
            {"id": "E2", "from_node": 2, "to_node": 1, "length_m": 200.0,
             "lanes": 1, "width_m": 6.0, "snow_cm": 5.0, "slope_pct": 0.0,
             "priority": 1, "required": True,
             "geometry": list(reversed(geometry))},
        ],
        "traffic_lights": [],
        "load_points": [{"node": 1, "name": "база"}],
        "dump": {"node": 1, "name": "полигон", "unload_s": 120.0,
                 "polygon": []},
        "vehicles": {
            "plows": [{"id": "П-01", "blade_width_m": 3.0, "width_m": 2.0,
                       "v_work_kmh": 15.0, "v_empty_kmh": 60.0,
                       "snow_ref_cm": 4.0, "start_node": 1, "end_node": 1,
                       "shift_start_s": 0.0, "shift_end_s": 28800.0}],
            "loaders": [{"id": "Погр-1", "bucket_m3": 2.0, "cycle_s": 60.0,
                         "width_m": 2.0, "v_empty_kmh": 40.0, "base_node": 1,
                         "shift_start_s": 0.0, "shift_end_s": 28800.0}],
            "trucks": [{"id": "С-01", "capacity_m3": 10.0, "width_m": 2.5,
                        "v_empty_kmh": 40.0, "start_node": 1,
                        "shift_start_s": 0.0, "shift_end_s": 28800.0}],
        },
    }


def test_edge_geometry_prefers_polyline_and_falls_back():
    problem = Problem(_input())
    edge = problem.edge_by_id["E1"]
    assert problem.edge_geometry(edge) == CURVED
    # без geometry — отрезок между узлами (обратная совместимость)
    edge2 = dict(edge)
    edge2.pop("geometry")
    assert problem.edge_geometry(edge2) == [problem.node_lonlat(1),
                                            problem.node_lonlat(2)]
    # битая geometry (1 точка) тоже уходит в fallback
    edge3 = dict(edge, geometry=[[158.6, 53.0]])
    assert len(problem.edge_geometry(edge3)) == 2


def test_plan_work_and_windrow_keep_polyline():
    plan = build_plan(Problem(_input()), engine="swgi")
    plow = next(v for v in plan["vehicles"] if v["class"] == "plow")
    work = [s for s in plow["timeline"] if s["kind"] == "work"]
    assert work, "у плуга нет проходов"
    for step in work:
        coords = step["geometry"]["coordinates"]
        assert len(coords) > 2
        # проход мог быть по E1 или по обратному E2
        assert (coords[0] == pytest.approx(CURVED[0])
                or coords[0] == pytest.approx(CURVED[-1]))
        assert (coords[-1] == pytest.approx(CURVED[0])
                or coords[-1] == pytest.approx(CURVED[-1]))
    assert plan["windrows"]
    for w in plan["windrows"]:
        assert len(w["geometry"]["coordinates"]) == 3
    # каждый перегон с рёбрами — линия не короче двух точек
    for step in plow["timeline"]:
        if step["kind"] == "travel" and step.get("edge_ids"):
            assert len(step["geometry"]["coordinates"]) >= 2


def test_path_geometry_stitches_edge_polylines():
    problem = Problem(_input())
    router = Router(problem, 0.0, 10.0)
    # путь 1 -> 2 -> 1 по E1 и E2: 3 + 3 точки, стык не дублируется
    coords = router.path_geometry([1, 2, 1], ["E1", "E2"])
    assert len(coords) == 5
    assert coords[0] == pytest.approx(CURVED[0])
    assert coords[-1] == pytest.approx(CURVED[0])
    assert coords[2] == pytest.approx(CURVED[-1])
    # без edge_ids — прежнее поведение по узлам
    assert router.path_geometry([1, 2]) == [problem.node_lonlat(1),
                                            problem.node_lonlat(2)]


def test_offset_right_is_constant_distance_on_straight_polyline():
    line = CURVED
    out = Problem.offset_right(line, 5.0)
    assert len(out) == len(line)
    lat = line[1][1]
    m_lon = 111320.0 * math.cos(math.radians(lat))
    for src, dst in zip(line, out):
        dlat = (dst[1] - src[1]) * 111320.0
        dlon = (dst[0] - src[0]) * m_lon
        assert math.hypot(dlat, dlon) == pytest.approx(5.0, abs=0.05)
        assert dlat < 0  # вправо по ходу на восток = юг


def test_offset_right_miters_corner_without_self_intersection():
    out = Problem.offset_right(CORNER, 5.0)
    lat = CORNER[1][1]
    m_lon = 111320.0 * math.cos(math.radians(lat))
    # средняя точка уходит по биссектрисе; расстояние до обеих прямых ~5 м
    corner = out[1]
    assert corner[0] > CORNER[1][0] and corner[1] < CORNER[1][1]
    for a, b in ((CORNER[0], CORNER[1]), (CORNER[1], CORNER[2])):
        ax, ay = a[0] * m_lon, a[1] * 111320.0
        bx, by = b[0] * m_lon, b[1] * 111320.0
        px, py = corner[0] * m_lon, corner[1] * 111320.0
        dx, dy = bx - ax, by - ay
        # расстояние до бесконечной прямой = |cross| / |d|
        dist = abs((px - ax) * dy - (py - ay) * dx) / math.hypot(dx, dy)
        assert dist == pytest.approx(5.0, abs=0.15)
    # длина результата совпадает, самопересечений/дублей нет
    assert len(out) == len(CORNER)
    assert len({(round(x, 9), round(y, 9)) for x, y in out}) == len(out)


def test_two_point_offset_matches_previous_behaviour():
    line = [[158.6000, 53.0000], [158.6030, 53.0000]]
    out = Problem.offset_right(line, 5.0)
    assert len(out) == 2
    dlat = (out[0][1] - line[0][1]) * 111320.0
    assert dlat == pytest.approx(-5.0, abs=1e-6)
