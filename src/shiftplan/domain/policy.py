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


def build_edge_policy(
    signals, *, min_support=2, based_on=None, priority_step=0.15, travel_step=0.25
):
    """Кандидат политики из подтверждённых сигналов по рёбрам.

    ``signals`` — список по сменам::

        {"shift_id": "...",
         "missing": {"A1": 2}, "extra": {"A1": 1}, "deviation": {"B2": 1}}

    ``min_support`` — минимум разных смен с сигналом данного типа.
    Множители ограничены [0.5, 2] и не меняются без доказательств.
    """
    if min_support < 1:
        raise PolicyError("min_support должен быть >= 1")
    agg = {}
    for signal in signals or []:
        shift = signal.get("shift_id")
        if not shift:
            continue
        for kind in ("missing", "extra", "deviation"):
            for edge_id, count in (signal.get(kind) or {}).items():
                item = agg.setdefault(
                    str(edge_id),
                    {
                        "missing": 0,
                        "extra": 0,
                        "deviation": 0,
                        "missing_shifts": set(),
                        "extra_shifts": set(),
                        "deviation_shifts": set(),
                    },
                )
                item[kind] += int(count)
                item[f"{kind}_shifts"].add(shift)
    edges = {}
    for edge_id, item in sorted(agg.items()):
        missing = len(item["missing_shifts"])
        extra = len(item["extra_shifts"])
        deviation = len(item["deviation_shifts"])
        priority = 1.0
        if missing >= min_support or extra >= min_support:
            priority = 1.0 + priority_step * (missing - extra)
            priority = max(0.5, min(2.0, priority))
        travel = 1.0
        if deviation >= min_support:
            travel = 1.0 + travel_step * deviation
            travel = max(1.0, min(2.0, travel))
        if abs(priority - 1.0) < 1e-9 and abs(travel - 1.0) < 1e-9:
            continue
        edges[edge_id] = {
            "priority_multiplier": round(priority, 3),
            "travel_multiplier": round(travel, 3),
            "skip_service": False,
            "evidence": {
                "missing": item["missing"],
                "extra": item["extra"],
                "deviation": item["deviation"],
                "missing_shifts": missing,
                "extra_shifts": extra,
                "deviation_shifts": deviation,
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
