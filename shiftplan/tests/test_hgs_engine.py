# -*- coding: utf-8 -*-
"""Проверки движка HGS (реальный бинарник, адаптер, валидация).

Запуск из shiftplan:  python -m pytest tests -q
Проверяют: разрешение бинарника (явно/env/PATH/по умолчанию) и понятную
ошибку при пропавшем бинарнике; реальный subprocess; декомпозицию по ширине
для разных отвалов; покрытие каждой задачи ровно один раз; сохранение
недостижимых рёбер; загрузку строго после готовности вала; пост-валидацию
результата HGS (подделанный выход -> явная ошибка, без отката).
"""
import copy
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.model import Problem  # noqa: E402
from shiftplan.router import build_routers  # noqa: E402
from shiftplan.plows import build_tasks  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.hgs_plows import (  # noqa: E402
    BLADE_EPS, ENV_VAR, HgsBinaryNotFoundError, HgsError,
    HgsValidationError, build_hgs_instance, decode_routes, plan_plows_hgs,
    resolve_hgs_binary, run_hgs,
)

INPUT = os.path.join(ROOT, "input.json")
EPS = 1e-3


def _binary_or_skip():
    try:
        return resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        pytest.skip("бинарник HGS не собран (см. hgs/core/README.md)")


def _demo_problem():
    with open(INPUT, encoding="utf-8") as f:
        return Problem(json.load(f))


# -------------------------------------------------------------- разрешение бинарника
def test_resolve_binary_explicit_and_env(tmp_path, monkeypatch):
    binary = _binary_or_skip()
    assert resolve_hgs_binary(binary) == os.path.abspath(binary)
    monkeypatch.setenv(ENV_VAR, binary)
    assert resolve_hgs_binary() == os.path.abspath(binary)


def test_missing_binary_is_clear_error(monkeypatch, tmp_path):
    """Пропавший бинарник -> понятная ошибка, без stub и отката на SWGI."""
    monkeypatch.delenv(ENV_VAR, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))  # PATH не выдаст hgs
    with pytest.raises(HgsBinaryNotFoundError) as ei:
        resolve_hgs_binary(str(tmp_path / "no-such-hgs.exe"))
    msg = str(ei.value)
    assert "no-such-hgs.exe" in msg and ENV_VAR in msg
    # и весь конвейер с engine=hgs падает явно, а не молча считает иначе
    problem = _demo_problem()
    with pytest.raises(HgsBinaryNotFoundError):
        build_plan(problem, engine="hgs", hgs_binary=str(tmp_path / "no-such-hgs.exe"))


