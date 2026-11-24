# -*- coding: utf-8 -*-
"""Регрессии по итогам аудита (ядро планировщика).

Каждый тест закрывает конкретный дефект, найденный ревью:

* самосвал, который не может доехать до полигона, больше не «вывозит» снег
  телепортом (раньше нулевой перегон давал сегмент dump без to_dump);
* плуг с недостижимым финишем даёт понятную ValueError, а не TypeError
  из ``objective`` на ``None``;
* нулевой возврат плуга не порождает LineString из одной точки;
* повторная задача в выходе HGS ловится валидатором (раньше проверка была
  мёртвой веткой: ``seen`` не мог пересечься с ``unassigned``);
* ``v_empty_kmh <= 0`` у погрузчика/самосвала — понятная ошибка, а не
  ZeroDivisionError в Router;
* ``shift_id`` снимка считается по локальной дате шкалы, а не по смещению,
  в котором записан ``scale_start_utc``;
* ребро без ``width_m`` — CityMapError, а не KeyError.
"""
import copy
import json
import os
import random
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.city_graph import CityMapError, direction_width  # noqa: E402
from shiftplan.hgs_plows import (  # noqa: E402
    HgsValidationError, build_hgs_instance, decode_routes,
)
from shiftplan.model import Problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.plows import build_tasks  # noqa: E402
from shiftplan.router import build_routers  # noqa: E402
from shiftplan.snapshot import build_version  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "examples",
                                      "input.json"))
ISSUED = "2026-11-24T00:00:00Z"


def _base():
    with open(INPUT, encoding="utf-8") as f:
        return json.load(f)


