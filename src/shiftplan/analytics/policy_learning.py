"""Сигналы для edge policy из операторского разбора смен.

Берём только **подтверждённые** оператором события и только закрытые
протоколы. ``missing_pass`` даёт ребро через ``plan_step_ids`` снимка;
``extra_pass``/``deviation`` — через ``consequence``.

Возвращаем как старые агрегаты (``missing``/``extra``/``deviation``), так и
подробности (``details``) с канонической причиной и ролью ребра
(``planned``/``actual``). Старый формат сохраняется для совместимости.
"""

from ..domain.policy import build_edge_policy
from .reasons import normalize_reason


def _step_edges(protocol):
    snapshot = protocol.get("snapshot") or {}
    versions = snapshot.get("versions") or []
    if not versions:
        return {}
    return {
        s.get("step_id"): (s.get("edge_ids") or [None])[0]
        for s in versions[-1].get("steps", [])
        if s.get("step_id") and s.get("edge_ids")
    }


def collect_signals(store, shift_ids=None):
    """Список сигналов по сменам: missing/extra/deviation только confirmed.

    Каждый сигнал содержит старые агрегаты и ``details`` — по записи на
    подтверждённое событие::

        {"kind": "deviation", "role": "planned", "edge_id": "E3",
         "actual_edge_id": "E4", "reason": "wrong_street",
         "vehicle_id": "С-01", "event_id": "E-0007-deviation"}
    """
    wanted = None if shift_ids is None else set(shift_ids)
    signals = []
    for shift_id in store.protocol_shifts():
        if wanted is not None and shift_id not in wanted:
            continue
        history = store.history(shift_id)
        if not history:
            continue
        protocol = history[0]
        if protocol.get("status") != "closed":
            continue
        step_edges = _step_edges(protocol)
        counts = {"missing": {}, "extra": {}, "deviation": {}}
        details = []

        def bump(kind, edge_id):
            if edge_id:
                counts[kind][edge_id] = counts[kind].get(edge_id, 0) + 1

        for event in protocol.get("events", []):
            review = event.get("review") or {}
            if review.get("status", review.get("state")) != "confirmed":
                continue
            kind = event.get("type")
            reason = normalize_reason(event.get("reason"))
            vehicle_id = event.get("vehicle_id")
            event_id = event.get("event_id")
            if kind == "missing_pass":
                step_ids = event.get("plan_step_ids") or event.get("related_step_ids") or []
                for step_id in step_ids:
                    edge_id = step_edges.get(step_id)
                    if edge_id:
                        bump("missing", edge_id)
                        details.append(
                            {
                                "kind": "missing",
                                "role": "planned",
                                "edge_id": edge_id,
                                "actual_edge_id": None,
                                "reason": reason,
                                "vehicle_id": vehicle_id,
                                "event_id": event_id,
                            }
                        )
                        break
            elif kind == "extra_pass":
                consequence = event.get("consequence") or {}
                edge_id = consequence.get("edge_id")
                if edge_id:
                    bump("extra", edge_id)
                    details.append(
                        {
                            "kind": "extra",
                            "role": "actual",
                            "edge_id": edge_id,
                            "actual_edge_id": edge_id,
                            "reason": reason,
                            "vehicle_id": vehicle_id,
                            "event_id": event_id,
                        }
                    )
            elif kind == "deviation":
                consequence = event.get("consequence") or {}
                actual_edge_id = consequence.get("edge_id")
                planned_edge_id = consequence.get("planned_edge_id")
                # Объезд: вес меняет ПЛАНОВОЕ ребро; фактическое идёт в evidence.
                edge_id = planned_edge_id or actual_edge_id
                if edge_id:
                    bump("deviation", edge_id)
                    details.append(
                        {
                            "kind": "deviation",
                            "role": "planned" if planned_edge_id else "actual",
                            "edge_id": edge_id,
                            "actual_edge_id": actual_edge_id,
                            "reason": reason,
                            "vehicle_id": vehicle_id,
                            "event_id": event_id,
                        }
                    )
        if any(counts.values()) or details:
            signals.append({"shift_id": shift_id, **counts, "details": details})
    return signals


def build_policy_candidate(store, *, shift_ids=None, min_support=2):
    signals = collect_signals(store, shift_ids)
    based_on = [s["shift_id"] for s in signals]
    return build_edge_policy(signals, min_support=min_support, based_on=based_on)
