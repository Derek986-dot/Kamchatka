"""Ежедневный генератор синтетических смен (задание №3).

CLI (запуск из каталога ``backend/shiftplan``):

    python -m shiftplan.simulator --map input.json --out out/sim \
        [--start 2026-11-23] [--days N] [--seed 7] [--preset short|full] \
        [--hgs PATH] [--hgs-time-limit 10] [--hgs-seed 1] [--replay]

Что делает один запуск:

1. На каждую календарную дату периода собирает сменный вход из базовой
   карты/парка с воспроизводимыми (rng от ``seed:дата``) вариациями погоды
   (снег по рёбрам), состава парка (доступность техники) и набора требуемых
   задач (``required`` второстепенных рёбер). Вариации не меняют геометрию и
   проходимость. Затем вызывается штатный ``shiftplan.build_plan`` с реальным
   HGS и снимок выданного плана пишется через ``shiftplan.domain.snapshot`` с
   детерминированным моментом выдачи (начало шкалы) — повторный запуск даёт
   тот же ``plan_version_id``.
2. Поверх графа симулируется исполнение: устойчивое скрытое отклонение —
   замедление работы плугов на подъёмах (slope_pct >= 4), множитель 1.35;
   независимые разовые события — остановка, перекрытие с достижимым объездом,
   перевыдача задания с временем вступления в силу (дописывается версия
   снимка через реальную перевыдачу HGS-плана), пропуск назначения, разрыв
   GPS, шум координат. Связность и направления движения сохраняются.
   Погрузка/вывоз пересчитываются по фактической готовности валов после
   смоделированной работы плугов.
3. На каждую дату пишутся: ``input.json`` (сменный вход), ``plan.json``,
   ``snapshot.json`` (снимок выданного плана), ``gps.csv`` (формат №2,
   время с явным UTC-смещением +12:00, Asia/Kamchatka), ``trackers.csv``
   (справочник привязки) и ``truth.json`` — истинные режимы, причины,
   покрытие, параметры генератора и время отдельных событий. Всё помечено
   ``synthetic: true``. Truth не попадает в аналитику — только в проверки.
4. В корне вывода — ``manifest.json``: даты, seed, версии планировщика/HGS,
   разнообразие маршрутов, эпизоды по типам, размеры выборок целевой группы,
   holdout-даты (последние дни периода, без разовых событий), sha256 GPS и
   результаты приёмочных проверок (валидация снимков, импорт каждого трека
   через модуль №2 с повтором на идемпотентность).
5. ``--replay`` повторно воспроизводит сохранённые снимки без вызова HGS:
   исполнение и GPS восстанавливаются байт-в-байт (rng детерминирован), что
   сравнивается по хэшам GPS. Время исполнения планировщика в сравнение не
   входит.

Пресеты: ``short`` — 3 дня, все типы событий (отладка); ``full`` — 12 дней,
целевая группа (плуги на подъёмах) набирает достаточную выборку на ранних и
поздних сменах, последние 2 дня зарезервированы для проверки.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone

from shiftplan.analytics.gps import import_gps  # noqa: E402
from shiftplan.console import configure_stdio  # noqa: E402
from shiftplan.domain.model import Problem  # noqa: E402
from shiftplan.domain.snapshot import build_version, validate_store  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402

SIMULATOR_VERSION = "shiftplan.simulator/1"
TZ_KAMCHATKA = timezone(timedelta(hours=12))  # Asia/Kamchatka, без DST
SYSTEMATIC = {"class": "plow", "slope_pct_min": 4.0, "factor": 1.35}
TARGET_EDGE_IDS = ("E1", "E2", "I1", "I2")  # slope_pct 4 и 8 в демо-карте


def resolve_target_edges(problem, explicit=None):
    """Целевые рёбра выборки калибровки и источник решения.

    Приоритет: явный список (CLI) -> ``meta.target_edges`` -> демо-набор,
    если такие id есть в графе -> все рёбра с уклоном не ниже порога
    ``SYSTEMATIC``. Возвращает ``(ids, source)``; source нужен для
    предупреждения, когда используется вывод по уклону.
    """

    def _ids(values):
        return [str(v) for v in values]

    if explicit:
        return _ids(explicit), "explicit"
    meta_ids = problem.meta.get("target_edges")
    if meta_ids:
        return _ids(meta_ids), "meta"
    edge_ids = {str(e["id"]) for e in problem.edges}
    demo = [eid for eid in TARGET_EDGE_IDS if eid in edge_ids]
    if demo:
        return demo, "demo"
    steep = [
        str(e["id"])
        for e in problem.edges
        if float(e.get("slope_pct", 0)) >= SYSTEMATIC["slope_pct_min"]
    ]
    return steep, "slope"


PRESETS = {
    "short": {
        "days": 3,
        # типы разовых событий по индексу дня (каждый тип присутствует)
        "events": [
            ["stop", "gps_gap", "noise", "equipment"],
            ["closure", "skip", "noise"],
            ["reassignment", "stop", "noise"],
        ],
        "holdout": 1,
    },
    "full": {
        "days": 12,
        "events": [
            ["stop", "noise", "equipment"],
            ["closure", "gps_gap", "noise"],
            ["reassignment", "noise"],
            ["stop", "skip", "noise", "equipment"],
            ["closure", "stop", "noise"],
            ["gps_gap", "noise"],
            ["reassignment", "closure", "noise"],
            ["stop", "gps_gap", "noise", "equipment"],
            ["skip", "stop", "noise"],
        ],
        "holdout": 2,
    },
}
EPS = 1e-9


class SimulateError(RuntimeError):
    """Сценарий не построен: понятная ошибка без внутренних деталей."""


# ------------------------------------------------------------------ время
def iso_utc(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def iso_local(dt):
    """ISO 8601 с явным UTC-смещением +12:00 (Asia/Kamchatka)."""
    return dt.astimezone(TZ_KAMCHATKA).isoformat(timespec="seconds")


# ------------------------------------------------------------------ вариации дня
def vary_day(base, day_seed, target_edge_ids=TARGET_EDGE_IDS):
    """Воспроизводимый сменный вход: погода (снег), состав парка, набор
    задач. Геометрия и проходимость не меняются; целевые рёбра подъёмов
    остаются обязательными, чтобы выборка группы не обнулялась."""
    rng = random.Random(f"{day_seed}:var")
    targets = {str(eid) for eid in target_edge_ids}
    data = json.loads(json.dumps(base))
    info = {"snow_changes": 0, "absent_vehicles": [], "optional_edges": []}

    for e in data["edges"]:
        delta = rng.choice([-1, 0, 0, 0, 1, 2])
        if delta:
            e["snow_cm"] = max(1, int(e.get("snow_cm", 0)) + delta)
            info["snow_changes"] += 1

    vehicles = data["vehicles"]
    if len(vehicles["plows"]) > 1 and rng.random() < 0.3:
        absent = vehicles["plows"].pop()
        info["absent_vehicles"].append(absent["id"])
    if len(vehicles["trucks"]) > 1 and rng.random() < 0.3:
        absent = vehicles["trucks"].pop()
        info["absent_vehicles"].append(absent["id"])

    # набор требуемых задач: часть второстепенных рёбер делается необязательной
    candidates = [
        e
        for e in data["edges"]
        if e["id"] not in targets
        and float(e.get("slope_pct", 0)) < SYSTEMATIC["slope_pct_min"]
        and int(e.get("priority", 3)) >= 3
    ]
    rng.shuffle(candidates)
    for e in candidates[: rng.randint(1, 2)]:
        e["required"] = False
        info["optional_edges"].append(e["id"])
    return data, info


# ------------------------------------------------------------------ граф/пути
def _edge_time(problem, edge, speed_ms):
    t = float(edge["length_m"]) / speed_ms
    return t + problem.traffic_lights.get(edge["to_node"], 0.0)


def shortest_path(problem, src, dst, speed_ms, width_m, closed_edge=None):
    """Dijkstra по направленному графу (только проходимые для машины рёбра).
    closed_edge — перекрытое направленное ребро (объезд). Возвращает
    (время_с, [узлы], [edge_ids]) или None, если недостижимо."""
    import heapq

    adj = {}
    for e in problem.edges:
        if closed_edge is not None and e["id"] == closed_edge:
            continue
        if not problem.fits(width_m, e):
            continue
        adj.setdefault(e["from_node"], []).append(
            (e["to_node"], _edge_time(problem, e, speed_ms), e["id"])
        )
    if src == dst:
        return 0.0, [src], []
    dist = {src: 0.0}
    prev = {}
    pq = [(0.0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, float("inf")) + EPS:
            continue
        if u == dst:
            break
        for v, t, eid in adj.get(u, []):
            nd = d + t
            if nd < dist.get(v, float("inf")) - EPS:
                dist[v] = nd
                prev[v] = (u, eid)
                heapq.heappush(pq, (nd, v))
    if dst not in dist:
        return None
    nodes = [dst]
    edges = []
    while nodes[-1] != src:
        u, eid = prev[nodes[-1]]
        nodes.append(u)
        edges.append(eid)
    nodes.reverse()
    edges.reverse()
    return dist[dst], nodes, edges


def _node_path(problem, edge_ids):
    e0 = problem.edge_by_id[edge_ids[0]]
    return [e0["from_node"]] + [problem.edge_by_id[e]["to_node"] for e in edge_ids]


# ------------------------------------------------------------------ исполнение
def _plow_speed(problem, plow):
    return problem.empty_speed_ms(plow)


def _shift_later(legs, t, delta):
    for leg in legs:
        if leg["start_s"] >= t - EPS and leg.get("_moved") is not True:
            leg["start_s"] += delta
            leg["end_s"] += delta


def apply_bias(problem, legs_by_vehicle, vehicle_meta):
    """Устойчивое скрытое отклонение: замедление работы плугов на подъёмах."""
    biased = []
    for vid, legs in legs_by_vehicle.items():
        if vehicle_meta[vid]["class"] != SYSTEMATIC["class"]:
            continue
        for i, leg in enumerate(legs):
            if leg["kind"] != "work":
                continue
            edge = problem.edge_by_id[leg["edge_id"]]
            if float(edge.get("slope_pct", 0)) < SYSTEMATIC["slope_pct_min"]:
                continue
            dur = leg["end_s"] - leg["start_s"]
            delta = dur * (SYSTEMATIC["factor"] - 1.0)
            leg["end_s"] += delta
            leg["_biased"] = True
            _shift_later(legs[i + 1 :], leg["end_s"] - delta, delta)
            biased.append(
                {
                    "vehicle_id": vid,
                    "edge_id": leg["edge_id"],
                    "pass": leg.get("pass"),
                    "slope_pct": edge["slope_pct"],
                    "planned_s": round(dur, 3),
                    "actual_s": round(dur * SYSTEMATIC["factor"], 3),
                }
            )
    return biased


def apply_stop(legs_by_vehicle, vehicle_meta, rng):
    """Разовая остановка: разрыв движущегося шага на два с паузой."""
    moving = [
        (vid, i, leg)
        for vid, legs in legs_by_vehicle.items()
        for i, leg in enumerate(legs)
        if leg["kind"] in ("travel", "work") and leg["end_s"] - leg["start_s"] > 240
    ]
    if not moving:
        return None
    vid, i, leg = rng.choice(moving)
    dur = leg["end_s"] - leg["start_s"]
    frac = rng.uniform(0.2, 0.8)
    pause = rng.uniform(180.0, 600.0)
    t_split = leg["start_s"] + dur * frac
    pos = interp_position(leg["geometry"]["coordinates"], frac)

    first = dict(leg, end_s=t_split)
    first.pop("_biased", None)
    stop = {
        "kind": "stop",
        "start_s": t_split,
        "end_s": t_split + pause,
        "geometry": {"type": "Point", "coordinates": pos},
    }
    second = dict(leg, start_s=t_split + pause, end_s=leg["end_s"] + pause)
    legs = legs_by_vehicle[vid]
    legs[i : i + 1] = [first, stop, second]
    _shift_later(legs[i + 3 :], second["end_s"] - pause, pause)
    return {
        "type": "stop",
        "vehicle_id": vid,
        "interval_utc_rel": [t_split, t_split + pause],
        "duration_s": round(pause, 3),
        "reason": "synthetic_stop",
    }


def apply_closure(problem, legs_by_vehicle, vehicle_meta, rng):
    """Перекрытие направленного ребра с достижимым объездом по графу."""
    cands = [
        (vid, i, leg)
        for vid, legs in legs_by_vehicle.items()
        for i, leg in enumerate(legs)
        if leg["kind"] == "travel" and leg.get("edge_ids")
    ]
    if not cands:
        return None
    for _ in range(10):
        vid, i, leg = rng.choice(cands)
        edge_ids = leg["edge_ids"]
        meta = vehicle_meta[vid]
        speed = meta["speed_ms"]
        nodes = _node_path(problem, edge_ids)
        k = rng.randrange(len(edge_ids))
        closed = edge_ids[k]
        det = shortest_path(
            problem, nodes[k], nodes[k + 1], speed, meta["width_m"], closed_edge=closed
        )
        if det is None:
            continue
        det_t, det_nodes, det_edges = det
        if not det_edges:
            continue  # объезда нет (параллельных рёбер нет) — ищем другое
        times = [_edge_time(problem, problem.edge_by_id[e], speed) for e in edge_ids]
        scale = (leg["end_s"] - leg["start_s"]) / max(sum(times), EPS)
        coords = leg["geometry"]["coordinates"]
        start = leg["start_s"]
        seg1 = dict(
            leg,
            end_s=start + scale * sum(times[:k]),
            edge_ids=edge_ids[:k],
            geometry={"type": "LineString", "coordinates": coords[: k + 1]},
            purpose="detour_closure",
        )
        detour = {
            "kind": "travel",
            "start_s": seg1["end_s"],
            "end_s": seg1["end_s"] + scale * det_t,
            "from_node": nodes[k],
            "to_node": nodes[k + 1],
            "purpose": "detour_closure",
            "edge_ids": det_edges,
            "closed_edge": closed,
            "geometry": {
                "type": "LineString",
                "coordinates": [problem.node_lonlat(n) for n in det_nodes],
            },
        }
        seg2 = dict(
            leg,
            start_s=detour["end_s"],
            end_s=detour["end_s"] + scale * sum(times[k + 1 :]),
            edge_ids=edge_ids[k + 1 :],
            geometry={"type": "LineString", "coordinates": coords[k + 1 :]},
            purpose="detour_closure",
        )
        delta = seg2["end_s"] - leg["end_s"]
        legs = legs_by_vehicle[vid]
        legs[i : i + 1] = [seg1, detour, seg2]
        _shift_later(legs[i + 3 :], leg["end_s"], delta)
        return {
            "type": "closure",
            "vehicle_id": vid,
            "edge_id": closed,
            "from_node": nodes[k],
            "to_node": nodes[k + 1],
            "detour_edge_ids": det_edges,
            "interval_utc_rel": [start, seg2["end_s"]],
            "reason": "closure",
        }
    return None


def apply_skip(problem, legs_by_vehicle, vehicle_meta, rng):
    """Пропуск назначения: рабочий проход не выполняется (без сдвига
    остальных шагов машины — образуется простой)."""
    cands = [
        (vid, i, leg)
        for vid, legs in legs_by_vehicle.items()
        for i, leg in enumerate(legs)
        if leg["kind"] == "work"
        and float(problem.edge_by_id[leg["edge_id"]].get("slope_pct", 0))
        < SYSTEMATIC["slope_pct_min"]
    ]
    if not cands:
        return None
    vid, i, leg = rng.choice(cands)
    legs_by_vehicle[vid].pop(i)
    return {
        "type": "skip",
        "vehicle_id": vid,
        "task_id": f"Т-{leg['edge_id']}-{leg.get('pass')}",
        "edge_id": leg["edge_id"],
        "interval_utc_rel": [leg["start_s"], leg["end_s"]],
        "reason": "synthetic_skip",
    }


def apply_reassignment(problem, legs_by_vehicle, vehicle_meta, rng):
    """Перевыдача задания другому плугу с временем вступления в силу.
    Возвращает (event, t_eff, task_leg), событие применяется к факту; версия
    снимка дописывается вызывающим кодом через реальную перевыдачу."""
    plows = [vid for vid, m in vehicle_meta.items() if m["class"] == "plow"]
    if len(plows) < 2:
        return None
    cands = [
        (vid, i, leg)
        for vid in plows
        for i, leg in enumerate(legs_by_vehicle[vid])
        if leg["kind"] == "work"
        and float(problem.edge_by_id[leg["edge_id"]].get("slope_pct", 0))
        < SYSTEMATIC["slope_pct_min"]
    ]
    if not cands:
        return None
    vid_a, i, leg = rng.choice(cands)
    vid_b = rng.choice([p for p in plows if p != vid_a])
    edge = problem.edge_by_id[leg["edge_id"]]
    dur = leg["end_s"] - leg["start_s"]
    t_eff = leg["start_s"]

    b_legs = legs_by_vehicle[vid_b]
    overlap = [l for l in b_legs if l["start_s"] < t_eff + dur and l["end_s"] > t_eff]
    if overlap:
        return None  # получатель занят — сценарий не применим в этот день

    # позиция получателя к моменту вступления в силу
    pos_node = vehicle_meta[vid_b]["start_node"]
    for l in b_legs:
        if l["end_s"] <= t_eff + EPS:
            pos_node = l.get("to_node", pos_node)
    speed = vehicle_meta[vid_b]["speed_ms"]
    width = vehicle_meta[vid_b]["width_m"]
    path = shortest_path(problem, pos_node, edge["from_node"], speed, width)
    if path is None:
        return None
    travel_t, travel_nodes, travel_edges = path

    legs_by_vehicle[vid_a].pop(i)
    block = []
    end_travel = t_eff + travel_t
    if travel_edges:
        block.append(
            {
                "kind": "travel",
                "start_s": t_eff,
                "end_s": end_travel,
                "from_node": pos_node,
                "to_node": edge["from_node"],
                "purpose": "reassignment",
                "edge_ids": travel_edges,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [problem.node_lonlat(n) for n in travel_nodes],
                },
            }
        )
    work = dict(leg, start_s=end_travel, end_s=end_travel + dur)
    block.append(work)
    delta = end_travel + dur - t_eff
    _shift_later(b_legs, t_eff, delta)
    b_legs.extend(block)
    b_legs.sort(key=lambda l: l["start_s"])
    return (
        {
            "type": "reassignment",
            "task_id": f"Т-{leg['edge_id']}-{leg.get('pass')}",
            "edge_id": leg["edge_id"],
            "from_vehicle_id": vid_a,
            "to_vehicle_id": vid_b,
            "effective_from_rel": t_eff,
            "interval_utc_rel": [t_eff, end_travel + dur],
            "reason": "dispatcher_change",
        },
        t_eff,
        leg,
    )


def retime_loading(problem, plan, legs_by_vehicle):
    """Погрузка/вывоз по фактической готовности валов после смоделированной
    работы плугов. Неготовые/пропущенные валы не погружаются."""
    actual_ready = {}
    for legs in legs_by_vehicle.values():
        for leg in legs:
            if leg["kind"] == "work":
                actual_ready[f"В-{leg['edge_id']}-{leg.get('pass')}"] = leg["end_s"]
    {w["id"]: w["ready_s"] for w in plan["windrows"]}

    loader_id = plan["vehicles"][[v["class"] for v in plan["vehicles"]].index("loader")]["id"]
    shift_end = float(problem.loaders[0]["shift_end_s"])
    loader_finish = {}
    not_loaded = []
    new_tl = []
    avail = 0.0
    for leg in legs_by_vehicle[loader_id]:
        kind = leg["kind"]
        dur = leg["end_s"] - leg["start_s"]
        if kind == "wait":
            continue  # ожидания пересчитываются от фактической готовности
        if kind == "travel":
            s = max(leg["start_s"], avail)
            new_tl.append(dict(leg, start_s=s, end_s=s + dur))
            avail = s + dur
            continue
        if kind == "load":
            wid = leg["windrow_id"]
            ready = actual_ready.get(wid)
            if ready is None or ready > shift_end:
                not_loaded.append(wid)
                continue
            s = max(leg["start_s"], avail, ready)
            if s > avail + EPS:
                new_tl.append(
                    {
                        "kind": "wait",
                        "start_s": avail,
                        "end_s": s,
                        "point_node": leg["point_node"],
                        "reason": "windrow_not_ready",
                    }
                )
            new_leg = dict(leg, start_s=s, end_s=s + dur)
            new_tl.append(new_leg)
            loader_finish[leg["event_id"]] = s + dur
            avail = s + dur
    legs_by_vehicle[loader_id] = new_tl

    dropped_events = set()
    for w in plan["windrows"]:
        if w["id"] not in actual_ready or w["id"] in not_loaded:
            for l in plan["loads"]:
                if l["windrow_id"] == w["id"]:
                    dropped_events.add(l["event_id"])
    for veh in plan["vehicles"]:
        if veh["class"] != "truck":
            continue
        out = []
        prev_end = None
        for leg in legs_by_vehicle[veh["id"]]:
            kind = leg["kind"]
            dur = leg["end_s"] - leg["start_s"]
            if kind == "wait":
                continue
            if leg.get("event_id") in dropped_events:
                continue
            s = leg["start_s"] if prev_end is None else max(leg["start_s"], prev_end)
            if kind == "load":
                s = max(s, loader_finish.get(leg["event_id"], s))
            if prev_end is not None and s > prev_end + EPS:
                out.append(
                    {
                        "kind": "wait",
                        "start_s": prev_end,
                        "end_s": s,
                        "point_node": leg.get("point_node"),
                        "reason": "loader_busy",
                    }
                )
            out.append(dict(leg, start_s=s, end_s=s + dur))
            prev_end = s + dur
        legs_by_vehicle[veh["id"]] = out
    return {"not_loaded_windrows": sorted(not_loaded), "loader_finish": loader_finish}


# ------------------------------------------------------------------ геометрия
def _cum_lengths(coords):
    cum = [0.0]
    for (x1, y1), (x2, y2) in zip(coords, coords[1:], strict=False):
        cum.append(cum[-1] + math.hypot(x2 - x1, y2 - y1))
    return cum


M_PER_DEG_LAT = 111_320.0


def segment_meters(a, b):
    """Длина отрезка (lon, lat) в метрах: долгота сжимается на cos(широты).

    Без cos(lat) движение вдоль параллели на широте 53° завышалось в 1.66 раза,
    а вместе с ним и скорость в gps.csv.
    """
    cos_lat = math.cos(math.radians((a[1] + b[1]) / 2.0)) or 1e-9
    return math.hypot((b[0] - a[0]) * cos_lat, b[1] - a[1]) * M_PER_DEG_LAT


def interp_position(coords, frac):
    cum = _cum_lengths(coords)
    total = cum[-1]
    if total < EPS:
        return list(coords[0])
    target = total * min(max(frac, 0.0), 1.0)
    for i in range(1, len(cum)):
        if cum[i] >= target:
            seg = cum[i] - cum[i - 1]
            f = 0.0 if seg < EPS else (target - cum[i - 1]) / seg
            x1, y1 = coords[i - 1]
            x2, y2 = coords[i]
            return [x1 + (x2 - x1) * f, y1 + (y2 - y1) * f]
    return list(coords[-1])


def _heading(p1, p2):
    lat = math.radians((p1[1] + p2[1]) / 2.0)
    dlon, dlat = p2[0] - p1[0], p2[1] - p1[1]
    return round((math.degrees(math.atan2(dlon * math.cos(lat), dlat)) + 360.0) % 360.0, 1)


# ------------------------------------------------------------------ GPS
def generate_gps(
    problem,
    legs_by_vehicle,
    scale_start_utc,
    exec_rng,
    *,
    gaps,
    noise_sigma_m,
    equipment_signal,
    tracker_of,
):
    """Точки по фактическим таймлайнам. Формат CSV — docs/gps-csv.md (№2)."""
    rows = []
    seq = 0
    for vid in sorted(legs_by_vehicle):
        tracker = tracker_of[vid]
        vclass = vid.split("-")[0]
        last_emitted_t = None
        for leg in sorted(legs_by_vehicle[vid], key=lambda l: l["start_s"]):
            start = leg["start_s"]
            end = leg["end_s"]
            geom = leg.get("geometry") or {}
            # План хранит GeoJSON geometry, а исполняемый таймлайн иногда
            # получает уже список координат (например, у синтетического
            # объезда). Нормализуем оба варианта до одного представления.
            if isinstance(geom, dict):
                coords = geom.get("coordinates") or []
                geom.get("type")
            else:
                coords = geom
            dur = end - start
            if leg["kind"] in ("travel", "work") and dur > EPS and coords:
                # Work passages need enough points for directed matching;
                # travel keeps the original lower-frequency sampling.
                step = (
                    exec_rng.uniform(3.0, 5.0)
                    if leg["kind"] == "work"
                    else exec_rng.uniform(5.0, 15.0)
                )
                n = max(1, int(round(dur / step)))
                prev_pos = None
                for i in range(n + 1):
                    t = start + dur * i / n
                    frac = i / n
                    pos = interp_position(coords, frac)
                    seg_speed = 0.0
                    heading = ""
                    if prev_pos is not None:
                        dt = dur / n
                        seg_m = segment_meters(prev_pos, pos)
                        seg_speed = round(seg_m / dt * 3.6, 1)
                        heading = _heading(prev_pos, pos)
                    elif i < n:
                        # The first moving fix also carries direction, which
                        # disambiguates parallel/opposite directed edges.
                        next_pos = interp_position(coords, (i + 1) / n)
                        heading = _heading(pos, next_pos)
                    prev_pos = pos
                    if last_emitted_t is not None and t <= last_emitted_t + EPS:
                        continue
                    if _in_gaps(gaps, tracker, t):
                        continue
                    seq += 1
                    rows.append(
                        _gps_row(
                            problem,
                            seq,
                            tracker,
                            scale_start_utc,
                            t,
                            pos,
                            noise_sigma_m,
                            seg_speed,
                            heading,
                            leg,
                            vclass,
                            equipment_signal,
                        )
                    )
                    last_emitted_t = t
            else:
                # стационарная операция: точки раз в ~60 с
                if coords and isinstance(coords[0], (int, float)):
                    pos = coords
                elif coords:
                    pos = coords[0]
                else:
                    node = (
                        leg.get("point_node")
                        if leg.get("point_node") is not None
                        else leg.get("to_node")
                    )
                    if node is None:
                        node = leg.get("from_node", 0)
                    pos = problem.node_lonlat(node)
                times = (
                    [start] if dur < EPS else [start + k * 60.0 for k in range(int(dur // 60) + 1)]
                )
                if dur > EPS and (not times or times[-1] < end - EPS):
                    times.append(end)
                for t in times:
                    if last_emitted_t is not None and t <= last_emitted_t + EPS:
                        continue
                    if _in_gaps(gaps, tracker, t):
                        continue
                    seq += 1
                    rows.append(
                        _gps_row(
                            problem,
                            seq,
                            tracker,
                            scale_start_utc,
                            t,
                            pos,
                            noise_sigma_m,
                            0.0,
                            "",
                            leg,
                            vclass,
                            equipment_signal,
                        )
                    )
                    last_emitted_t = t
    rows.sort(key=lambda r: (r["timestamp"], r["tracker_id"]))
    return rows


def _in_gaps(gaps, tracker, t):
    return any(g["tracker_id"] == tracker and g["from_rel"] <= t < g["to_rel"] for g in gaps)


def _gps_row(
    problem,
    seq,
    tracker,
    scale_start_utc,
    t,
    pos,
    sigma_m,
    speed_kmh,
    heading,
    leg,
    vclass,
    equipment_signal,
):
    lat, lon = pos[1], pos[0]
    if sigma_m > 0:
        lat += problem_rng_gauss(seq, sigma_m) / 111320.0
        lon += problem_rng_gauss(seq + 1, sigma_m) / (
            111320.0 * math.cos(math.radians(lat)) or 1e-9
        )
    dt = scale_start_utc + timedelta(seconds=float(t))
    equipment = ""
    ignition = "on"
    if equipment_signal and vclass == "П":
        equipment = "blade_down" if leg["kind"] == "work" else "blade_up"
    return {
        "tracker_id": tracker,
        "timestamp": iso_local(dt),
        "lat": round(lat, 7),
        "lon": round(lon, 7),
        "source_point_id": f"SIM-{seq:06d}",
        "accuracy_m": round(3.0 + (seq % 50) / 10.0, 1),
        "speed_kmh": speed_kmh if speed_kmh else "",
        "heading_deg": heading,
        "ignition": ignition,
        "equipment_state": equipment,
    }


_noise_cache = {}


def problem_rng_gauss(key, sigma_m):
    """Детерминированный «шум»: гауссово отклонение от хэша ключа."""
    if key not in _noise_cache:
        seed = hashlib.sha256(f"noise:{key}".encode()).hexdigest()
        _noise_cache[key] = random.Random(seed)
    return _noise_cache[key].gauss(0.0, sigma_m)


GPS_HEADERS = (
    "tracker_id",
    "timestamp",
    "lat",
    "lon",
    "source_point_id",
    "accuracy_m",
    "speed_kmh",
    "heading_deg",
    "ignition",
    "equipment_state",
)


def write_gps_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=GPS_HEADERS)
        w.writeheader()
        w.writerows(rows)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ день
def _vehicle_meta(problem):
    meta = {}
    for p in problem.plows:
        meta[p["id"]] = {
            "class": "plow",
            "speed_ms": _plow_speed(problem, p),
            "width_m": float(p["width_m"]),
            "start_node": p["start_node"],
        }
    for l in problem.loaders:
        meta[l["id"]] = {
            "class": "loader",
            "speed_ms": problem.empty_speed_ms(l),
            "width_m": float(l["width_m"]),
            "start_node": l["base_node"],
        }
    for t in problem.trucks:
        meta[t["id"]] = {
            "class": "truck",
            "speed_ms": problem.empty_speed_ms(t),
            "width_m": float(t["width_m"]),
            "start_node": t["start_node"],
        }
    return meta


def run_day(
    base,
    day_date,
    scenario_seed,
    preset_events,
    *,
    hgs_binary,
    hgs_time_limit,
    hgs_seed,
    out_dir,
    replay=False,
    prev_gps_hash=None,
    target_edge_ids=TARGET_EDGE_IDS,
    target_source="demo",
):
    """Один день: вход -> план (HGS) -> исполнение -> GPS/truth/manifest."""
    day_seed = f"{scenario_seed}:{day_date.isoformat()}"
    os.makedirs(out_dir, exist_ok=True)
    input_path = os.path.join(out_dir, "input.json")

    if replay:
        with open(input_path, encoding="utf-8") as f:
            data = json.load(f)
        with open(os.path.join(out_dir, "snapshot.json"), encoding="utf-8") as f:
            store = json.load(f)
        with open(os.path.join(out_dir, "plan.json"), encoding="utf-8") as f:
            plan = json.load(f)
        variation = {}
    else:
        data, variation = vary_day(base, day_seed, target_edge_ids)

    data["meta"]["scale_start_utc"] = f"{day_date.isoformat()}T00:00:00+12:00"
    if not replay:
        # Пишем input.json уже с датой дня: иначе в файле оставалась дата
        # базовой карты и повторный прогон CLI давал чужую шкалу.
        _write_json(input_path, data)
    problem = Problem(data)
    zone = problem.meta.get("zone") or problem.meta.get("name") or "unknown-zone"
    shift_id = f"{zone}/{day_date.isoformat()}"
    scale_start = datetime(day_date.year, day_date.month, day_date.day, tzinfo=TZ_KAMCHATKA)

    if not replay:
        plan = build_plan(
            problem,
            engine="hgs",
            hgs_binary=hgs_binary,
            hgs_time_limit_s=hgs_time_limit,
            hgs_seed=hgs_seed,
        )
        _write_json(os.path.join(out_dir, "plan.json"), plan)
        from shiftplan.domain.snapshot import issue_snapshot

        issue_snapshot(
            os.path.join(out_dir, "snapshot.json"),
            problem,
            plan,
            engine="hgs",
            issued_at_utc=data["meta"]["scale_start_utc"],
            hgs_binary=hgs_binary,
            hgs_time_limit_s=hgs_time_limit,
            hgs_seed=hgs_seed,
        )
        with open(os.path.join(out_dir, "snapshot.json"), encoding="utf-8") as f:
            store = json.load(f)
    validate_store(store)

    # ---------------- исполнение ----------------
    vehicle_meta = _vehicle_meta(problem)
    legs_by_vehicle = {v["id"]: [dict(leg) for leg in v["timeline"]] for v in plan["vehicles"]}
    exec_rng = random.Random(f"{day_seed}:exec")
    noise_sigma_m = round(exec_rng.uniform(4.0, 12.0), 2)
    events = []
    gaps = []
    equipment_signal = False
    # Трекеры нужны уже при планировании событий: gps_gap без tracker_id
    # не вырезал ни одной точки, и датасет не содержал заявленного разрыва.
    tracker_of = {vid: f"TRK-{i + 1:02d}" for i, vid in enumerate(sorted(vehicle_meta))}

    biased = apply_bias(problem, legs_by_vehicle, vehicle_meta)

    for ev_type in preset_events:
        ev = None
        if ev_type == "noise":
            continue
        if ev_type == "equipment":
            equipment_signal = True
            events.append({"type": "equipment_signal", "reason": "synthetic_blade_signal"})
            continue
        if ev_type == "stop":
            ev = apply_stop(legs_by_vehicle, vehicle_meta, exec_rng)
        elif ev_type == "closure":
            ev = apply_closure(problem, legs_by_vehicle, vehicle_meta, exec_rng)
        elif ev_type == "skip":
            ev = apply_skip(problem, legs_by_vehicle, vehicle_meta, exec_rng)
        elif ev_type == "reassignment":
            res = apply_reassignment(problem, legs_by_vehicle, vehicle_meta, exec_rng)
            if res is not None:
                ev, t_eff, task_leg = res
                if not replay:
                    _append_reissue_version(
                        problem,
                        plan,
                        store,
                        os.path.join(out_dir, "snapshot.json"),
                        ev,
                        t_eff,
                        hgs_binary,
                        hgs_time_limit,
                        hgs_seed,
                        exec_rng,
                        input_path,
                    )
        elif ev_type == "gps_gap":
            ev = _plan_gap(legs_by_vehicle, exec_rng, gaps, scale_start, tracker_of)
        else:  # pragma: no cover
            raise SimulateError(f"неизвестный тип события: {ev_type}")
        if ev is not None:
            events.append(ev)

    loading_info = retime_loading(problem, plan, legs_by_vehicle)

    # ---------------- GPS ----------------
    _write_trackers(os.path.join(out_dir, "trackers.csv"), tracker_of, scale_start)
    rows = generate_gps(
        problem,
        legs_by_vehicle,
        scale_start,
        exec_rng,
        gaps=gaps,
        noise_sigma_m=noise_sigma_m,
        equipment_signal=equipment_signal,
        tracker_of=tracker_of,
    )
    gps_path = os.path.join(out_dir, "gps.csv")
    write_gps_csv(gps_path, rows)

    # ---------------- truth ----------------
    planned_work_km = (
        sum(
            problem.edge_by_id[s["edge_ids"][0]]["length_m"]
            for s in store["versions"][-1]["steps"]
            if s["type"] == "work"
        )
        / 1000.0
    )
    executed_work_km = (
        sum(
            problem.edge_by_id[l["edge_id"]]["length_m"]
            for legs in legs_by_vehicle.values()
            for l in legs
            if l["kind"] == "work"
        )
        / 1000.0
    )
    modes = []
    for vid in sorted(legs_by_vehicle):
        for leg in sorted(legs_by_vehicle[vid], key=lambda l: l["start_s"]):
            mode = {"work": "work", "travel": "empty"}.get(leg["kind"], "stationary")
            entry = {
                "vehicle_id": vid,
                "mode": mode,
                "start_utc": iso_utc(scale_start + timedelta(seconds=float(leg["start_s"]))),
                "end_utc": iso_utc(scale_start + timedelta(seconds=float(leg["end_s"]))),
            }
            if leg["kind"] == "work":
                entry["task_id"] = f"Т-{leg['edge_id']}-{leg.get('pass')}"
                entry["edge_id"] = leg["edge_id"]
                entry["biased"] = bool(leg.get("_biased"))
            if leg["kind"] == "travel":
                entry["edge_ids"] = list(leg.get("edge_ids", []))
            if leg.get("closed_edge"):
                entry["closed_edge"] = leg["closed_edge"]
                entry["detour"] = True
            modes.append(entry)

    truth = {
        "synthetic": True,
        "shift_id": shift_id,
        "date": day_date.isoformat(),
        "tz": "Asia/Kamchatka",
        "generator": {
            "module": SIMULATOR_VERSION,
            "scenario_seed": scenario_seed,
            "day_seed": day_seed,
            "preset_events": preset_events,
            "hgs_seed": hgs_seed,
            "hgs_time_limit_s": hgs_time_limit,
            "variation": variation,
            "target_edges": list(target_edge_ids),
            "target_source": target_source,
        },
        "systematic": dict(
            SYSTEMATIC, kind="slower_work_on_uphill", note="устойчивая ошибка исходного профиля"
        ),
        "biased_legs": biased,
        "events": events,
        "gaps_utc": [
            {
                **g,
                "from_utc": iso_utc(scale_start + timedelta(seconds=g["from_rel"])),
                "to_utc": iso_utc(scale_start + timedelta(seconds=g["to_rel"])),
            }
            for g in gaps
        ],
        "gps": {"noise_sigma_m": noise_sigma_m, "equipment_signal": equipment_signal},
        "loading": loading_info,
        "coverage": {
            "planned_work_km": round(planned_work_km, 3),
            "executed_work_km": round(executed_work_km, 3),
            "executed_share": round(executed_work_km / max(planned_work_km, EPS), 4),
        },
        "modes": modes,
    }
    _write_json(os.path.join(out_dir, "truth.json"), truth)

    gps_hash = sha256_file(gps_path)
    replay_match = None if prev_gps_hash is None else (gps_hash == prev_gps_hash)
    return {
        "date": day_date.isoformat(),
        "shift_id": shift_id,
        "dir": os.path.basename(out_dir),
        "plan_version_id": store["versions"][-1]["plan_version_id"],
        "n_versions": len(store["versions"]),
        "variation": variation,
        "holdout": False,
        "events": _count_events(events),
        "target_group_obs": len(biased),
        "gps_sha256": gps_hash,
        "gps_rows": len(rows),
        "replay_match": replay_match,
        "out_dir": out_dir,
    }


def _plan_gap(legs_by_vehicle, exec_rng, gaps, scale_start, tracker_of):
    """Разрыв GPS: потеря точек на 4–10 минут внутри движущегося шага."""
    cands = [
        (vid, leg)
        for vid, legs in legs_by_vehicle.items()
        for leg in legs
        if leg["kind"] in ("travel", "work") and leg["end_s"] - leg["start_s"] > 420
    ]
    if not cands:
        return None
    vid, leg = exec_rng.choice(cands)
    dur = leg["end_s"] - leg["start_s"]
    gap_len = min(exec_rng.uniform(240.0, 600.0), max(1.0, dur - 120.0))
    latest = max(60.0, dur - gap_len - 60.0)
    g_from = leg["start_s"] + exec_rng.uniform(60.0, latest)
    tracker_gap = {
        "tracker_id": tracker_of.get(vid),
        "from_rel": g_from,
        "to_rel": g_from + gap_len,
    }
    gaps.append(tracker_gap)
    gap_record = dict(tracker_gap)
    gap_record["vehicle_id"] = vid
    return {
        "type": "gps_gap",
        "vehicle_id": vid,
        "interval_utc_rel": [g_from, g_from + gap_len],
        "duration_s": round(gap_len, 1),
        "reason": "gps_gap",
        "_gap_ref": tracker_gap,
    }


def _count_events(events):
    counts = {}
    for ev in events:
        counts[ev["type"]] = counts.get(ev["type"], 0) + 1
    return counts


def _append_reissue_version(
    problem,
    plan,
    store,
    snapshot_path,
    event,
    t_eff,
    hgs_binary,
    hgs_time_limit,
    hgs_seed,
    exec_rng,
    input_path,
):
    """Перевыдача: реальная перевыдача HGS-плана с изменённым профилем
    стоимостей, дающая новую версию снимка, где задача закреплена за новым
    исполнителем. Версия вступает в силу в момент t_eff."""
    task_id = event["task_id"]
    to_vid = event["to_vehicle_id"]
    issued_at = datetime.strptime(
        problem.meta["scale_start_utc"][:19], "%Y-%m-%dT%H:%M:%S"
    ).replace(tzinfo=TZ_KAMCHATKA) + timedelta(seconds=float(t_eff))
    base_pw = {k: float(v) for k, v in problem.meta["priority_weights"].items()}
    for _attempt in range(8):
        data2 = json.loads(json.dumps(problem.data))
        pw = dict(base_pw)
        key = exec_rng.choice(sorted(pw))
        pw[key] = round(pw[key] + exec_rng.uniform(0.05, 0.3), 3)
        data2["meta"]["priority_weights"] = pw
        for e in data2["edges"]:
            if exec_rng.random() < 0.25:
                e["snow_cm"] = max(1, int(e.get("snow_cm", 0)) + exec_rng.choice([-1, 1, 2]))
        problem2 = Problem(data2)
        plan2 = build_plan(
            problem2,
            engine="hgs",
            hgs_binary=hgs_binary,
            hgs_time_limit_s=hgs_time_limit,
            hgs_seed=hgs_seed,
        )
        moved = {
            s["task_id"]: s["vehicle_id"]
            for s in __import__(
                "shiftplan.domain.snapshot", fromlist=["steps_from_plan"]
            ).steps_from_plan(plan2, store["graph"]["edges"], issued_at)
        }
        if moved.get(task_id) != to_vid:
            continue
        asg_seq = 1 + sum(len(v["assignments"]) for v in store["versions"])
        version = build_version(
            problem2,
            plan2,
            engine="hgs",
            issued_at_utc=iso_utc(issued_at),
            prev_version=store["versions"][-1],
            asg_seq=asg_seq,
            hgs_binary=hgs_binary,
            hgs_time_limit_s=hgs_time_limit,
            hgs_seed=hgs_seed,
        )
        if any(v["plan_version_id"] == version["plan_version_id"] for v in store["versions"]):
            continue
        store["versions"].append(version)
        validate_store(store)
        _write_json(snapshot_path, store)
        event["assignment"] = {
            "plan_version_id": version["plan_version_id"],
            "assignment_id": version["assignments"][-1]["assignment_id"],
            "effective_from_utc": version["assignments"][-1]["effective_from_utc"],
        }
        return
    raise SimulateError(
        f"перевыдача {task_id}: не удалось получить версию плана, где "
        f"задача закреплена за {to_vid} (8 попыток)"
    )


# ------------------------------------------------------------------ вывод
def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def _write_trackers(path, tracker_of, scale_start):
    frm = iso_utc(scale_start - timedelta(hours=1))
    to = iso_utc(scale_start + timedelta(hours=25))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tracker_id", "vehicle_id", "valid_from_utc", "valid_to_utc"])
        for vid in sorted(tracker_of):
            w.writerow([tracker_of[vid], vid, frm, to])


# ------------------------------------------------------------------ приёмка
def acceptance(out_root, day_results):
    """Проверки приёмки: валидация снимков (уже при записи) и импорт каждого
    трека через модуль №2 с повтором на идемпотентность."""
    db_path = os.path.join(out_root, "acceptance.sqlite")
    if os.path.exists(db_path):
        os.remove(db_path)
    imports = []
    for r in day_results:
        day_dir = r["out_dir"]
        with open(os.path.join(day_dir, "snapshot.json"), encoding="utf-8") as f:
            store = json.load(f)
        report = import_gps(
            db_path,
            os.path.join(day_dir, "gps.csv"),
            shift_id=r["shift_id"],
            trackers=os.path.join(day_dir, "trackers.csv"),
            snapshot_store=store,
            imported_at_utc=iso_utc(datetime.now(timezone.utc)),
        )
        repeat = import_gps(
            db_path,
            os.path.join(day_dir, "gps.csv"),
            shift_id=r["shift_id"],
            trackers=os.path.join(day_dir, "trackers.csv"),
            snapshot_store=store,
            imported_at_utc=iso_utc(datetime.now(timezone.utc)),
        )
        imports.append(
            {
                "date": r["date"],
                "import_id": report["import_id"],
                "accepted": report["counts"]["accepted"],
                "invalid": report["counts"]["invalid"],
                "unassigned": report["counts"]["unassigned"],
                "repeat_reused": bool(repeat["reused"]),
            }
        )
    ok = all(i["accepted"] > 0 and i["invalid"] == 0 and i["repeat_reused"] for i in imports)
    return {"snapshots_validated": len(day_results), "gps_imports": imports, "ok": ok}


# ------------------------------------------------------------------ маршруты
def route_diversity(day_results, out_root):
    """Разнообразие: сравниваем последовательности заданий плугов между
    датами по снимкам; считаем пары дат, где хотя бы одна машина отличается."""
    sequences = {}
    for r in day_results:
        with open(os.path.join(out_root, r["dir"], "snapshot.json"), encoding="utf-8") as f:
            store = json.load(f)
        by_plow = {}
        for s in store["versions"][-1]["steps"]:
            if s["type"] == "work":
                by_plow.setdefault(s["vehicle_id"], []).append(s["task_id"])
        sequences[r["date"]] = by_plow
    dates = sorted(sequences)
    distinct = {tuple(sorted((v, tuple(t)) for v, t in seq.items())) for seq in sequences.values()}
    pairs = changed = 0
    for i in range(len(dates)):
        for j in range(i + 1, len(dates)):
            pairs += 1
            a, b = sequences[dates[i]], sequences[dates[j]]
            if any(a.get(v) != b.get(v) for v in set(a) | set(b)):
                changed += 1
    return {
        "distinct_sequences": len(distinct),
        "pairs_compared": pairs,
        "pairs_with_changed_vehicle": changed,
    }


# ------------------------------------------------------------------ CLI
def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(
        prog="shiftplan.simulator",
        description="Генератор ежедневных синтетических смен (аналитика)",
    )
    ap.add_argument(
        "--map", dest="map_path", required=True, help="базовый входной JSON (карта + парк)"
    )
    ap.add_argument("--out", required=True, help="папка вывода")
    ap.add_argument(
        "--start", default="2026-11-23", help="дата начала периода (YYYY-MM-DD, Asia/Kamchatka)"
    )
    ap.add_argument("--days", type=int, default=None, help="число дней (по умолчанию — из пресета)")
    ap.add_argument("--seed", type=int, default=7, help="seed сценария")
    ap.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        default="short",
        help="short — отладка (3 дня), full — калибровка (12 дней)",
    )
    ap.add_argument("--hgs", default=None, help="путь к бинарнику HGS")
    ap.add_argument(
        "--hgs-time-limit", type=float, default=None, help="лимит времени HGS, с (по умолчанию 10)"
    )
    ap.add_argument("--hgs-seed", type=int, default=None, help="seed HGS (по умолчанию 1)")
    ap.add_argument(
        "--replay",
        action="store_true",
        help="повторное воспроизведение сохранённых снимков "
        "без вызова HGS (проверка воспроизводимости)",
    )
    ap.add_argument(
        "--target-edges",
        default=None,
        help="id целевых рёбер через запятую (иначе "
        "meta.target_edges, демо-набор или рёбра с уклоном "
        f">= {SYSTEMATIC['slope_pct_min']}%%",
    )
    args = ap.parse_args(argv)

    preset = PRESETS[args.preset]
    days = args.days if args.days is not None else preset["days"]
    if days < 1:
        raise SystemExit("--days должен быть >= 1")
    start = date.fromisoformat(args.start)
    holdout_n = min(preset["holdout"], max(days - 1, 0))

    with open(args.map_path, encoding="utf-8") as f:
        base = json.load(f)
    os.makedirs(args.out, exist_ok=True)

    explicit = (
        [x.strip() for x in args.target_edges.split(",") if x.strip()]
        if args.target_edges
        else None
    )
    target_ids, target_source = resolve_target_edges(Problem(base), explicit)
    known_edges = {str(e["id"]) for e in base.get("edges", [])}
    if target_source == "explicit":
        missing = [eid for eid in target_ids if eid not in known_edges]
        if missing:
            raise SystemExit(f"--target-edges: в графе нет рёбер {missing}")
    if target_source == "slope":
        if target_ids:
            print(
                "target edges: демо-набор не найден, взяты "
                f"{len(target_ids)} рёбер с уклоном >= "
                f"{SYSTEMATIC['slope_pct_min']}%",
                file=sys.stderr,
            )
        else:
            print(
                "warning: целевые рёбра не найдены (нет meta.target_edges, "
                "демо-id и подъёмов); target_group_obs останется 0",
                file=sys.stderr,
            )

    # предыдущие хэши GPS для replay-сравнения
    prev_manifest_path = os.path.join(args.out, "manifest.json")
    prev_hashes = {}
    if args.replay and os.path.exists(prev_manifest_path):
        with open(prev_manifest_path, encoding="utf-8") as f:
            prev_hashes = {d["date"]: d.get("gps_sha256") for d in json.load(f).get("dates", [])}

    day_results = []
    for i in range(days):
        day_date = start + timedelta(days=i)
        day_dir = os.path.join(args.out, day_date.isoformat())
        events_plan = preset["events"][i % len(preset["events"])]
        is_holdout = i >= days - holdout_n
        if is_holdout:
            # Holdout keeps the equipment signal so work passages remain
            # independently observable; incident events stay disabled.
            events_plan = ["noise", "equipment"]
        r = run_day(
            base,
            day_date,
            args.seed,
            events_plan,
            hgs_binary=args.hgs,
            hgs_time_limit=args.hgs_time_limit,
            hgs_seed=args.hgs_seed,
            out_dir=day_dir,
            replay=args.replay,
            prev_gps_hash=prev_hashes.get(day_date.isoformat()),
            target_edge_ids=target_ids,
            target_source=target_source,
        )
        r["holdout"] = is_holdout
        day_results.append(r)

    if not args.replay:
        acc = acceptance(args.out, day_results)
    else:
        acc = {"skipped": "replay: приёмка выполняется при полном прогоне"}

    diversity = route_diversity(day_results, args.out)
    split = max(1, (days - holdout_n) // 2)
    obs_early = sum(r["target_group_obs"] for r in day_results[:split])
    obs_late = sum(
        r["target_group_obs"]
        for r in day_results[days - holdout_n - split : days - holdout_n] or day_results[-split:]
    )
    manifest = {
        "synthetic": True,
        "module": SIMULATOR_VERSION,
        "scenario_seed": args.seed,
        "preset": args.preset,
        "start_date": start.isoformat(),
        "days": days,
        "tz": "Asia/Kamchatka",
        "planner": {
            "engine": "hgs",
            "hgs_seed": args.hgs_seed if args.hgs_seed is not None else 1,
            "hgs_time_limit_s": args.hgs_time_limit if args.hgs_time_limit is not None else 10.0,
            "note": "время исполнения планировщика в сравнение не входит",
        },
        "dates": [{k: v for k, v in r.items() if k != "out_dir"} for r in day_results],
        "holdout_dates": [r["date"] for r in day_results if r["holdout"]],
        "target_group": {
            "class": SYSTEMATIC["class"],
            "slope_pct_min": SYSTEMATIC["slope_pct_min"],
            "factor": SYSTEMATIC["factor"],
            "edge_ids": list(target_ids),
            "source": target_source,
            "obs_early": obs_early,
            "obs_late": obs_late,
            "obs_total": sum(r["target_group_obs"] for r in day_results),
        },
        "route_diversity": diversity,
        "event_totals": _total_events(day_results),
        "acceptance": acc,
    }
    _write_json(prev_manifest_path, manifest)

    # ---------------- отчёт ----------------
    print(f"смен сгенерировано: {days} (holdout: {holdout_n})")
    print(
        f"разнообразие маршрутов: {diversity['distinct_sequences']} "
        f"различных последовательностей; изменилась хотя бы одна машина в "
        f"{diversity['pairs_with_changed_vehicle']} из "
        f"{diversity['pairs_compared']} пар дат"
    )
    totals = manifest["event_totals"]
    print(
        "эпизоды по типам: " + (", ".join(f"{k}={v}" for k, v in sorted(totals.items())) or "нет")
    )
    tg = manifest["target_group"]
    print(
        f"выборка целевой группы (плуги, уклон >= "
        f"{tg['slope_pct_min']}%): всего {tg['obs_total']}, ранние смены "
        f"{tg['obs_early']}, поздние {tg['obs_late']}"
    )
    if args.replay:
        mismatches = [r["date"] for r in day_results if r["replay_match"] is False]
        print(
            f"replay: несовпадений GPS-хэшей — {len(mismatches)}"
            + (f": {mismatches}" if mismatches else "")
        )
    else:
        print(
            f"приёмка: снимков валидно {acc['snapshots_validated']}, "
            f"GPS-импортов {len(acc['gps_imports'])}, ok={acc['ok']}"
        )
    print(f"манифест: {prev_manifest_path}")
    return 0


def _total_events(day_results):
    totals = {}
    for r in day_results:
        for k, v in r["events"].items():
            totals[k] = totals.get(k, 0) + v
    return totals


if __name__ == "__main__":
    raise SystemExit(main())
