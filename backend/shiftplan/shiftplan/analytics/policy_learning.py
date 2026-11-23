# -*- coding: utf-8 -*-
"""Сигналы для edge policy из операторского разбора смен.

Берём только **подтверждённые** оператором события и только закрытые
протоколы. ``missing_pass`` даёт ребро через ``plan_step_ids`` снимка;
``extra_pass``/``deviation`` — через ``consequence.edge_id``.

Ничего не меняем автоматически: результат — кандидат политики, который
попадает в профиль и требует approve.
"""
from ..policy import build_edge_policy


def _step_edges(protocol):
    snapshot = protocol.get("snapshot") or {}
    versions = snapshot.get("versions") or []
    if not versions:
        return {}
    return {s.get("step_id"): (s.get("edge_ids") or [None])[0]
            for s in versions[-1].get("steps", [])
            if s.get("step_id") and s.get("edge_ids")}


def collect_signals(store, shift_ids=None):
    """Список сигналов по сменам: missing/extra/deviation только confirmed."""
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

        def bump(kind, edge_id):
            if edge_id:
                counts[kind][edge_id] = counts[kind].get(edge_id, 0) + 1

        for event in protocol.get("events", []):
            review = event.get("review") or {}
            if review.get("status", review.get("state")) != "confirmed":
                continue
            kind = event.get("type")
            if kind == "missing_pass":
                step_ids = (event.get("plan_step_ids")
                            or event.get("related_step_ids") or [])
                for step_id in step_ids:
                    edge_id = step_edges.get(step_id)
                    if edge_id:
                        bump("missing", edge_id)
                        break
            elif kind in ("extra_pass", "deviation"):
                consequence = event.get("consequence") or {}
                bump(kind, consequence.get("edge_id"))
        if any(counts.values()):
            signals.append({"shift_id": shift_id, **counts})
    return signals


def build_policy_candidate(store, *, shift_ids=None, min_support=2):
    signals = collect_signals(store, shift_ids)
    based_on = [s["shift_id"] for s in signals]
    return build_edge_policy(signals, min_support=min_support,
                             based_on=based_on)
