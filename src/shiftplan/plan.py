"""Сборка итогового JSON плана: таймлайны машин, события дорог, метрики."""

from .domain.loading import make_windrows, simulate_loading
from .domain.model import validate_problem
from .domain.plows import OBJECTIVE_WEIGHTS, build_tasks, plan_plows
from .domain.router import build_routers
from .engines.hgs_cpp import plan_plows_hgs

ALGORITHM_NOTE = {
    "swgi": (
        "Плуги: SWGI (static weighted greedy insertion) -- детерминированная "
        "эвристика: задачи (ребро, проход) в статическом порядке убывания веса "
        "priority*length, вставка в позицию с минимальным приращением целевой "
        "Σ w·completion + холостой + ожидание + переработка; tie-break "
        "лексикографический."
    ),
    "hgs": (
        "Плуги: реальный HGS (C++17, гибридный генетический поиск, "
        "hgs/SPEC.md) как внешний бинарник через subprocess; адаптер: класс "
        "HGS на каждый плуг (свои матрицы времени Router и service_time), "
        "консервативная декомпозиция по ширине (исполнитель допускается, "
        "только если отвал >= eff_width - eps), sentinel-защита недостижимых "
        "плеч и пост-валидация маршрутов (каждая задача ровно один раз, сверка "
        "времён по Router)."
    ),
}

LOADING_NOTE = (
    " Погрузка/вывоз: событийная симуляция, очередь валов по готовности "
    "(при равенстве -- приоритет коридора, затем id), самосвалы выбираются по "
    "времени прибытия."
)


def _geom(problem, leg):
    if "path" in leg:
        return {"type": "LineString", "coordinates": [problem.node_lonlat(n) for n in leg["path"]]}
    if "geometry" in leg:
        return {"type": "LineString", "coordinates": leg["geometry"]}
    node = leg.get("point_node")
    if node is None:
        node = leg.get("to_node")
    return {"type": "Point", "coordinates": problem.node_lonlat(node)}


def _clean_leg(problem, leg):
    out = {k: v for k, v in leg.items() if k not in ("path", "geometry")}
    out["geometry"] = _geom(problem, leg)
    return out


def _r(x, nd=4):
    return round(float(x), nd)


