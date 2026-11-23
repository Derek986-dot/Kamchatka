# -*- coding: utf-8 -*-
"""Операторский цикл: разбор смены -> кандидат калибровки -> approve/rollback.

Модуль связывает уже существующие части (ProtocolStore, gps/compare,
calibration) в один предсказуемый процесс и даёт CLI:

    python -m shiftplan.analytics.workflow queue --db analytics.sqlite --shift zone/2026-11-23
    python -m shiftplan.analytics.workflow review --db ... --event E-0001-late \
        --protocol-version 1 --status confirmed --reason traffic --author operator1
    python -m shiftplan.analytics.workflow close --db ... --shift ... --author operator1
    python -m shiftplan.analytics.workflow candidate --db ... --out candidate.json \
        --min-support 30 --min-shifts 3 --author analyst
    python -m shiftplan.analytics.workflow approve --db ... --version CP-xxxx \
        --author lead --comment "проверено на holdout"
    python -m shiftplan.analytics.workflow rollback --db ... --author lead
    python -m shiftplan.analytics.workflow apply --db ... --input next.json --output next2.json

GPS сюда не входит: наблюдения уже сохранены протоколом смены. Позже
синтетический GPS прогоняется через gps/compare и создаёт те же протоколы.
"""
import argparse
import hashlib
import json
import os
import sys

from ..policy import (DEFAULTS, SCHEMA_VERSION, fingerprint as policy_fingerprint,
                      validate_policy)
from .calibration import (collect_observations, evaluate_profile, fit_profile)
from .policy_learning import build_policy_candidate
from .protocol import ProtocolStore, utc_now


class WorkflowError(RuntimeError):
    """Операторский шаг не выполнен: понятная ошибка без трейсбека."""


# ------------------------------------------------------------------ разбор
def review_queue(store, shift_id):
    """Что оператору показывать по смене: версия, счётчики, открытые события."""
    history = store.history(shift_id)
    if not history:
        raise WorkflowError(f"нет протокола/анализа для смены {shift_id!r}")
    latest = history[0]
    counts = {}
    open_events = []
    for event in latest.get("events", []):
        review = event.get("review") or {}
        status = review.get("status", "open")
        counts[status] = counts.get(status, 0) + 1
        if status == "open":
            open_events.append({
                "event_id": event.get("event_id"),
                "type": event.get("type"),
                "vehicle_id": event.get("vehicle_id"),
                "confidence": event.get("confidence"),
                "consequence": event.get("consequence"),
                "interval": event.get("interval"),
            })
    return {
        "shift_id": shift_id,
        "protocol_id": latest["protocol_id"],
        "protocol_version": latest["version"],
        "protocol_status": latest["status"],
        "review_counts": counts,
        "open_events": open_events,
        "versions": [{"version": p["version"], "status": p["status"],
                      "created_at": p["created_at"],
                      "closed_at": p["closed_at"]}
                     for p in history],
    }


def close_shift(store, shift_id, *, author):
    """Закрыть последнюю открытую версию протокола (фиксирует наблюдения)."""
    history = store.history(shift_id)
    opened = [p for p in history if p["status"] != "closed"]
    if not opened:
        raise WorkflowError(f"смена {shift_id!r} уже закрыта")
    protocol = opened[0]
    try:
        return store.close_protocol(protocol["protocol_id"],
                                    version=protocol["version"], author=author)
    except Exception as exc:  # ConflictError и прочее -> понятный текст
        raise WorkflowError(str(exc)) from None


