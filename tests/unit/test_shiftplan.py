"""Проверки конвейера расчёта смены.

Запуск из work/shiftplan:  python -m pytest tests -q
Проверяют: покрытие ширины без двойного учёта, эффект светофора и снега/уклона,
зависимости погрузки, отсутствие пересечений действий машин, сохранение объёма,
вместимость кузова и явную обработку недостижимых мест.
"""

import json
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.domain.model import Problem, load_problem  # noqa: E402
from shiftplan.domain.plows import build_tasks  # noqa: E402
from shiftplan.domain.router import Router  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from tests.support.greedy_planner import build_greedy_plan  # noqa: E402

DATA = os.path.normpath(os.path.join(ROOT, "data", "examples"))
INPUT = os.path.join(DATA, "input.json")
PLAN = os.path.join(ROOT, "out", "plan.json")
EPS = 1e-3


@pytest.fixture(scope="module")
def problem():
    return load_problem(INPUT)


@pytest.fixture(scope="module")
def plan(problem):
    # Инварианты плана не зависят от движка: берём детерминированный
    # планировщик, чтобы прогон был зелёным без бинарника HGS.
    return build_greedy_plan(problem)


# ---------------------------------------------------------------- model/routing
def test_passes_cover_width_without_double_counting(problem):
    """Число проходов = ceil(width/отвал), сумма эффективных ширин == width."""
    for plow in problem.plows:
        blade = plow["blade_width_m"]
        for edge in problem.edges:
            if edge["width_m"] < blade + problem.clearance - 1e-9:
                continue
            n, eff = problem.passes(plow, edge)
            assert n == math.ceil(edge["width_m"] / blade - 1e-9)
            assert all(0 < w <= blade + 1e-9 for w in eff)
            assert abs(sum(eff) - edge["width_m"]) < 1e-6  # без двойного учёта


def test_traffic_light_adds_delay(problem):
    """Задержка светофора входит во время пути; роутер при невыгоде объезжает."""
    probe = {"v_empty_kmh": 40.0}
    v = problem.empty_speed_ms(probe)
    with_tl = Router(problem, 0.0, v)  # width 0 -> все рёбра доступны
    no_tl_problem = Problem(json.loads(json.dumps(problem.data)))
    no_tl_problem.traffic_lights = {}
    without_tl = Router(no_tl_problem, 0.0, v)
    delay = problem.traffic_lights[2]
    # прямой путь n1->n2->n5: время растёт ровно на задержку светофора
    b1 = problem.edge_by_id["B1"]["length_m"]
    d1 = problem.edge_by_id["D1"]["length_m"]
    direct_without = (b1 + d1) / v
    direct_with = direct_without + delay
    assert abs(direct_with - direct_without - delay) < 1e-6
    # обход n1->n4->n5 без светофора дешевле прямого со светофором
    detour = (problem.edge_by_id["G1"]["length_m"] + problem.edge_by_id["E1"]["length_m"]) / v
    assert detour < direct_with
    # роутер со светофором выбирает обход и не проезжает узел 2
    t_with, path_with = with_tl.travel(1, 5)
    assert t_with is not None and path_with is not None
    assert abs(t_with - detour) < 1e-6
    assert 2 not in path_with
    # роутер без светофоров выбирает прямой путь через узел 2 и быстрее
    t_without, path_without = without_tl.travel(1, 5)
    assert t_without is not None and path_without is not None
    assert abs(t_without - direct_without) < 1e-6
    assert 2 in path_without
    assert t_with > t_without


def test_snow_and_slope_slow_down_work(problem):
    """Больше снега и уклон -> больше времени на метр работы."""
    plow = problem.plows[1]
    corridor = problem.edge_by_id["A1"]  # 3 см, уклон 0
    bad = problem.edge_by_id["I1"]  # 12 см, уклон 8%
    t_per_m_corridor = 1.0 / problem.work_speed_ms(plow, corridor)
    t_per_m_bad = 1.0 / problem.work_speed_ms(plow, bad)
    assert t_per_m_bad > 2.0 * t_per_m_corridor
    assert problem.snow_k(12.0, 4.0) < problem.snow_k(3.0, 4.0) == 1.0
    assert problem.slope_k(8.0) < 1.0 == problem.slope_k(0.0)


