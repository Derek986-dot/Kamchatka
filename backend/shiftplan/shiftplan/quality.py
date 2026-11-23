# -*- coding: utf-8 -*-
"""Сводные метрики плана для сравнения движков (HGS vs SWGI).

Модуль не решает задачу и не зависит от HGS: он читает уже собранный
``plan.json``, поэтому один и тот же отчёт можно снять для любого движка
и сравнить покрытие, время работы/перегонов, переработку и вывоз.
"""


def plan_metrics(plan):
    """Компактные метрики плана для отчёта о качестве."""
    vehicles = plan.get("vehicles", [])
    work = [leg for veh in vehicles for leg in veh.get("timeline", [])
            if leg.get("kind") == "work"]
    travel = [leg for veh in vehicles for leg in veh.get("timeline", [])
              if leg.get("kind") == "travel"]
    total = plan.get("metrics", {}).get("total", {})
    plows = plan.get("metrics", {}).get("plows", {})
    return {
        "work_steps": len(work),
        "work_s": round(sum(float(leg["end_s"]) - float(leg["start_s"])
                            for leg in work), 3),
        "deadhead_s": round(sum(float(leg["end_s"]) - float(leg["start_s"])
                                for leg in travel), 3),
        "latency": round(sum(float(p.get("latency", 0))
                             for p in plows.values()), 3),
        "wait_s": round(sum(float(p.get("wait_s", 0))
                            for p in plows.values()), 3),
        "overtime_s": round(sum(float(p.get("overtime_s", 0))
                                for p in plows.values()), 3),
        "objective": round(
            sum(float(p.get("latency", 0)) for p in plows.values())
            + sum(float(p.get("deadhead_s", 0)) for p in plows.values())
            + 0.5 * sum(float(p.get("wait_s", 0)) for p in plows.values())
            + 1000.0 * sum(float(p.get("overtime_s", 0))
                           for p in plows.values()), 3),
        "makespan_s": total.get("makespan_s"),
        "unreachable": len(plan.get("unreachable", [])),
        "windrows": total.get("windrows"),
        "loaded_m3": total.get("loaded_m3"),
        "leftover_m3": total.get("leftover_m3"),
    }


def compare_plan_quality(base_plan, other_plan, *, base="base", other="other"):
    """Отчёт «base vs other»: значения и разница по ключевым метрикам."""
    a = plan_metrics(base_plan)
    b = plan_metrics(other_plan)
    keys = sorted(set(a) | set(b))
    return {
        base: a,
        other: b,
        "delta": {k: round(float(b.get(k) or 0) - float(a.get(k) or 0), 3)
                  for k in keys if isinstance(a.get(k), (int, float))
                  and isinstance(b.get(k), (int, float))},
    }
