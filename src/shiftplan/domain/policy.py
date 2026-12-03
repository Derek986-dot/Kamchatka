"""Политика рёбер: веса проезда/срочности и разрешённый скип уборки.

Политика — версионируемый объект, который оператор/аналитик утверждает
отдельно (или вместе с калибровкой). В планировщике она меняет:

- ``travel_multiplier`` — стоимость проезда (Dijkstra выбирает другой путь,
  но таймлайн считает фактическое время);
- ``priority_multiplier`` — вес задачи ``priority * length`` (срочность);
- ``skip_service`` — ребро не убирается, но остаётся проезжим.

Формат::

    {"schema_version": "shiftplan-edge-policy/1",
     "version": "EP-...", "status": "candidate|approved",
     "defaults": {"travel_multiplier": 1.0, "priority_multiplier": 1.0,
                  "skip_service": false},
     "edges": {"A1": {"travel_multiplier": 1.2,
                      "priority_multiplier": 1.15, "skip_service": false}},
     "based_on": ["zone/2026-11-21", ...],
     "evidence": {"A1": {"missing_shifts": 2, "extra_shifts": 0,
                         "deviation_shifts": 1}}}
"""

import hashlib
import json

SCHEMA_VERSION = "shiftplan-edge-policy/1"
MULTIPLIER_MIN = 0.2
MULTIPLIER_MAX = 5.0
DEFAULTS = {"travel_multiplier": 1.0, "priority_multiplier": 1.0, "skip_service": False}


class PolicyError(ValueError):
    """Политика некорректна или не может быть применена."""


def _num(value, field):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise PolicyError(f"{field} должен быть числом: {value!r}") from None
    if number != number or number in (float("inf"), float("-inf")):
        raise PolicyError(f"{field} должен быть конечным числом")
    return number


def _bound(number, field):
    if not (MULTIPLIER_MIN <= number <= MULTIPLIER_MAX):
        raise PolicyError(f"{field}={number:g} вне границ [{MULTIPLIER_MIN:g}, {MULTIPLIER_MAX:g}]")
    return number


def validate_policy(policy):
    """Проверить формат; бросить PolicyError. Возвращает True."""
    if not isinstance(policy, dict):
        raise PolicyError("политика должна быть объектом")
    if policy.get("schema_version") not in (None, SCHEMA_VERSION):
        raise PolicyError(f"неподдерживаемая schema_version: {policy.get('schema_version')!r}")
    if not isinstance(policy.get("version"), str) or not policy["version"]:
        raise PolicyError("у политики нет version")
    if policy.get("status") not in ("candidate", "approved"):
        raise PolicyError("status должен быть candidate или approved")
    defaults = policy.get("defaults") or {}
    for key, value in defaults.items():
        if key == "skip_service":
            if not isinstance(value, bool):
                raise PolicyError("defaults.skip_service должен быть bool")
        elif key in ("travel_multiplier", "priority_multiplier"):
            _bound(_num(value, f"defaults.{key}"), f"defaults.{key}")
        else:
            raise PolicyError(f"неизвестный defaults-ключ: {key}")
    edges = policy.get("edges") or {}
    if not isinstance(edges, dict):
        raise PolicyError("edges должен быть объектом")
    for edge_id, rule in edges.items():
        if not isinstance(rule, dict):
            raise PolicyError(f"edges[{edge_id!r}] должен быть объектом")
        for key, value in rule.items():
            if key == "skip_service":
                if not isinstance(value, bool):
                    raise PolicyError(f"edges[{edge_id!r}].skip_service должен быть bool")
            elif key in ("travel_multiplier", "priority_multiplier"):
                _bound(_num(value, f"edges[{edge_id!r}].{key}"), f"edges[{edge_id!r}].{key}")
            elif key == "evidence":
                if not isinstance(value, dict):
                    raise PolicyError(f"edges[{edge_id!r}].evidence должен быть объектом")
            else:
                raise PolicyError(f"edges[{edge_id!r}]: неизвестный ключ {key!r}")
    return True


def is_active(policy):
    return bool(isinstance(policy, dict) and policy.get("status") == "approved")


def rule(policy, edge_id):
    """Итоговое правило ребра: defaults + edges[edge_id]."""
    if not isinstance(policy, dict):
        return dict(DEFAULTS)
    out = dict(DEFAULTS)
    out.update(policy.get("defaults") or {})
    out.update((policy.get("edges") or {}).get(str(edge_id)) or {})
    return out


def travel_multiplier(policy, edge_id):
    return float(rule(policy, edge_id).get("travel_multiplier", 1.0))


def priority_multiplier(policy, edge_id):
    return float(rule(policy, edge_id).get("priority_multiplier", 1.0))


def skip_service(policy, edge_id):
    return bool(rule(policy, edge_id).get("skip_service", False))


def fingerprint(policy):
    canonical = {
        k: v for k, v in (policy or {}).items() if k not in ("version", "status", "decisions")
    }
    return hashlib.sha1(
        json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
            "utf-8"
        )
    ).hexdigest()


def _new_aggregate():
    return {
        "missing": 0,
        "extra": 0,
        "deviation": 0,
        "missing_shifts": set(),
        "extra_shifts": set(),
        "deviation_shifts": set(),
        # Только отклонения с плановым ребром меняют вес (роль planned).
        "deviation_weight_shifts": set(),
        # Смены, давшие details: для них вес travel идёт только от причин.
        "detail_shifts": set(),
        "reasons": {},
        "actual_edges": set(),
        "planned_edges": set(),
    }