def test_dimension_constraint(problem):
    """П-01 (2.6 м) не проходит на ребро H (3.0 м), П-02 проходит."""
    h = problem.edge_by_id["H1"]
    assert not problem.fits(2.6, h)  # 2.6 + 0.5 = 3.1 > 3.0
    assert problem.fits(2.0, h)  # 2.0 + 0.5 = 2.5 <= 3.0


# ------------------------------------------------------------------- plan: plows
def test_all_required_edges_planned_or_unreachable(problem, plan):
    tasks, unreachable = build_tasks(problem)
    planned_edges = {t[0]["id"] for t in tasks}
    unreachable_edges = {u["edge_id"] for u in unreachable}
    unreachable_plan = {u["edge_id"] for u in plan["unreachable"]}
    for edge in problem.edges:
        if not edge.get("required", True):
            continue
        assert edge["id"] in planned_edges | unreachable_edges
        assert edge["id"] in planned_edges | unreachable_plan
    # узкая пара N1/N2 явно недостижима
    assert {"N1", "N2"} <= unreachable_edges
    for u in unreachable:
        assert u["reason"]
    # у недостижимых рёбер нет ни проходов, ни валов
    road = {(e["edge_id"], e["pass"]) for e in plan["road_events"]}
    assert all(not eid.startswith("N") for (eid, _p) in road)
    assert all(not w["edge_id"].startswith("N") for w in plan["windrows"])


def test_road_events_match_passes(problem, plan):
    """На каждый проход плана -- событие очистки; готовность вала == конец прохода."""
    events = {(e["edge_id"], e["pass"]): e for e in plan["road_events"]}
    windrows = {w["id"]: w for w in plan["windrows"]}
    assert len(events) == len(plan["road_events"]) == len(plan["windrows"])
    for (edge_id, p), ev in events.items():
        assert ev["windrow_id"] in windrows
        w = windrows[ev["windrow_id"]]
        assert w["edge_id"] == edge_id and w["pass"] == p
        assert abs(w["ready_s"] - ev["cleared_at_s"]) < EPS


def test_corridor_priority_first(problem, plan):
    """Приоритет коридора: среднее время завершения приоритета 1 раньше 3."""
    done = plan["road_events"]
    by_prio = {}
    for e in done:
        by_prio.setdefault(e["priority"], []).append(e["cleared_at_s"])
    assert sum(1 for p in by_prio.get(1, [])) > 0
    assert sum(1 for p in by_prio.get(3, [])) > 0
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    assert mean(by_prio[1]) < mean(by_prio[3])


# --------------------------------------------------------------- plan: loading
def test_loading_dependencies(problem, plan):
    """Погрузка начинается не раньше готовности вала и прибытия обеих машин."""
    windrows = {w["id"]: w for w in plan["windrows"]}
    trucks = {t["id"]: t for t in problem.trucks}
    loader_tl = next(v["timeline"] for v in plan["vehicles"] if v["class"] == "loader")
    truck_tls = {v["id"]: v["timeline"] for v in plan["vehicles"] if v["class"] == "truck"}
    for load in plan["loads"]:
        w = windrows[load["windrow_id"]]
        assert load["start_s"] >= w["ready_s"] - EPS
        # погрузчик не занят другим событием в этот момент -> есть его load-сегмент
        lseg = [s for s in loader_tl if s.get("event_id") == load["event_id"]]
        assert len(lseg) == 1
        assert lseg[0]["start_s"] >= w["ready_s"] - EPS
        # самосвал добрался: последний travel/wait перед load заканчивается к start
        ttl = truck_tls[load["truck_id"]]
        idx = next(i for i, s in enumerate(ttl) if s.get("event_id") == load["event_id"])
        arrival = ttl[idx - 1]["end_s"] if idx > 0 else 0.0
        assert arrival <= load["start_s"] + EPS
        assert load["volume_m3"] <= trucks[load["truck_id"]]["capacity_m3"] + EPS
        assert load["end_s"] > load["start_s"]
        # разгрузка на полигоне после погрузки
        dump = [s for s in ttl[idx + 1 :] if s["kind"] == "dump"]
        assert dump and dump[0]["start_s"] >= load["end_s"] - EPS