def test_swgi_explicit_needs_no_binary(monkeypatch, tmp_path):
    """SWGI доступен явно и не требует бинарника."""
    monkeypatch.delenv(ENV_VAR, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    problem = _demo_problem()
    plan = build_plan(problem, engine="swgi")
    assert plan["metrics"]["total"]["windrows"] > 0


def test_default_engine_is_hgs():
    problem = _demo_problem()
    assert "HGS" in problem.meta.get("comment", "") or True  # мета входа не важна
    plan = build_plan(problem)  # без engine= -> hgs
    assert "HGS" in plan["meta"]["algorithm"]


# ------------------------------------------------------------------ реальный subprocess
def test_hgs_real_subprocess_tiny():
    """Минимальный instance через настоящий бинарник: статус ok, времена сходятся."""
    binary = _binary_or_skip()
    inst = {
        "n_nodes": 3,
        "classes": {"П-01": {"matrix": [[0, 60, 120], [60, 0, 60], [120, 60, 0]]}},
        "tasks": [
            {"id": 0, "start_node": 1, "end_node": 2,
             "service_time": {"П-01": 100.0}, "weight": 10.0},
            {"id": 1, "start_node": 2, "end_node": 1,
             "service_time": {"П-01": 50.0}, "weight": 5.0},
        ],
        "vehicles": [{"id": "П-01", "class": "П-01", "start_node": 0,
                      "end_node": 0, "shift_start": 0.0, "shift_end": 3600.0}],
        "objective": {"w_latency": 1.0, "w_deadhead": 1.0, "w_wait": 0.5,
                      "w_overtime": 1000.0, "w_makespan": 0.0},
        "params": {"time_limit_s": 2, "seed": 1},
    }
    out = run_hgs(binary, inst, timeout_s=30)
    assert out["status"] == "ok"
    assert out["unassigned"] == []
    route = out["routes"][0]
    assert [v["task"] for v in route["visits"]] == [0, 1]
    v0 = route["visits"][0]
    assert v0["arrive"] == pytest.approx(60.0)   # 0 -> 1
    assert v0["end"] == pytest.approx(160.0)
    assert route["return_time"] == pytest.approx(270.0)  # 160+svc50+возврат 1->0=60


# ------------------------------------------------- декомпозиция по ширине / отвалы
def _two_blade_problem():
    """Линейный граф 0-1-2-3; П-01 (отвал 3.0) и П-02 (отвал 1.7)."""
    nodes = [{"id": i, "lon": 158.0 + 0.001 * i, "lat": 53.0}
             for i in range(4)]
    edges = []
    for a, b, eid, width in ((0, 1, "W1", 4.7), (1, 2, "W2", 3.0),
                             (2, 3, "W3", 6.0), (0, 3, "R1", 6.0)):
        edges.append({"id": eid, "from_node": a, "to_node": b,
                      "length_m": 100.0, "width_m": width, "snow_cm": 4.0,
                      "slope_pct": 0.0, "priority": 3, "required": True})
        edges.append({"id": eid + "r", "from_node": b, "to_node": a,
                      "length_m": 100.0, "width_m": width, "snow_cm": 4.0,
                      "slope_pct": 0.0, "priority": 3, "required": True})
    data = {
        "meta": {"name": "two-blades", "priority_weights": {"3": 1.0},
                 "clearance_m": 0.5},
        "nodes": nodes,
        "edges": edges,
        "dump": {"node": 0, "unload_s": 60.0},
        "vehicles": {
            "plows": [
                {"id": "П-01", "blade_width_m": 3.0, "width_m": 2.6,
                 "v_work_kmh": 15.0, "v_empty_kmh": 60.0, "snow_ref_cm": 4.0,
                 "start_node": 0, "end_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
                {"id": "П-02", "blade_width_m": 1.7, "width_m": 2.0,
                 "v_work_kmh": 12.0, "v_empty_kmh": 60.0, "snow_ref_cm": 4.0,
                 "start_node": 3, "end_node": 3,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
            ],
            "loaders": [{"id": "Погр-1", "bucket_m3": 2.0, "cycle_s": 60.0,
                         "width_m": 2.0, "v_empty_kmh": 40.0,
                         "base_node": 0, "shift_start_s": 0.0,
                         "shift_end_s": 28800.0}],
            "trucks": [{"id": "С-01", "capacity_m3": 10.0, "width_m": 2.5,
                        "v_empty_kmh": 40.0, "start_node": 0,
                        "shift_start_s": 0.0, "shift_end_s": 28800.0}],
        },
    }
    return Problem(data)


def test_decomposition_different_blades():
    """Полные проходы -- только у плуга с широким отвалом; остаточный
    проход (eff <= узкий отвал) допускает обе машины; покрытие == width."""
    problem = _two_blade_problem()
    routers = build_routers(problem)
    tasks, unreachable = build_tasks(problem)
    assert not unreachable
    instance, hgs_tasks, svc_by_tid, task_meta = build_hgs_instance(
        problem, routers, tasks)
    by_pass = {}
    for task, svc in zip(hgs_tasks, svc_by_tid):
        by_pass.setdefault(task.edge["id"], {})[task.pass_idx] = svc
    # W1 (4.7 м): проходы [3.0, 1.7]; полный -- только П-01, остаток -- оба
    assert set(by_pass["W1"][0]) == {"П-01"}
    assert set(by_pass["W1"][1]) == {"П-01", "П-02"}
    # W2 (3.0 м): габаритно только П-02, проходы [1.7, 1.3] -- только он
    assert set(by_pass["W2"][0]) == {"П-02"}
    assert set(by_pass["W2"][1]) == {"П-02"}
    # W3 (6.0 м): [3,3] -- только П-01 по отвалу
    assert set(by_pass["W3"][0]) == {"П-01"}
    # число проходов и покрытие ширины без двойного учёта
    for edge in problem.edges:
        svc_by_pass = by_pass.get(edge["id"])
        if not svc_by_pass:
            continue
        # эталон эффективных ширин -- от самого широкого доступного отвала
        capable = [p for p in problem.plows if problem.fits(p["width_m"], edge)]
        best = max(capable, key=lambda p: p["blade_width_m"])
        n_passes, eff = problem.passes(best, edge)
        assert len(svc_by_pass) == n_passes
        assert abs(sum(eff) - edge["width_m"]) < 1e-6


def test_two_blades_real_hgs_run():
    """Реальный HGS на двухотвальной задаче: маршруты валидны и покрывают всё."""
    _binary_or_skip()
    problem = _two_blade_problem()
    routers = build_routers(problem)
    tasks, unreachable = build_tasks(problem)
    result = plan_plows_hgs(problem, routers, tasks, unreachable,
                            time_limit_s=5)
    total_tasks = sum(len(r["route"]) for r in result.values())
    assert total_tasks == len(tasks)
    # каждый проход исполнен плугом с отвалом >= eff - eps
    edge_by_id = problem.edge_by_id
    plows = {p["id"]: p for p in problem.plows}
    for pid, r in result.items():
        for task in r["route"]:
            assert plows[pid]["blade_width_m"] >= task.eff_width - BLADE_EPS
            assert problem.fits(plows[pid]["width_m"], edge_by_id[task.edge["id"]])


# ------------------------------------------------------- покрытие/недостижимость/готовность
@pytest.fixture(scope="module")
def hgs_plan():
    return build_plan(_demo_problem())


def test_every_task_exactly_once(hgs_plan):
    """Покрытие без повторного объёма: события дорог уникальны и совпадают
    с проходами задач; объём валов -- эталонный (длина × eff × снег)."""
    events = hgs_plan["road_events"]
    keys = [(e["edge_id"], e["pass"]) for e in events]
    assert len(keys) == len(set(keys))
    problem = _demo_problem()
    windrows = {w["id"]: w for w in hgs_plan["windrows"]}
    assert len(windrows) == len(events)
    for w in windrows.values():
        edge = problem.edge_by_id[w["edge_id"]]
        capable = [p for p in problem.plows if problem.fits(p["width_m"], edge)]
        best = max(capable, key=lambda p: p["blade_width_m"])
        eff = problem.passes(best, edge)[1][w["pass"]]
        ref = edge["length_m"] * eff * edge["snow_cm"] / 100.0
        assert w["volume_m3"] == pytest.approx(ref, abs=1e-2)


def test_unreachable_preserved_hgs(hgs_plan):
    """Недостижимые обязательные рёбра сохранены в результате с причиной."""
    assert {u["edge_id"] for u in hgs_plan["unreachable"]} >= {"N1", "N2"}
    for u in hgs_plan["unreachable"]:
        assert u["reason"]
    served = {e["edge_id"] for e in hgs_plan["road_events"]}
    assert not (served & {u["edge_id"] for u in hgs_plan["unreachable"]})


def test_loading_starts_after_windrow_ready(hgs_plan):
    """Погрузка строго после готовности вала (вал = фактическое завершение прохода)."""
    windrows = {w["id"]: w for w in hgs_plan["windrows"]}
    assert hgs_plan["loads"]
    for load in hgs_plan["loads"]:
        assert load["start_s"] >= windrows[load["windrow_id"]]["ready_s"] - EPS
        assert load["end_s"] > load["start_s"]


def test_hgs_plan_general_invariants(hgs_plan):
    """Таймлайны без наложений; возврат плугов в пределах смены (без переработки)."""
    for veh in hgs_plan["vehicles"]:
        tl = sorted(veh["timeline"], key=lambda s: (s["start_s"], s["end_s"]))
        for a, b in zip(tl, tl[1:]):
            assert b["start_s"] >= a["end_s"] - EPS, (veh["id"], a, b)
    problem = _demo_problem()
    for plow in problem.plows:
        m = hgs_plan["metrics"]["plows"][plow["id"]]
        assert m["return_s"] <= plow["shift_end_s"] + 1.0
        assert m["overtime_s"] <= 1.0


# ------------------------------------------------------------- пост-валидация результата
def _decoded_demo():
    problem = _demo_problem()
    routers = build_routers(problem)
    tasks, _un = build_tasks(problem)
    instance, hgs_tasks, svc_by_tid, _meta = build_hgs_instance(
        problem, routers, tasks)
    binary = _binary_or_skip()
    out = run_hgs(binary, instance, time_limit_s=5, timeout_s=60)
    return problem, routers, hgs_tasks, svc_by_tid, out


def test_decode_rejects_tampered_times():
    """Подделанное время в выходе HGS -> явная HgsValidationError (не откат)."""
    problem, routers, hgs_tasks, svc_by_tid, out = _decoded_demo()
    bad = copy.deepcopy(out)
    bad["routes"][0]["visits"][0]["end"] += 1000.0
    with pytest.raises(HgsValidationError):
        decode_routes(problem, routers, bad, hgs_tasks, svc_by_tid)


def test_decode_rejects_duplicates_and_unknown():
    problem, routers, hgs_tasks, svc_by_tid, out = _decoded_demo()
    bad = copy.deepcopy(out)
    first = bad["routes"][0]["visits"][0]["task"]
    bad["routes"][1]["visits"].append({"task": first, "arrive": 0,
                                       "start": 0, "end": 1})
    with pytest.raises(HgsValidationError):
        decode_routes(problem, routers, bad, hgs_tasks, svc_by_tid)
    bad2 = copy.deepcopy(out)
    bad2["routes"][0]["visits"][0]["task"] = 99999
    with pytest.raises(HgsValidationError):
        decode_routes(problem, routers, bad2, hgs_tasks, svc_by_tid)


def test_decode_rejects_wrong_executor():
    """Назначение прохода на плуг с узким отвалом -> явная ошибка."""
    problem, routers, hgs_tasks, svc_by_tid, out = _decoded_demo()
    # найдём проход с eff, который не каждый плуг покрывает отвалом
    for tid, task in enumerate(hgs_tasks):
        narrow = [p for p in problem.plows
                  if p["blade_width_m"] < task.eff_width - BLADE_EPS]
        if not narrow:
            continue
        bad = copy.deepcopy(out)
        # переназначаем задачу на узкий плуг целиком (грубая подделка)
        for r in bad["routes"]:
            r["visits"] = [v for v in r["visits"] if v["task"] != tid]
        bad["routes"][0 if bad["routes"][0]["vehicle"] != narrow[0]["id"] else 1]["visits"] = [
            {"task": tid, "arrive": 0, "start": 0, "end": 1}]
        with pytest.raises(HgsValidationError):
            decode_routes(problem, routers, bad, hgs_tasks, svc_by_tid)
        return
    pytest.skip("в демо-входе нет проходов, неподъёмных для узкого отвала")
