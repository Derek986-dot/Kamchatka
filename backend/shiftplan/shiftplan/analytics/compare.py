# -*- coding: utf-8 -*-
"""Compare graph-matched observations with the plan snapshot."""
from datetime import datetime, timezone


def _dt(v):
    if v is None:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _active_version(store, at=None):
    versions = store.get("versions", [])
    if not at:
        return versions[-1]
    t = _dt(at)
    if t is None:
        return versions[-1]
    eligible = []
    for v in versions:
        since = _dt(v.get("effective_from_utc", v.get("issued_at_utc")))
        if since is not None and since <= t:
            eligible.append(v)
    return eligible[-1] if eligible else versions[0]


def compare_plan(matched, snapshot_store, *, profile=None):
    """Build stable event JSON from matcher output and an immutable snapshot.

    A passage can satisfy only one work assignment. Low-confidence/ambiguous
    passages never produce a false missing-pass event.
    """
    profile = profile or {}
    passages = list(matched.get("observed_passages", []))
    versions = snapshot_store.get("versions", [])
    if not versions: raise ValueError("snapshot has no versions")
    # Keep version identity per observation: a later reissue must not rewrite
    # the assignment that was effective when an earlier passage occurred.
    # Assignment identity is (plan_version_id, step_id): ordinal step IDs are
    # reused across reissues, so a bare step_id may belong to another edge in
    # a later version (F-11 / ALG-07).
    used = set(); events = []; observed = []
    for stop in matched.get("stops", []):
        events.append({"event_id": "E-STOP-" + str(stop.get("fragment_id")), "type": "stop", "confidence": 1.0, "interval": {"start_utc": stop.get("start_utc"), "end_utc": stop.get("end_utc")}, "vehicle_id": stop.get("vehicle_id"), "plan_step_ids": [], "gps_fragment_ids": [stop.get("fragment_id")], "point_refs": stop.get("point_refs", []), "consequence": {"duration_s": stop.get("duration_s")}, "source": "gps_match", "review": {"state": "open", "reason": None}})
    for p in passages:
        observed.append(dict(p))
        if not p.get("entry_utc") or not p.get("edge_id"):
            continue  # наблюдение без времени/ребра сравнивать не с чем
        active = _active_version(snapshot_store, p.get("entry_utc"))
        active_id = active.get("plan_version_id")
        # Resolve against the actual active version steps. Reissued plans may
        # reuse ordinal step IDs, so filtering a cross-version index is unsafe.
        candidates = [s for s in active.get("steps", []) if s.get("type") == "work" and p.get("edge_id") in s.get("edge_ids", []) and (active_id, s["step_id"]) not in used and s.get("start_utc") and (not p.get("vehicle_id") or s.get("vehicle_id") == p.get("vehicle_id"))]
        eligible = p.get("confidence", 0) >= float(profile.get("min_confidence", .55)) and not p.get("ambiguous")
        if candidates and eligible:
            # nearest planned time, while respecting direction and active version.
            pe = _dt(p["entry_utc"])
            candidates.sort(key=lambda s: abs((pe - _dt(s["start_utc"])).total_seconds()))
            s = candidates[0]
            used.add((active_id, s["step_id"]))
            delay = (_dt(p["entry_utc"]) - _dt(s["start_utc"])).total_seconds()
            if delay >= float(profile.get("late_s", 180)):
                events.append(_event("late", p, s, consequence={"delay_s": delay}))
        elif p.get("confidence", 0) >= float(profile.get("min_confidence", .55)) and not p.get("ambiguous"):
            planned_transit = any(p.get("edge_id") in s.get("edge_ids", []) and s.get("type") == "travel" for s in active.get("steps", []))
            if planned_transit:
                continue
            events.append(_event("deviation", p, None, consequence={"edge_id": p.get("edge_id")}))
    # Missing is only safe when all fragments covering the planned interval are present.
    completeness = _completeness(matched, profile)
    latest = _active_version(snapshot_store)
    latest_id = latest.get("plan_version_id")
    steps = [s for s in latest.get("steps", []) if s.get("type") == "work"]
    if completeness >= float(profile.get("missing_completeness", .8)) and not matched.get("gaps"):
        for s in steps:
            if (latest_id, s["step_id"]) not in used:
                events.append(_event("missing_pass", None, s, consequence={"reason": "no_observed_passage"}))
    elif steps:
        events.append({"event_id": "E-INSUFFICIENT-001", "type": "insufficient_data", "confidence": round(completeness, 4), "interval": {"start_utc": None, "end_utc": None}, "gps_fragment_ids": [f.get("fragment_id") for f in matched.get("fragments", [])]})
    for i, event in enumerate(events, 1):
        event["event_id"] = f"E-{i:04d}-{event.get('type')}"  # unique within merged analysis
    return {"schema_version": "shiftplan-analysis/1", "plan_version_ids": [v.get("plan_version_id") for v in versions], "observed_passages": observed, "events": events, "metrics": {"assigned_passes": len(used), "planned_passes": len(steps), "gps_completeness": completeness, "unknown_passes": max(0, len(steps)-len(used))}}


def _completeness(matched, profile):
    total = sum(f.get("point_count", 0) for f in matched.get("fragments", []))
    gaps = sum(1 for _ in matched.get("gaps", []))
    if not total: return 0.0
    return max(0.0, min(1.0, 1.0 - gaps / max(1.0, total + gaps)))


def _event(kind, passage, step, consequence):
    seed = (passage or {}).get("edge_id") or (step or {}).get("step_id") or kind
    event = {"event_id": f"E-{kind.upper()}-{seed}", "type": kind, "confidence": (passage or {}).get("confidence", 1.0), "interval": {"start_utc": (passage or {}).get("entry_utc") or (step or {}).get("start_utc"), "end_utc": (passage or {}).get("exit_utc") or (step or {}).get("end_utc")}, "vehicle_id": (passage or {}).get("vehicle_id") or (step or {}).get("vehicle_id"), "plan_step_ids": [step["step_id"]] if step else [], "gps_fragment_ids": [(passage or {}).get("fragment_id")] if passage else [], "point_refs": (passage or {}).get("point_refs", []), "consequence": consequence, "source": "gps_match", "review": {"state": "open", "reason": None}}
    return event


def analyze_shift(points, snapshot_store, *, vehicle_id=None, profile=None):
    from .match import match_track
    graph = snapshot_store["graph"]
    pts = [p for p in points if vehicle_id is None or p.get("vehicle_id") == vehicle_id]
    # Fragment and match each vehicle independently; a gap on one tracker
    # must not bridge onto another vehicle's route.
    vehicles = sorted({p.get("vehicle_id") for p in pts})
    matched_by_vehicle = [match_track([p for p in pts if p.get("vehicle_id") == vid], graph, profile=profile) for vid in vehicles]
    if len(matched_by_vehicle) <= 1:
        return compare_plan(matched_by_vehicle[0] if matched_by_vehicle else {"fragments": [], "gaps": [], "observed_passages": []}, snapshot_store, profile=profile)
    merged = {"fragments": [], "gaps": [], "stops": [], "observed_passages": []}
    for m in matched_by_vehicle:
        merged["fragments"].extend(m.get("fragments", [])); merged["gaps"].extend(m.get("gaps", [])); merged["stops"].extend(m.get("stops", [])); merged["observed_passages"].extend(m.get("observed_passages", []))
    return compare_plan(merged, snapshot_store, profile=profile)
