"""Маршрутизация плугов: детерминированная эвристика SWGI.

Роль: детерминированный offline-движок (``--engine swgi``). Основной движок
продукта — HGS (``hgs_plows.py``); SWGI остаётся явной альтернативой без
внешнего бинарника и не подменяет HGS молча. Модель HGS (задача = start/end
node + service time) не покрывает напрямую многопроходность по ширине и
зависимость "вал после прохода"; вход здесь мал (≈50 задач), поэтому SWGI
воспроизводим и достаточен как fallback/эталон.

SWGI (static weighted greedy insertion):
  1. Задачи (ребро, проход) упорядочены статически: вес priority*length по
     убыванию, при равенстве -- id рёбра/проходов (важный коридор идёт раньше).
  2. Каждая задача вставляется в позицию с минимальным приращением целевой
     Σ w·completion + w_deadhead·холостой + w_wait·ожидание + w_overtime.
  3. При равенстве дельт -- лексикографически (id машины, позиция): полная
     детерминированность.
Задача, которую не может взять ни один плуг (габарит/связность), попадает в
unreachable с явной причиной.
"""

import itertools

OBJECTIVE_WEIGHTS = {
    "w_latency": 1.0,
    "w_deadhead": 1.0,
    "w_wait": 0.5,
    "w_overtime": 1000.0,
    "w_makespan": 0.0,
}

EPS = 1e-9

_task_ids = itertools.count()


class PlowTask:
    __slots__ = (
        "tid",
        "edge",
        "pass_idx",
        "eff_width",
        "start_node",
        "end_node",
        "service_s",
        "weight",
        "ready_s",
    )

    def __init__(self, edge, pass_idx, eff_width, problem, plow):
        self.tid = next(_task_ids)
        self.edge = edge
        self.pass_idx = pass_idx
        self.eff_width = eff_width
        self.start_node = edge["from_node"]
        self.end_node = edge["to_node"]
        v = problem.work_speed_ms(plow, edge)
        self.service_s = float(edge["length_m"]) / v
        self.weight = problem.edge_weight(edge)
        self.ready_s = 0.0


def build_tasks(problem):
    """Задачи на плуги; недоступные рёбра -- отдельно с причиной."""
    tasks = []
    unreachable = []
    for p in problem.plows:
        p["tasks"] = []
    if not problem.plows:
        for edge in problem.edges:
            if edge.get("required", True):
                unreachable.append(
                    {
                        "edge_id": edge["id"],
                        "reason": "во входе нет плугов — исполнителя нет",
                    }
                )
        return tasks, unreachable
    for edge in problem.edges:
        if problem.skips_service(edge):
            if edge["id"] not in problem.skipped_edges:
                problem.skipped_edges.append(edge["id"])
            continue
        if not edge.get("required", True):
            continue
        capable = [p for p in problem.plows if problem.fits(p["width_m"], edge)]
        if not capable:
            need = min(pl["width_m"] for pl in problem.plows) + problem.clearance
            unreachable.append(
                {
                    "edge_id": edge["id"],
                    "reason": (
                        "ни один плуг не проходит по габариту: "
                        f"ширина {edge['width_m']} м < {need:.2f} м "
                        "(машина + зазор)"
                    ),
                }
            )
            continue
        # Число проходов -- от ширины самого широкого доступного отвала.
        # Исполнитель обязан покрыть эффективную ширину своим отвалом (та же
        # консервативная декомпозиция, что и в HGS-адаптере): иначе узкая
        # машина получала бы неподъёмный проход.
        best = max(capable, key=lambda pl: pl["blade_width_m"])
        n_passes, eff = problem.passes(best, edge)
        if n_passes <= 0:
            unreachable.append(
                {
                    "edge_id": edge["id"],
                    "reason": (
                        f"ширина ребра {edge['width_m']} м даёт 0 проходов "
                        f"(отвал {best['blade_width_m']} м)"
                    ),
                }
            )
            continue
        for i in range(n_passes):
            tasks.append((edge, i, eff[i]))
    return tasks, unreachable


