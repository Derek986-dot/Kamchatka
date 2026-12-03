"""Правила «причина оператора -> эффект на веса рёбер».

Единственное место, где заданы коэффициенты. Итог ограничивается bounds в
``domain.policy.build_edge_policy``/``validate_policy``.
"""

# reason: {"travel": d, "priority": d, "skip_service": bool}
REASON_EFFECTS = {
    "wrong_street": {"travel": 0.25, "priority": 0.05},
    "traffic": {"travel": 0.15, "priority": 0.05},
    "snow": {"travel": 0.15, "priority": 0.05},
    "closure": {"travel": 0.50, "priority": 0.10, "skip_service": True},
    "equipment_fault": {},  # калибровка времени, не ребро
    "loading_queue": {},  # загрузка, не ребро
    "gps_gap": {},  # качество данных
    "dispatcher_change": {},  # решение диспетчера
    "other": {"travel": 0.10, "priority": 0.05},
    "unknown": {},
}

EVENT_ROLE = {
    "missing_pass": "planned",  # недоделанный проход -> planned edge
    "extra_pass": "actual",  # лишний проезд -> actual edge
    "deviation": "planned",  # объезд -> planned edge (плюс actual в evidence)
}

# Причины, которые не меняют веса рёбер (остаются в evidence).
NON_WEIGHT_REASONS = frozenset(
    reason for reason, effect in REASON_EFFECTS.items() if not effect and reason != "unknown"
)


def apply_reason_effects(reasons):
    """Суммарный эффект набора причин: ``(travel, priority, skip_service)``."""
    travel = 0.0
    priority = 0.0
    skip_service = False
    for reason in reasons:
        effect = REASON_EFFECTS.get(reason) or {}
        travel += float(effect.get("travel", 0.0))
        priority += float(effect.get("priority", 0.0))
        if effect.get("skip_service"):
            skip_service = True
    return travel, priority, skip_service
