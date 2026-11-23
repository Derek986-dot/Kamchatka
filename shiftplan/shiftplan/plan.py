# -*- coding: utf-8 -*-
"""Сборка итогового JSON плана: таймлайны машин, события дорог, метрики."""
from .router import build_routers
from .plows import build_tasks, plan_plows, OBJECTIVE_WEIGHTS
from .loading import make_windrows, simulate_loading

ALGORITHM_NOTE = (
    "Плуги: SWGI (static weighted greedy insertion) -- детерминированная "
    "эвристика: задачи (ребро, проход) в статическом порядке убывания веса "
    "priority*length, вставка в позицию с минимальным приращением целевой "
    "Σ w·completion + холостой + ожидание + переработка; tie-break лексикографический. "
    "HGS не использован: реальный hgs.exe отсутствует (сборка только через "
    "WSL/GitHub Actions), tests/stub_solver.py -- диагностический; модель HGS "
    "не покрывает напрямую многопроходность по ширине и зависимость "
    "'вал после прохода'. "
    "Погрузка/вывоз: событийная симуляция, очередь валов по готовности "
    "(при равенстве -- приоритет коридора, затем id), самосвалы выбираются по "
    "времени прибытия."
)


def _geom(problem, leg):
    if "path" in leg:
        return {"type": "LineString",
                "coordinates": [problem.node_lonlat(n) for n in leg["path"]]}
    if "geometry" in leg:
        return {"type": "LineString", "coordinates": leg["geometry"]}
    node = leg.get("point_node")
    if node is None:
        node = leg.get("to_node")
    return {"type": "Point", "coordinates": problem.node_lonlat(node)}


def _clean_leg(problem, leg):
    out = {k: v for k, v in leg.items() if k not in ("path", "geometry",
                                                     "point_node")}
    out["geometry"] = _geom(problem, leg)
    return out


def _r(x, nd=4):
    return round(float(x), nd)


def build_plan(problem):
    routers = build_routers(problem)
    tasks, unreachable = build_tasks(problem)
    plow_result = plan_plows(problem, routers, tasks, unreachable)
    windrows, road_events = make_windrows(problem, plow_result)
    loads, loader_tl, trucks, leftovers = simulate_loading(problem, routers,
                                                           windrows)

    vehicles = []
    metrics = {"objective_weights": OBJECTIVE_WEIGHTS,
               "plows": {}, "total": {}}
    tot_volume = tot_loaded = tot_leftover = 0.0
    for plow in problem.plows:
        sim = plow_result[plow["id"]]["sim"]
        vehicles.append({
            "id": plow["id"], "class": "plow",
            "timeline": [_clean_leg(problem, leg) for leg in sim["legs"]],
        })
        metrics["plows"][plow["id"]] = {
            "latency": _r(sim["latency"]), "deadhead_s": _r(sim["deadhead"]),
            "wait_s": _r(sim["wait"]),
            "return_s": _r(sim["return_time"]),
            "overtime_s": _r(sim["overtime"]),
            "tasks": len(plow_result[plow["id"]]["route"]),
        }
    loader = problem.loaders[0]
    vehicles.append({
        "id": loader["id"], "class": "loader",
        "timeline": [_clean_leg(problem, leg) for leg in loader_tl],
    })
    for tr in trucks:
        vehicles.append({
            "id": tr["id"], "class": "truck",
            "timeline": [_clean_leg(problem, leg) for leg in tr["timeline"]],
        })

    windrows_out = []
    for w in sorted(windrows, key=lambda x: x["id"]):
        windrows_out.append({
            "id": w["id"], "edge_id": w["edge_id"], "pass": w["pass"],
            "priority": w["priority"], "ready_s": _r(w["ready_s"]),
            "volume_m3": _r(w["volume_m3"]), "loaded_m3": _r(w["loaded_m3"]),
            "leftover_m3": _r(w["leftover_m3"]),
            "geometry": {"type": "LineString", "coordinates": w["geometry"]},
        })
        tot_volume += w["volume_m3"]
        tot_loaded += w["loaded_m3"]
        tot_leftover += w["leftover_m3"]

    loads_out = [{**l, "volume_m3": _r(l["volume_m3"]),
                  "start_s": _r(l["start_s"]), "end_s": _r(l["end_s"])}
                 for l in loads]

    road_events.sort(key=lambda e: (e["cleared_at_s"], e["edge_id"],
                                    e["pass"]))
    makespan = max((v["timeline"][-1]["end_s"] for v in vehicles
                    if v["timeline"]), default=0.0)
    metrics["total"] = {
        "windrow_volume_m3": _r(tot_volume),
        "loaded_m3": _r(tot_loaded),
        "leftover_m3": _r(tot_leftover),
        "loads": len(loads_out),
        "windrows": len(windrows_out),
        "unreachable": len(unreachable),
        "makespan_s": _r(makespan),
    }

    return {
        "meta": {
            "name": "shiftplan",
            "input": problem.meta.get("name", "input"),
            "shift_s": [problem.plows[0]["shift_start_s"],
                        problem.plows[0]["shift_end_s"]],
            "algorithm": ALGORITHM_NOTE,
            "dump": {"node": problem.dump["node"], "name": problem.dump["name"],
                     "polygon": problem.dump["polygon"]},
            "load_points": problem.load_points,
        },
        "unreachable": unreachable,
        "road_events": road_events,
        "windrows": windrows_out,
        "leftovers": [{**l, "volume_m3": _r(l["volume_m3"])}
                      for l in leftovers],
        "loads": loads_out,
        "vehicles": vehicles,
        "metrics": metrics,
    }