def simulate(route, problem, router, plow, with_legs=False):
    """route: список (PlowTask|None) -- None = позиция 'возврат на финиш'.
    Возвращает dict с компонентами целевой; с with_legs=True -- и таймлайн."""
    now = float(plow["shift_start_s"])
    node = plow["start_node"]
    latency = deadhead = wait = 0.0
    completions = []
    legs = []
    for task in route:
        t, path, edge_ids = router.travel_path(node, task.start_node)
        if t is None:
            return None
        if t > 0:
            deadhead += t
            if with_legs:
                legs.append(
                    {
                        "kind": "travel",
                        "start_s": now,
                        "end_s": now + t,
                        "from_node": node,
                        "to_node": task.start_node,
                        "purpose": "deadhead",
                        "edge_ids": edge_ids,
                        "geometry": router.path_geometry(path),
                    }
                )
            now += t
        node = task.start_node
        start = max(now, task.ready_s)
        wait += start - now
        if with_legs and start > now:
            legs.append(
                {
                    "kind": "wait",
                    "start_s": now,
                    "end_s": start,
                    "point": problem.node_lonlat(node),
                    "point_node": node,
                }
            )
        end = start + task.service_s
        if with_legs:
            legs.append(
                {
                    "kind": "work",
                    "start_s": start,
                    "end_s": end,
                    "edge_id": task.edge["id"],
                    "pass": task.pass_idx,
                    "geometry": problem.edge_geometry(task.edge),
                }
            )
        now = end
        node = task.end_node
        latency += task.weight * end
        completions.append((task, end))
    t, path, edge_ids = router.travel_path(node, plow["end_node"])
    if t is None:
        return None
    deadhead += t
    return_time = now + t
    if with_legs and t > EPS:
        # Нулевой возврат (плуг уже на финише) не превращаем в LineString
        # из одной точки — это невалидный GeoJSON.
        legs.append(
            {
                "kind": "travel",
                "start_s": now,
                "end_s": return_time,
                "from_node": node,
                "to_node": plow["end_node"],
                "purpose": "return",
                "edge_ids": edge_ids,
                "geometry": router.path_geometry(path),
            }
        )
    overtime = max(0.0, return_time - float(plow["shift_end_s"]))
    return {
        "latency": latency,
        "deadhead": deadhead,
        "wait": wait,
        "return_time": return_time,
        "overtime": overtime,
        "completions": completions,
        "legs": legs,
    }


def objective(parts_list):
    w = OBJECTIVE_WEIGHTS
    tot = 0.0
    makespan = 0.0
    for parts in parts_list:
        tot += (
            w["w_latency"] * parts["latency"]
            + w["w_deadhead"] * parts["deadhead"]
            + w["w_wait"] * parts["wait"]
            + w["w_overtime"] * parts["overtime"]
        )
        makespan = max(makespan, parts["return_time"])
    tot += w["w_makespan"] * makespan
    return tot


def plan_plows(problem, routers, tasks, unreachable):
    """SWGI: статический порядок по весу, вставка в минимальную дельту."""
    order = sorted(tasks, key=lambda ei: (-problem.edge_weight(ei[0]), ei[0]["id"], ei[1]))
    routes = {p["id"]: [] for p in problem.plows}
    sims = {}
    for plow in problem.plows:  # пустые маршруты, чтобы objective всегда был полным
        sim = simulate([], problem, routers[plow["id"]], plow)
        if sim is None:
            raise ValueError(
                f"плуг {plow['id']}: от финиша {plow['end_node']} нет пути до "
                f"старта {plow['start_node']} (или маршрут недостижим) — "
                f"проверьте граф и габариты машины"
            )
        sims[plow["id"]] = sim
    for edge, pass_idx, eff_width in order:
        best = None  # (delta_total, plow_id, pos)
        for plow in sorted(problem.plows, key=lambda p: p["id"]):
            if not problem.fits(plow["width_m"], edge):
                continue
            if float(plow["blade_width_m"]) + 1e-6 < eff_width:
                continue
            router = routers[plow["id"]]
            task = PlowTask(edge, pass_idx, eff_width, problem, plow)
            route = routes[plow["id"]]
            sims.get(plow["id"])
            for pos in range(len(route) + 1):
                trial = route[:pos] + [task] + route[pos:]
                parts = simulate(trial, problem, router, plow)
                if parts is None:
                    continue
                others = [sims[pid] for pid in routes if pid != plow["id"]]
                total = objective([parts] + others)
                key = (total, plow["id"], pos)
                if best is None or key < best[0]:
                    best = (key, plow, task, pos, parts)
        if best is None:
            need = min(pl["width_m"] for pl in problem.plows) + problem.clearance
            unreachable.append(
                {
                    "edge_id": edge["id"],
                    "reason": (
                        f"проход {pass_idx}: ни один плуг не вставляется "
                        f"(габарит {need:.2f} м или связность)"
                    ),
                }
            )
            continue
        _, plow, task, pos, parts = best
        routes[plow["id"]].insert(pos, task)
        sims[plow["id"]] = parts

    result = {}
    for plow in problem.plows:
        router = routers[plow["id"]]
        sim = simulate(routes[plow["id"]], problem, router, plow, with_legs=True)
        if sim is None:  # pragma: no cover - вставка уже проверяла маршрут
            raise ValueError(f"плуг {plow['id']}: маршрут не симулируется после сборки")
        result[plow["id"]] = {
            "route": routes[plow["id"]],
            "sim": sim,
            "objective": sims[plow["id"]],
        }
    return result
