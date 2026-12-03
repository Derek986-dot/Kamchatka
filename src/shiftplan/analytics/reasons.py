"""Единый канонический список причин отклонений.

Единственный источник правды для backend и SPA (``web/src/reasons.ts``).
Старые коды/алиасы читаются через :func:`normalize_reason`; запись всегда
каноническая.
"""

CANONICAL_REASONS = (
    "wrong_street",  # не та улица / объезд
    "traffic",  # пробки / объезд
    "equipment_fault",  # поломка техники
    "snow",  # снегопад / видимость
    "closure",  # перекрытие / ДТП
    "loading_queue",  # очередь на погрузку
    "gps_gap",  # пропуск GPS
    "dispatcher_change",  # решение диспетчера
    "other",  # другое
    "unknown",  # внутренний fallback, не выбирается в UI
)

REASON_LABELS = {
    "wrong_street": "Не та улица / объезд",
    "traffic": "Пробки / объезд",
    "equipment_fault": "Поломка техники",
    "snow": "Снегопад / видимость",
    "closure": "Перекрытие / ДТП",
    "loading_queue": "Очередь на погрузку",
    "gps_gap": "Пропуск GPS",
    "dispatcher_change": "Решение диспетчера",
    "other": "Другое",
    "unknown": "Не указано",
}

REASON_ALIASES = {
    "blocked": "closure",
    "equipment": "equipment_fault",
    "wrong_road": "wrong_street",
    "weather": "snow",
    "missing_pass": "other",  # это тип события, а не причина
}


def normalize_reason(value):
    """Приводит код/алиас к каноническому; неизвестное -> ``unknown``."""
    if value is None:
        return "unknown"
    code = str(value).strip().lower()
    if code in CANONICAL_REASONS:
        return code
    return REASON_ALIASES.get(code, "unknown")


def reason_choices():
    """Список ``{code,label}`` для UI (канонический порядок)."""
    return [{"code": code, "label": REASON_LABELS[code]} for code in CANONICAL_REASONS]