def _with(path, value):
    data = _base()
    keys = path.split(".")
    cur = data
    for key in keys[:-1]:
        cur = cur[int(key)] if isinstance(cur, list) else cur[key]
    last = keys[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value
    return data


def _segments(plan):
    return [seg for veh in plan["vehicles"] for seg in veh["timeline"]]


# ------------------------------------------- недостижимый полигон / финиш
def test_truck_without_route_to_dump_delivers_nothing():
    """Полигон за непроезжим ребром: снег не «вывезен», перегона нет.

    Узел 12 связан только ребром N1/N2 шириной 2.4 м, самосвал 2.5 + 0.5 м
    клиренса туда не проходит. Раньше td подменялся нулём: сегмент dump
    появлялся без to_dump, а loaded_m3 рос.
    """
    plan = build_plan(Problem(_with("dump.node", 12)), engine="swgi")
    segs = _segments(plan)
    assert not [s for s in segs if s.get("purpose") == "to_dump"]
    assert not [s for s in segs if s.get("kind") == "dump"]
    total = plan["metrics"]["total"]
    assert total["loaded_m3"] == 0.0
    assert total["leftover_m3"] == pytest.approx(total["windrow_volume_m3"])
    reasons = {item["reason"] for item in plan.get("leftovers", [])}
    assert any("полигон" in reason for reason in reasons), reasons


def test_plow_with_unreachable_finish_is_clear_error():
    """Финиш плуга за непроезжим ребром -> ValueError с именем плуга."""
    data = _with("vehicles.plows.0.end_node", 12)
    with pytest.raises(ValueError, match="П-01"):
        build_plan(Problem(data), engine="swgi")


def test_zero_return_leg_keeps_geometry_valid():
    """Плуг, который заканчивает работу там же, где финиш, не даёт
    LineString из одной точки (невалидный GeoJSON)."""
    data = _base()
    for edge in data["edges"]:
        edge["required"] = edge["id"] in ("A1",)
    data["vehicles"]["plows"] = data["vehicles"]["plows"][:1]
    data["vehicles"]["plows"][0]["end_node"] = 1  # A1 ведёт 0 -> 1
    plan = build_plan(Problem(data), engine="swgi")
    for seg in _segments(plan):
        geometry = seg.get("geometry") or {}
        if geometry.get("type") == "LineString":
            assert len(geometry["coordinates"]) >= 2, seg


# ------------------------------------------------- дубли в выходе HGS
def test_decode_rejects_duplicate_task():
    """Повторный визит ловится валидатором, а не молча дублирует вал.

    Времена первого визита считаем ровно так же, как их считает decode_routes,
    чтобы проверка сработала именно на дубле, а не на арифметике.
    """
    problem = Problem(_base())
    routers = build_routers(problem)
    tasks, _unreachable = build_tasks(problem)
    _instance, hgs_tasks, svc_by_tid, _meta = build_hgs_instance(
        problem, routers, tasks)
    assert hgs_tasks
    task = hgs_tasks[0]
    plow = next((p for p in problem.plows if p["id"] in svc_by_tid[0]), None)
    if plow is None:
        pytest.skip("у задачи 0 нет допустимого исполнителя")
    travel, _path = routers[plow["id"]].travel(plow["start_node"],
                                               task.start_node)
    if travel is None:
        pytest.skip("перегон до задачи 0 недостижим")
    arrive = float(plow["shift_start_s"]) + travel
    start = max(arrive, task.ready_s)
    visit = {"task": 0, "arrive": arrive, "start": start,
             "end": start + svc_by_tid[0][plow["id"]]}
    out = {"status": "ok",
           "routes": [{"vehicle": plow["id"],
                       "visits": [dict(visit), dict(visit)],
                       "return_time": 0.0}],
           "unassigned": []}
    with pytest.raises(HgsValidationError, match="дважды"):
        decode_routes(problem, routers, out, hgs_tasks, svc_by_tid)


def test_decode_rejects_task_both_served_and_unassigned():
    problem = Problem(_base())
    routers = build_routers(problem)
    tasks, _unreachable = build_tasks(problem)
    _instance, hgs_tasks, svc_by_tid, _meta = build_hgs_instance(
        problem, routers, tasks)
    out = {"status": "ok",
           "routes": [{"vehicle": problem.plows[0]["id"],
                       "visits": [], "return_time": 0.0}],
           "unassigned": [0]}
    with pytest.raises(HgsValidationError):
        decode_routes(problem, routers, out, hgs_tasks, svc_by_tid)


# ------------------------------------------------- нулевые скорости машин
@pytest.mark.parametrize("cls", ["loaders", "trucks"])
def test_zero_empty_speed_is_clear_error(cls):
    """v_empty_kmh = 0 у погрузчика/самосвала -> ValueError, не ZeroDivisionError."""
    data = _base()
    data["vehicles"][cls][0]["v_empty_kmh"] = 0
    with pytest.raises(ValueError, match="v_empty_kmh"):
        build_plan(Problem(data), engine="swgi")


# ------------------------------------------------------- shift_id по tz
def test_shift_id_uses_local_scale_date():
    """Один момент как Z и как +12:00 даёт один и тот же shift_id."""
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo("Asia/Kamchatka")
    except Exception:  # pragma: no cover - на Windows без tzdata
        pytest.skip("нет базы часовых поясов (tzdata): shift_id по tz не проверить")
    plan = build_plan(Problem(_base()), engine="swgi")
    local = Problem(_with("meta.scale_start_utc", "2026-11-23T00:00:00+12:00"))
    utc = Problem(_with("meta.scale_start_utc", "2026-11-22T12:00:00Z"))
    local_ver = build_version(local, plan, engine="swgi", issued_at_utc=ISSUED)
    utc_ver = build_version(utc, plan, engine="swgi", issued_at_utc=ISSUED)
    assert local_ver["shift_id"] == "kamchatka-demo/2026-11-23"
    assert utc_ver["shift_id"] == local_ver["shift_id"]


# --------------------------------------------------- ширина ребра в графе
def test_direction_width_missing_is_city_map_error():
    edge = {"id": "X1", "from_node": 0, "to_node": 1, "length_m": 10.0}
    with pytest.raises(CityMapError, match="width_m"):
        direction_width(copy.deepcopy(edge))


# ------------------------------------------------- симулятор: GPS и шкала
def test_gps_gap_is_bound_to_tracker():
    """Разрыв привязан к трекеру машины и реально режет точки.

    Раньше tracker_id оставался None, _in_gaps никогда не срабатывал и в
    gps.csv не было пропусков, хотя manifest сообщал о разрыве.
    """
    from shiftplan.simulator.simulate import _in_gaps, _plan_gap
    legs = {"П-01": [{"kind": "travel", "start_s": 0.0, "end_s": 3600.0,
                      "geometry": {"type": "LineString",
                                   "coordinates": [[158.60, 53.0],
                                                   [158.70, 53.0]]}}]}
    tracker_of = {"П-01": "TRK-01"}
    gaps = []
    event = _plan_gap(legs, random.Random(7), gaps, None, tracker_of)
    assert event is not None
    assert gaps[0]["tracker_id"] == "TRK-01"
    middle = (gaps[0]["from_rel"] + gaps[0]["to_rel"]) / 2.0
    assert _in_gaps(gaps, "TRK-01", middle)
    assert not _in_gaps(gaps, "TRK-01", 0.0)
    assert gaps[0]["from_rel"] >= 60.0
    assert gaps[0]["to_rel"] <= 3600.0


def test_segment_meters_scales_longitude_by_cosine():
    """0.01° по параллели на 53° — это ~670 м, а не 1113 м."""
    from shiftplan.simulator.simulate import segment_meters
    assert segment_meters((158.60, 53.0), (158.61, 53.0)) == \
        pytest.approx(669.9, abs=2.0)
    assert segment_meters((158.60, 53.0), (158.60, 53.01)) == \
        pytest.approx(1113.2, abs=2.0)


def test_input_json_carries_the_day_scale_start(tmp_path, monkeypatch):
    """input.json пишется уже с датой дня, а не с датой базовой карты."""
    from datetime import date

    from shiftplan.simulator import simulate as sim

    def stop(*_args, **_kwargs):
        raise RuntimeError("stop after input.json")

    monkeypatch.setattr(sim, "build_plan", stop)
    out_dir = tmp_path / "day"
    with pytest.raises(RuntimeError, match="stop after input.json"):
        sim.run_day(_base(), date(2026, 11, 25), 7, [], hgs_binary=None,
                    hgs_time_limit=1, hgs_seed=1, out_dir=str(out_dir))
    written = json.loads((out_dir / "input.json").read_text(encoding="utf-8"))
    assert written["meta"]["scale_start_utc"].startswith("2026-11-25")


# --------------------------------------------- консоль без кириллицы (cp1252)
@pytest.mark.parametrize("module", ["shiftplan.cli", "shiftplan.simulator",
                                    "shiftplan.city_map",
                                    "shiftplan.simulator.demo"])
def test_help_survives_non_cyrillic_console(module):
    """`--help` печатает справку, а не падает UnicodeEncodeError.

    На Windows с cp1252/cp437 argparse падал на первой же русской строке
    описания; лечится configure_stdio() в начале main().
    """
    import subprocess

    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    proc = subprocess.run([sys.executable, "-m", module, "--help"],
                          capture_output=True, env=env, cwd=ROOT, timeout=120)
    text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
    assert proc.returncode == 0, text[-400:]
    assert "usage:" in text
    assert "UnicodeEncodeError" not in text
    assert "Traceback" not in text
