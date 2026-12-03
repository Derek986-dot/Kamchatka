"""Человекочитаемые пояснения правил edge policy.

Общий код для API-preview и дашборда аналитики: не дублировать форматирование.
"""


def format_reasons(reasons):
    """``{"wrong_street": 1}`` -> ``"wrong_street ×1"``."""
    if not reasons:
        return ""
    return ", ".join(f"{code} ×{count}" for code, count in sorted(reasons.items()))


def format_evidence(evidence):
    """Краткое основание правила: смены, причины, плановое/фактическое ребро."""
    evidence = evidence or {}
    details = []
    reasons = format_reasons(evidence.get("reasons") or {})
    if reasons:
        details.append("причины: " + reasons)
    basis = []
    if evidence.get("missing_shifts"):
        basis.append(f"missing {evidence['missing_shifts']}")
    if evidence.get("extra_shifts"):
        basis.append(f"extra {evidence['extra_shifts']}")
    if evidence.get("deviation_shifts"):
        basis.append(f"deviation {evidence['deviation_shifts']}")
    if basis:
        details.append("подтверждено смен: " + ", ".join(basis))
    planned = evidence.get("planned_edges") or []
    actual = evidence.get("actual_edges") or []
    if planned or actual:
        details.append(
            "по плану %s, фактически %s" % (", ".join(planned) or "—", ", ".join(actual) or "—")
        )
    return "; ".join(details)


def explain_edge_rule(edge_id, rule):
    """Строка вида ``"E3: travel ×1.25, priority ×1.05 (…)``."""
    rule = rule or {}
    parts = []
    travel = float(rule.get("travel_multiplier", 1.0))
    priority = float(rule.get("priority_multiplier", 1.0))
    if abs(travel - 1.0) > 1e-9:
        parts.append(f"travel ×{travel:g}")
    if abs(priority - 1.0) > 1e-9:
        parts.append(f"priority ×{priority:g}")
    if rule.get("skip_service"):
        parts.append("уборка отключена")
    text = f"{edge_id}: " + (", ".join(parts) if parts else "без изменений")
    basis = format_evidence(rule.get("evidence"))
    if basis:
        text += f" ({basis})"
    return text