# ------------------------------------------------------------------ калибровка
def _rehash(profile):
    base = {k: v for k, v in profile.items() if k != "version"}
    return "CP-" + hashlib.sha1(json.dumps(
        base, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:12]


def build_candidate(store, *, shift_ids=None, min_support=30, min_shifts=3,
                    validation_shift_ids=None, author=None,
                    policy_min_shifts=2):
    """Собрать кандидата из закрытых протоколов и сохранить его в истории."""
    batches = store.closed_observations(shift_ids)
    if not batches:
        raise WorkflowError(
            "нет закрытых протоколов с наблюдениями: сначала закройте разбор")
    protocols = [{"shift_id": b["shift_id"], "status": "closed",
                  "observations": b["observations"]} for b in batches]
    observations = collect_observations(protocols)
    if not observations:
        raise WorkflowError("в закрытых протоколах нет наблюдений")
    if min_support < 1 or min_shifts < 1:
        raise WorkflowError("min_support и min_shifts должны быть >= 1")

    profile = fit_profile(observations, min_support=min_support,
                          min_shifts=min_shifts,
                          validation_shift_ids=validation_shift_ids)
    holdout = list(profile.get("validation_shift_ids") or [])
    validation = [o for o in observations
                  if o.get("shift_date") in set(holdout)]
    metrics = evaluate_profile(validation, profile)
    metrics["sufficient"] = bool(profile.get("groups")) and bool(validation)
    metrics["eligible_observations"] = sum(1 for o in observations
                                           if o.get("eligible"))
    metrics["total_observations"] = len(observations)
    metrics["based_on_shifts"] = sorted(b["shift_id"] for b in batches)
    metrics["holdout_shifts"] = holdout
    metrics["input_protocols"] = [
        {"shift_id": b["shift_id"], "version": b["version"],
         "observations": len(b["observations"])} for b in batches]
    edge_policy = build_policy_candidate(
        store, shift_ids=[b["shift_id"] for b in batches],
        min_support=policy_min_shifts)
    if edge_policy.get("edges"):
        profile["edge_policy"] = edge_policy
        profile["version"] = _rehash(profile)
        metrics["edge_policy"] = {
            "version": edge_policy["version"],
            "edges": len(edge_policy["edges"]),
            "based_on": edge_policy.get("based_on", []),
        }
    else:
        metrics["edge_policy"] = {"version": None, "edges": 0}
    return store.save_candidate(profile, metrics=metrics,
                                based_on=[b["shift_id"] for b in batches],
                                holdout=holdout, author=author)


def apply_profile(store, input_path, output_path, *, version=None):
    """Положить approved-профиль в meta следующего входного JSON."""
    if version:
        profile = store.get_profile(version)
    else:
        profile = store.active_profile()
    if profile is None:
        raise WorkflowError("нет активного approved-профиля")
    if profile.get("status") != "approved":
        raise WorkflowError(
            f"профиль {profile.get('version')} не approved "
            f"(status={profile.get('status')})")
    with open(input_path, encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("meta", {})["calibration_profile"] = profile
    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return {"profile_version": profile["version"],
            "groups": sorted((profile.get("groups") or {}).keys()),
            "input": os.path.abspath(input_path),
            "output": os.path.abspath(output_path)}


def manual_policy(store, rules, *, author=None, based_on=None):
    """Ручной кандидат политики (например, skip_service для участка).

    Создаёт policy-only профиль: тайминги не меняются, но после approve
    применяются веса/скипы рёбер.
    """
    edges = {str(edge_id): dict(rule) for edge_id, rule in rules.items()}
    if not edges:
        raise WorkflowError("нет правил для политики")
    policy = {
        "schema_version": SCHEMA_VERSION,
        "status": "candidate",
        "defaults": dict(DEFAULTS),
        "edges": edges,
        "based_on": list(based_on or []),
    }
    policy["version"] = "EP-" + policy_fingerprint(policy)[:12]
    validate_policy(policy)
    profile = {
        "schema_version": "shiftplan-policy-profile/1",
        "version": policy["version"],
        "status": "candidate",
        "groups": {},
        "edge_policy": policy,
    }
    metrics = {"sufficient": True, "manual": True,
               "edge_policy_edges": len(edges)}
    return store.save_candidate(profile, metrics=metrics,
                                based_on=list(based_on or []), holdout=[],
                                author=author)


def workflow_status(store):
    profiles = store.list_profiles()
    active = store.active_profile()
    return {
        "active_profile": active.get("version") if active else None,
        "profiles": [{
            "version": p.get("version"),
            "status": p.get("status"),
            "sufficient": (p.get("metrics") or {}).get("sufficient"),
            "created_at": p.get("created_at"),
            "approved_by": p.get("approved_by"),
            "groups": sorted((p.get("groups") or {}).keys()),
        } for p in profiles],
        "shifts": store.protocol_shifts(),
        "decisions": store.decisions(),
    }


# ------------------------------------------------------------------ CLI
def _print(obj):
    json.dump(obj, sys.stdout, ensure_ascii=False, indent=2)
    print()


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="shiftplan.analytics.workflow",
        description="Операторский цикл разбора смены и калибровки")
    sub = ap.add_subparsers(dest="cmd", required=True)

    q = sub.add_parser("queue", help="очередь разбора по смене")
    q.add_argument("--db", required=True)
    q.add_argument("--shift", default=None)
    q.add_argument("--all", action="store_true",
                   help="показать очереди по всем сменам")

    r = sub.add_parser("review", help="решение оператора по событию")
    r.add_argument("--db", required=True)
    r.add_argument("--event", required=True)
    r.add_argument("--protocol-version", type=int, required=True)
    r.add_argument("--status", required=True,
                   choices=["confirmed", "rejected", "open"])
    r.add_argument("--reason", default="unknown")
    r.add_argument("--author", required=True)
    r.add_argument("--comment", default=None)

    c = sub.add_parser("close", help="закрыть протокол смены")
    c.add_argument("--db", required=True)
    c.add_argument("--shift", required=True)
    c.add_argument("--author", required=True)

    cand = sub.add_parser("candidate", help="сформировать кандидата калибровки")
    cand.add_argument("--db", required=True)
    cand.add_argument("--out", default=None)
    cand.add_argument("--shift", action="append", dest="shifts",
                      help="ограничить смены (можно повторять)")
    cand.add_argument("--min-support", type=int, default=30)
    cand.add_argument("--min-shifts", type=int, default=3)
    cand.add_argument("--policy-min-shifts", type=int, default=2,
                      help="минимум смен с подтверждённым сигналом по ребру")
    cand.add_argument("--holdout", default=None,
                      help="даты holdout через запятую (YYYY-MM-DD)")
    cand.add_argument("--author", default="analyst")

    ap_ = sub.add_parser("approve", help="одобрить профиль")
    ap_.add_argument("--db", required=True)
    ap_.add_argument("--version", required=True)
    ap_.add_argument("--author", required=True)
    ap_.add_argument("--comment", default=None)

    rj = sub.add_parser("reject", help="отклонить профиль")
    rj.add_argument("--db", required=True)
    rj.add_argument("--version", required=True)
    rj.add_argument("--author", required=True)
    rj.add_argument("--comment", default=None)

    ps = sub.add_parser("policy-set", help="ручная политика рёбер (кандидат)")
    ps.add_argument("--db", required=True)
    ps.add_argument("--rules", default=None,
                    help="JSON-файл {edge_id: {travel_multiplier, ...}}")
    ps.add_argument("--edge", default=None)
    ps.add_argument("--travel-multiplier", type=float, default=None)
    ps.add_argument("--priority-multiplier", type=float, default=None)
    ps.add_argument("--skip-service", action="store_true")
    ps.add_argument("--author", required=True)

    rb = sub.add_parser("rollback", help="вернуть предыдущий approved-профиль")
    rb.add_argument("--db", required=True)
    rb.add_argument("--to", default=None)
    rb.add_argument("--author", required=True)
    rb.add_argument("--comment", default=None)

    a = sub.add_parser("apply", help="встроить approved-профиль во вход")
    a.add_argument("--db", required=True)
    a.add_argument("--input", required=True)
    a.add_argument("--output", required=True)
    a.add_argument("--version", default=None)

    st = sub.add_parser("status", help="состояние профилей и решений")
    st.add_argument("--db", required=True)

    args = ap.parse_args(argv)
    store = ProtocolStore(args.db)
    try:
        if args.cmd == "queue":
            if args.all:
                _print({sid: review_queue(store, sid)
                        for sid in store.protocol_shifts()})
            elif not args.shift:
                raise WorkflowError("укажите --shift или --all")
            else:
                _print(review_queue(store, args.shift))
        elif args.cmd == "review":
            event = store.review(args.event,
                                 protocol_version=args.protocol_version,
                                 status=args.status, reason=args.reason,
                                 author=args.author, comment=args.comment,
                                 source="operator")
            _print(event)
        elif args.cmd == "close":
            _print(close_shift(store, args.shift, author=args.author))
        elif args.cmd == "candidate":
            holdout = ([x.strip() for x in args.holdout.split(",") if x.strip()]
                       if args.holdout else None)
            profile = build_candidate(
                store, shift_ids=args.shifts,
                min_support=args.min_support, min_shifts=args.min_shifts,
                validation_shift_ids=holdout, author=args.author,
                policy_min_shifts=args.policy_min_shifts)
            if args.out:
                with open(args.out, "w", encoding="utf-8") as f:
                    json.dump(profile, f, ensure_ascii=False, indent=2)
                    f.write("\n")
            _print(profile)
        elif args.cmd == "approve":
            _print(store.approve_profile(args.version, author=args.author,
                                         comment=args.comment))
        elif args.cmd == "reject":
            _print(store.reject_profile(args.version, author=args.author,
                                        comment=args.comment))
        elif args.cmd == "policy-set":
            rules = {}
            if args.rules:
                with open(args.rules, encoding="utf-8") as f:
                    rules.update(json.load(f))
            if args.edge:
                rule = {}
                if args.travel_multiplier is not None:
                    rule["travel_multiplier"] = args.travel_multiplier
                if args.priority_multiplier is not None:
                    rule["priority_multiplier"] = args.priority_multiplier
                if args.skip_service:
                    rule["skip_service"] = True
                if not rule:
                    raise WorkflowError(
                        "для --edge нужен хотя бы один из множителей/--skip-service")
                rules[args.edge] = rule
            _print(manual_policy(store, rules, author=args.author))
        elif args.cmd == "rollback":
            _print(store.rollback_profile(author=args.author,
                                          comment=args.comment,
                                          to_version=args.to))
        elif args.cmd == "apply":
            _print(apply_profile(store, args.input, args.output,
                                 version=args.version))
        elif args.cmd == "status":
            _print(workflow_status(store))
        return 0
    except (WorkflowError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"ошибка: {exc}", file=sys.stderr)
        return 2
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
