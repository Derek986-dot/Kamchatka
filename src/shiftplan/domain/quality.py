"""Сводные метрики плана для сравнения движков (HGS vs SWGI).

Модуль не решает задачу и не зависит от HGS: он читает уже собранный
``plan.json``, поэтому один и тот же отчёт можно снять для любого движка
и сравнить покрытие, время работы/перегонов, переработку и вывоз.
"""

from dataclasses import dataclass

from .plows import OBJECTIVE_WEIGHTS

# Веса целевой функции по ТЗ (T2.7): latency 1.0, deadhead 1.0, waiting 0.5,
# overtime 1000.0, makespan 0.0. Источник -- единый словарь движка.
DEFAULT_OBJECTIVE_WEIGHTS = dict(OBJECTIVE_WEIGHTS)

_WEIGHT_KEYS = {
    "latency": "w_latency",
    "deadhead": "w_deadhead",
    "wait": "w_wait",
    "waiting": "w_wait",
    "overtime": "w_overtime",
    "makespan": "w_makespan",
}


@dataclass(frozen=True)
class ObjectiveBreakdown:
    """Компоненты целевой функции плана (T2.7) и их взвешенная сумма.

    Все компоненты считаются только по таймлайнам машин из ``plan``:
    ``latency`` -- сумма времён завершения рабочих шагов (work), ``deadhead`` --
    суммарное время перегонов (travel), ``wait`` -- суммарное ожидание (wait),
    ``overtime`` -- сумма переработки машин сверх конца смены, ``makespan`` --
    максимальный ``end_s`` по всем таймлайнам. ``total`` -- взвешенная сумма.
    """

    latency: float = 0.0
    deadhead: float = 0.0
    wait: float = 0.0
    overtime: float = 0.0
    makespan: float = 0.0
    total: float = 0.0


def _resolve_weights(weights):
    resolved = dict(DEFAULT_OBJECTIVE_WEIGHTS)
    if weights is None:
        return resolved
    for key, value in dict(weights).items():
        canonical = _WEIGHT_KEYS.get(str(key), str(key))
        if canonical not in resolved:
            raise ValueError(
                f"неизвестный вес целевой функции: {key!r} (допустимы "
                "latency/deadhead/wait/overtime/makespan и их w_* формы)"
            )
        resolved[canonical] = float(value)
    return resolved


def _shift_end_s(plan):
    """Конец смены из метаданных плана (``meta.shift_s``), иначе ``None``."""
    shift = (plan.get("meta") or {}).get("shift_s")
    if isinstance(shift, (list, tuple)) and len(shift) >= 2:
        try:
            return float(shift[1])
        except (TypeError, ValueError):
            return None
    return None


def objective(plan, weights=None):
    """Целевая функция плана только по таймлайнам машин (T2.7).

    Поддерживаются оба вида ключей ``weights``: короткие (``latency``) и
    совместимые с движком (``w_latency``). Переработка считается от
    ``vehicle.shift_end_s`` либо от ``plan.meta.shift_s[1]``; если конец смены
    неизвестен, переработка равна нулю. Рабочий шаг может нести собственный
    ``weight`` (взвешенная сумма завершений), по умолчанию 1.0.
    """
    w = _resolve_weights(weights)
    shift_end = _shift_end_s(plan)
    latency = deadhead = wait = overtime = makespan = 0.0
    for vehicle in plan.get("vehicles") or []:
        timeline = vehicle.get("timeline") or []
        if not timeline:
            continue
        vehicle_end = 0.0
        for leg in timeline:
            kind = leg.get("kind")
            start = float(leg.get("start_s", 0.0))
            end = float(leg.get("end_s", start))
            duration = max(0.0, end - start)
            if kind == "work":
                latency += end * float(leg.get("weight", 1.0))
            elif kind == "travel":
                deadhead += duration
            elif kind == "wait":
                wait += duration
            vehicle_end = max(vehicle_end, end)
        makespan = max(makespan, vehicle_end)
        vehicle_shift_end = vehicle.get("shift_end_s", shift_end)
        if vehicle_shift_end is not None:
            overtime += max(0.0, vehicle_end - float(vehicle_shift_end))
    total = (
        w["w_latency"] * latency
        + w["w_deadhead"] * deadhead
        + w["w_wait"] * wait
        + w["w_overtime"] * overtime
        + w["w_makespan"] * makespan
    )
    return ObjectiveBreakdown(
        latency=latency,
        deadhead=deadhead,
        wait=wait,
        overtime=overtime,
        makespan=makespan,
        total=total,
    )


def plan_metrics(plan):
    """Компактные метрики плана для отчёта о качестве."""
    vehicles = plan.get("vehicles", [])
    work = [leg for veh in vehicles for leg in veh.get("timeline", []) if leg.get("kind") == "work"]
    travel = [
        leg for veh in vehicles for leg in veh.get("timeline", []) if leg.get("kind") == "travel"
    ]
    total = plan.get("metrics", {}).get("total", {})
    plows = plan.get("metrics", {}).get("plows", {})
    return {
        "work_steps": len(work),
        "work_s": round(sum(float(leg["end_s"]) - float(leg["start_s"]) for leg in work), 3),
        "deadhead_s": round(sum(float(leg["end_s"]) - float(leg["start_s"]) for leg in travel), 3),
        "latency": round(sum(float(p.get("latency", 0)) for p in plows.values()), 3),
        "wait_s": round(sum(float(p.get("wait_s", 0)) for p in plows.values()), 3),
        "overtime_s": round(sum(float(p.get("overtime_s", 0)) for p in plows.values()), 3),
        "objective": round(
            sum(float(p.get("latency", 0)) for p in plows.values())
            + sum(float(p.get("deadhead_s", 0)) for p in plows.values())
            + 0.5 * sum(float(p.get("wait_s", 0)) for p in plows.values())
            + 1000.0 * sum(float(p.get("overtime_s", 0)) for p in plows.values()),
            3,
        ),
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
        "delta": {
            k: round(float(b.get(k) or 0) - float(a.get(k) or 0), 3)
            for k in keys
            if isinstance(a.get(k), (int, float)) and isinstance(b.get(k), (int, float))
        },
    }
