"""Deterministic greedy planner for tests that must not require the HGS binary.

Production routing always goes through HGS (``shiftplan.plan.build_plan``). This
helper reproduces the historical insertion heuristic so that loading, assembly
and JSON-shape tests stay fast and cover ``assemble_plan`` without spawning a
subprocess.

The algorithm is intentionally identical to the old deterministic planner:
static order by edge weight, then insert each task into the position that
minimises the objective.
"""

from shiftplan.domain.model import validate_problem
from shiftplan.domain.plows import OBJECTIVE_WEIGHTS, PlowTask, build_tasks, simulate
from shiftplan.domain.router import build_routers
from shiftplan.plan import assemble_plan

GREEDY_NOTE = "Плуги: детерминированная жадная эвристика (режим тестов)."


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


def plan_greedy(problem, routers, tasks, unreachable):
    """Static order by weight, insert into the minimum objective delta."""
    order = sorted(tasks, key=lambda ei: (-problem.edge_weight(ei[0]), ei[0]["id"], ei[1]))
    routes = {p["id"]: [] for p in problem.plows}
    sims = {}
    for plow in problem.plows:  # empty routes so the objective is always complete
        sim = simulate([], problem, routers[plow["id"]], plow)
        if sim is None:
            raise ValueError(
                f"плуг {plow['id']}: от финиша {plow['end_node']} нет пути до "
                f"старта {plow['start_node']} (или маршрут недостижим) — "
                f"проверьте граф и габариты машины"
            )
        sims[plow["id"]] = sim
    for edge, pass_idx, eff_width in order:
        best = None  # (key, plow, task, pos, parts)
        for plow in sorted(problem.plows, key=lambda p: p["id"]):
            if not problem.fits(plow["width_m"], edge):
                continue
            if float(plow["blade_width_m"]) + 1e-6 < eff_width:
                continue
            router = routers[plow["id"]]
            task = PlowTask(edge, pass_idx, eff_width, problem, plow)
            route = routes[plow["id"]]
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
        if sim is None:  # pragma: no cover - insertion already validated the route
            raise ValueError(f"плуг {plow['id']}: маршрут не симулируется после сборки")
        result[plow["id"]] = {
            "route": routes[plow["id"]],
            "sim": sim,
            "objective": sims[plow["id"]],
        }
    return result


def build_greedy_plan(problem):
    """Build a full plan JSON without the HGS binary (tests only)."""
    validate_problem(problem)
    routers = build_routers(problem)
    tasks, unreachable = build_tasks(problem)
    plow_result = plan_greedy(problem, routers, tasks, unreachable)
    return assemble_plan(problem, routers, plow_result, unreachable, GREEDY_NOTE)