def build_edge_policy(
    signals, *, min_support=2, based_on=None, priority_step=0.15, travel_step=0.25
):
    """Кандидат политики из подтверждённых сигналов по рёбрам.

    ``signals`` — список по сменам. Поддерживаются два формата:

    * старые агрегаты (совместимость)::

        {"shift_id": "...",
         "missing": {"A1": 2}, "extra": {"A1": 1}, "deviation": {"B2": 1}}

    * подробности с канонической причиной и ролью ребра::

        {"shift_id": "...", "details": [
            {"kind": "deviation", "role": "planned", "edge_id": "E3",
             "actual_edge_id": "E4", "reason": "wrong_street", ...}]}

    Если у сигнала есть ``details``, они авторитетны и используются вместо
    старых агрегатов. Для них ``travel`` меняют только ``REASON_EFFECTS`` из
    ``analytics.reason_weights``, а базовая priority-логика
    (``missing`` повышает, ``extra`` понижает) сохраняется.

    ``min_support`` — минимум разных смен с сигналом данного типа.
    Множители ограничены ``travel`` [1.0, 2.0] и ``priority`` [0.5, 2.0].
    """
    if min_support < 1:
        raise PolicyError("min_support должен быть >= 1")
    # Локальный импорт: analytics/__init__ тянет domain, поэтому импорт на
    # уровне модуля создал бы цикл. Во время вызова пакет уже загружен.
    from ..analytics.reason_weights import apply_reason_effects

    agg = {}

    def item_for(edge_id):
        return agg.setdefault(str(edge_id), _new_aggregate())

    def note(edge_id, kind, shift, *, role, reason, actual_edge_id, weight):
        item = item_for(edge_id)
        item["detail_shifts"].add(shift)
        item[kind] += 1
        item[f"{kind}_shifts"].add(shift)
        if kind == "deviation" and weight:
            item["deviation_weight_shifts"].add(shift)
        if role == "planned":
            item["planned_edges"].add(str(edge_id))
        actual = actual_edge_id if actual_edge_id is not None else None
        if actual is None and kind == "extra":
            actual = edge_id
        if actual is not None:
            item["actual_edges"].add(str(actual))
        # Причина идёт в evidence и влияет на вес только у применимых записей.
        if weight and reason:
            item["reasons"][reason] = item["reasons"].get(reason, 0) + 1

    for signal in signals or []:
        shift = signal.get("shift_id")
        if not shift:
            continue
        details = signal.get("details") or []
        if details:
            for detail in details:
                kind = detail.get("kind")
                edge_id = detail.get("edge_id")
                if kind not in ("missing", "extra", "deviation") or not edge_id:
                    continue
                role = detail.get("role") or ("actual" if kind == "extra" else "planned")
                weight = not (kind == "deviation" and role != "planned")
                note(
                    edge_id,
                    kind,
                    shift,
                    role=role,
                    reason=detail.get("reason"),
                    actual_edge_id=detail.get("actual_edge_id"),
                    weight=weight,
                )
            continue
        for kind in ("missing", "extra", "deviation"):
            for edge_id, count in (signal.get(kind) or {}).items():
                item = item_for(edge_id)
                item[kind] += int(count)
                item[f"{kind}_shifts"].add(shift)
                if kind == "deviation":
                    item["deviation_weight_shifts"].add(shift)

    edges = {}
    for edge_id, item in sorted(agg.items()):
        missing = len(item["missing_shifts"])
        extra = len(item["extra_shifts"])
        deviation = len(item["deviation_shifts"])
        deviation_weight = len(item["deviation_weight_shifts"])
        supported = (
            missing >= min_support or extra >= min_support or deviation_weight >= min_support
        )
        if not supported:
            continue
        base_priority = 1.0
        if missing >= min_support or extra >= min_support:
            base_priority = 1.0 + priority_step * (missing - extra)
            base_priority = max(0.5, min(2.0, base_priority))
        # Детали авторитетны: travel меняют только причины (§2.3). Для старых
        # сигналов без details сохраняем прежний шаг от deviation.
        has_details = bool(item["detail_shifts"])
        base_travel = 1.0
        if not has_details and deviation_weight >= min_support:
            base_travel = 1.0 + travel_step * deviation_weight
            base_travel = max(1.0, min(2.0, base_travel))

        reasons = {code: count for code, count in item["reasons"].items() if count > 0}
        travel_effect, priority_effect, skip = apply_reason_effects(reasons)
        travel = base_travel
        if travel_effect > 0:
            travel = max(1.0, min(2.0, 1.0 + travel_effect))
        priority = max(0.5, min(2.0, base_priority + priority_effect))
        if abs(priority - 1.0) < 1e-9 and abs(travel - 1.0) < 1e-9 and not skip:
            continue
        edges[edge_id] = {
            "priority_multiplier": round(priority, 3),
            "travel_multiplier": round(travel, 3),
            "skip_service": bool(skip),
            "evidence": {
                "missing": item["missing"],
                "extra": item["extra"],
                "deviation": item["deviation"],
                "missing_shifts": missing,
                "extra_shifts": extra,
                "deviation_shifts": deviation,
                "reasons": dict(sorted(reasons.items())),
                "actual_edges": sorted(item["actual_edges"]),
                "planned_edges": sorted(item["planned_edges"]),
            },
        }
    policy = {
        "schema_version": SCHEMA_VERSION,
        "status": "candidate",
        "defaults": dict(DEFAULTS),
        "edges": edges,
        "based_on": sorted(based_on or []),
    }
    policy["version"] = "EP-" + fingerprint(policy)[:12]
    validate_policy(policy)
    return policy
