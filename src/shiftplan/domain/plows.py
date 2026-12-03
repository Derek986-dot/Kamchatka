"""Задачи плугов и симуляция их маршрутов (общая инфраструктура движка).

Модуль не решает задачу маршрутизации: он строит список задач (ребро, проход)
с проверкой габаритов/связности и симулирует уже готовый маршрут, считая
компоненты целевой функции (завершения, холостой ход, ожидание, переработка).
Маршрутизацию выполняет движок HGS (``engines/hgs_cpp.py``), который использует
``build_tasks``, ``PlowTask`` и ``simulate`` отсюда.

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