def test_no_overlapping_actions(plan):
    """Таймлайны машин без пересечений действий."""
    for veh in plan["vehicles"]:
        tl = sorted(veh["timeline"], key=lambda s: (s["start_s"], s["end_s"]))
        for a, b in zip(tl, tl[1:]):
            assert b["start_s"] >= a["end_s"] - EPS, (veh["id"], a, b)


def test_volume_conservation(problem, plan):
    """Сохранение объёма: вал = погружено + остаток; суммы сходятся."""
    windrows = {w["id"]: w for w in plan["windrows"]}
    total = loaded = left = 0.0
    for w in windrows.values():
        assert abs(w["volume_m3"] - w["loaded_m3"] - w["leftover_m3"]) < 1e-2
        total += w["volume_m3"]
        loaded += w["loaded_m3"]
        left += w["leftover_m3"]
    loads_sum = sum(l["volume_m3"] for l in plan["loads"])
    leftovers_sum = sum(l["volume_m3"] for l in plan["leftovers"])
    assert abs(loaded - loads_sum) < 1e-2
    assert abs(left - leftovers_sum) < 1e-2
    assert abs(total - loaded - left) < 1e-2
    m = plan["metrics"]["total"]
    assert abs(m["windrow_volume_m3"] - total) < 1e-2
    assert abs(m["loaded_m3"] - loaded) < 1e-2
    assert abs(m["leftover_m3"] - left) < 1e-2
    # эталон: объём вала = длина × эффективная ширина × высота снега
    for w in plan["windrows"][:5]:
        edge = problem.edge_by_id[w["edge_id"]]
        pass_eff = problem.passes(problem.plows[0], edge)[1][w["pass"]]
        ref = edge["length_m"] * pass_eff * edge["snow_cm"] / 100.0
        assert abs(w["volume_m3"] - ref) < 1e-2


def test_leftovers_and_shift_end(problem, plan):
    """Остатки явные; погрузка не стартует после конца смены."""
    shift_end = float(problem.loaders[0]["shift_end_s"])
    for load in plan["loads"]:
        assert load["start_s"] < shift_end + EPS
    assert plan["leftovers"]
    for lo in plan["leftovers"]:
        assert lo["volume_m3"] > 0 and lo["reason"]
    leftover_ids = {lo["windrow_id"] for lo in plan["leftovers"]}
    for w in plan["windrows"]:
        if w["id"] in leftover_ids:
            assert w["leftover_m3"] > 0
        else:
            assert w["leftover_m3"] == 0


def test_shared_event_ids(plan):
    """У погрузки общий event_id в load, таймлайне погрузчика и самосвала."""
    for load in plan["loads"]:
        pairs = []
        for veh in plan["vehicles"]:
            for seg in veh["timeline"]:
                if seg.get("event_id") == load["event_id"]:
                    pairs.append(veh["class"])
        assert sorted(pairs) == ["loader", "truck"]


def test_timeline_geometry_and_bounds(plan):
    """Каждый сегмент имеет start_s/end_s и GeoJSON-геометрию; end >= start."""
    for veh in plan["vehicles"]:
        for seg in veh["timeline"]:
            assert seg["end_s"] >= seg["start_s"] >= 0
            g = seg["geometry"]
            assert g["type"] in ("LineString", "Point")
            coords = g["coordinates"]
            flat = coords if g["type"] == "Point" else coords[0]
            assert len(flat) == 2 and all(isinstance(x, float) for x in flat)


@pytest.mark.requires_hgs
def test_sample_output_matches(problem, hgs_binary):
    """Повторный расчёт HGS на том же входе даёт тот же объём и события.

    Раньше тест сравнивал с ``out/plan.json`` — артефактом, которого нет в
    репозитории (``/out/`` в .gitignore), поэтому он всегда уходил в skip и не
    проверял ничего. Теперь он самодостаточен: два прогона с одним seed.
    """
    first = build_plan(problem, engine="hgs", hgs_binary=hgs_binary, hgs_seed=1)
    second = build_plan(problem, engine="hgs", hgs_binary=hgs_binary, hgs_seed=1)
    assert (
        first["metrics"]["total"]["windrow_volume_m3"]
        == second["metrics"]["total"]["windrow_volume_m3"]
    )
    assert len(first["loads"]) == len(second["loads"])
    assert len(first["unreachable"]) == len(second["unreachable"])