def build_plan(problem, engine="hgs", hgs_binary=None, hgs_time_limit_s=None, hgs_seed=None):
    """engine: "hgs" (по умолчанию, реальный бинарник, см. hgs_plows) или
    "swgi" (детерминированная эвристика, без внешних зависимостей)."""
    if engine not in ("hgs", "swgi"):
        raise ValueError(f"неизвестный движок: {engine!r} (допустимы hgs, swgi)")
    validate_problem(problem)
    routers = build_routers(problem)
    tasks, unreachable = build_tasks(problem)
    if engine == "hgs":
        plow_result = plan_plows_hgs(
            problem,
            routers,
            tasks,
            unreachable,
            binary=hgs_binary,
            time_limit_s=hgs_time_limit_s,
            seed=hgs_seed,
        )
    else:
        plow_result = plan_plows(problem, routers, tasks, unreachable)
    windrows, road_events = make_windrows(problem, plow_result)
    loads, loader_timelines, trucks, leftovers = simulate_loading(problem, routers, windrows)

    vehicles = []
    metrics = {"objective_weights": OBJECTIVE_WEIGHTS, "plows": {}, "total": {}}
    tot_volume = tot_loaded = tot_leftover = 0.0
    for plow in problem.plows:
        sim = plow_result[plow["id"]]["sim"]
        vehicles.append(
            {
                "id": plow["id"],
                "class": "plow",
                "timeline": [_clean_leg(problem, leg) for leg in sim["legs"]],
            }
        )
        metrics["plows"][plow["id"]] = {
            "latency": _r(sim["latency"]),
            "deadhead_s": _r(sim["deadhead"]),
            "wait_s": _r(sim["wait"]),
            "return_s": _r(sim["return_time"]),
            "overtime_s": _r(sim["overtime"]),
            "tasks": len(plow_result[plow["id"]]["route"]),
        }
    for loader in problem.loaders:
        vehicles.append(
            {
                "id": loader["id"],
                "class": "loader",
                "timeline": [
                    _clean_leg(problem, leg) for leg in loader_timelines[loader["id"]]
                ],
            }
        )
    for tr in trucks:
        vehicles.append(
            {
                "id": tr["id"],
                "class": "truck",
                "timeline": [_clean_leg(problem, leg) for leg in tr["timeline"]],
            }
        )

    windrows_out = []
    for w in sorted(windrows, key=lambda x: x["id"]):
        windrows_out.append(
            {
                "id": w["id"],
                "edge_id": w["edge_id"],
                "pass": w["pass"],
                "priority": w["priority"],
                "ready_s": _r(w["ready_s"]),
                "volume_m3": _r(w["volume_m3"]),
                "loaded_m3": _r(w["loaded_m3"]),
                "leftover_m3": _r(w["leftover_m3"]),
                "geometry": {"type": "LineString", "coordinates": w["geometry"]},
            }
        )
        tot_volume += w["volume_m3"]
        tot_loaded += w["loaded_m3"]
        tot_leftover += w["leftover_m3"]

    loads_out = [
        {**l, "volume_m3": _r(l["volume_m3"]), "start_s": _r(l["start_s"]), "end_s": _r(l["end_s"])}
        for l in loads
    ]

    road_events.sort(key=lambda e: (e["cleared_at_s"], e["edge_id"], e["pass"]))
    makespan = max((v["timeline"][-1]["end_s"] for v in vehicles if v["timeline"]), default=0.0)
    metrics["total"] = {
        "windrow_volume_m3": _r(tot_volume),
        "loaded_m3": _r(tot_loaded),
        "leftover_m3": _r(tot_leftover),
        "loads": len(loads_out),
        "windrows": len(windrows_out),
        "unreachable": len(unreachable),
        "makespan_s": _r(makespan),
    }
    if len(problem.loaders) > 1:
        # Дополнительная сводка по парку погрузчиков (T3.1); при одном
        # погрузчике её нет, чтобы план оставался побайтово прежним.
        metrics["loaders"] = {}
        for loader in problem.loaders:
            timeline = loader_timelines[loader["id"]]
            busy_s = sum(
                leg["end_s"] - leg["start_s"] for leg in timeline if leg["kind"] == "load"
            )
            loader_loads = [load for load in loads if load["loader_id"] == loader["id"]]
            shift_len = float(loader["shift_end_s"]) - float(loader["shift_start_s"])
            metrics["loaders"][loader["id"]] = {
                "loads": len(loader_loads),
                "loaded_m3": _r(sum(load["volume_m3"] for load in loader_loads)),
                "busy_s": _r(busy_s),
                "idle_s": _r(max(0.0, shift_len - busy_s)),
            }

    shift_vehicles = problem.plows or problem.loaders or problem.trucks
    shift_s = (
        [float(shift_vehicles[0]["shift_start_s"]), float(shift_vehicles[0]["shift_end_s"])]
        if shift_vehicles
        else [0.0, 0.0]
    )
    return {
        "meta": {
            "name": "shiftplan",
            "input": problem.meta.get("name", "input"),
            "shift_s": shift_s,
            "algorithm": ALGORITHM_NOTE[engine] + LOADING_NOTE,
            "dump": {
                "node": problem.dump["node"],
                "name": problem.dump["name"],
                "polygon": problem.dump["polygon"],
            },
            "load_points": problem.load_points,
            "skipped_edges": sorted(set(problem.skipped_edges)),
        },
        "unreachable": unreachable,
        "road_events": road_events,
        "windrows": windrows_out,
        "leftovers": [{**l, "volume_m3": _r(l["volume_m3"])} for l in leftovers],
        "loads": loads_out,
        "vehicles": vehicles,
        "metrics": metrics,
    }
