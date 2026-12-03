"""Compare graph-matched observations with the plan snapshot."""

from datetime import datetime, timezone


def _dt(v):
    if v is None:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _abs_seconds(a, b):
    """Absolute seconds between two timestamps; ``inf`` if either is unparseable."""
    if a is None or b is None:
        return float("inf")
    return abs((a - b).total_seconds())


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


def _work_steps(version):
    return [s for s in (version or {}).get("steps", []) if s.get("type") == "work"]


def _edge_length(edge_by_id, edge_id):
    edge = edge_by_id.get(edge_id) or {}
    return float(edge.get("length_m") or 0.0)


def _task_key(step):
    return step.get("task_id") or f"{step.get('edge_ids', ['?'])[0]}-{step.get('pass')}"


def _nearest_planned_step(active_steps, passage, window_s=1800):
    """Ближайший по времени рабочий шаг машины (для deviation).

    Учитываем только ``type == "work"`` и, при наличии, ту же машину. Шаг
    считается связанным, если разница со входом проезда не больше ``window_s``.
    """
    entry = _dt(passage.get("entry_utc"))
    if entry is None:
        return None
    vehicle = passage.get("vehicle_id")
    candidates = [
        s
        for s in active_steps
        if s.get("type") == "work"
        and s.get("start_utc")
        and (not vehicle or s.get("vehicle_id") == vehicle)
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda s: _abs_seconds(entry, _dt(s["start_utc"])))
    nearest = candidates[0]
    start = _dt(nearest["start_utc"])
    if start is not None and abs((entry - start).total_seconds()) <= window_s:
        return nearest
    return None


def compare_plan(matched, snapshot_store, *, profile=None):
    """Build stable event JSON from matcher output and an immutable snapshot.

    A passage can satisfy only one work assignment. Low-confidence/ambiguous
    passages never produce a false missing-pass event. Besides events the
    result carries a coverage block per (edge, pass) for the operator.
    """
    profile = profile or {}
    passages = list(matched.get("observed_passages", []))
    versions = snapshot_store.get("versions", [])
    if not versions:
        raise ValueError("snapshot has no versions")
    edge_by_id = {e["id"]: e for e in (snapshot_store.get("graph") or {}).get("edges", [])}
    latest = _active_version(snapshot_store)
    latest_id = latest.get("plan_version_id")
    latest_steps = _work_steps(latest)
    # Keep version identity per observation: a later reissue must not rewrite
    # the assignment that was effective when an earlier passage occurred.
    # Assignment identity is (plan_version_id, step_id): ordinal step IDs are
    # reused across reissues, so a bare step_id may belong to another edge in
    # a later version (F-11 / ALG-07).
    used = set()
    events = []
    observed = []
    extra_latest = 0
    extra_km = 0.0
    for stop in matched.get("stops", []):
        events.append(
            {
                "event_id": "E-STOP-" + str(stop.get("fragment_id")),
                "type": "stop",
                "confidence": 1.0,
                "interval": {"start_utc": stop.get("start_utc"), "end_utc": stop.get("end_utc")},
                "vehicle_id": stop.get("vehicle_id"),
                "plan_step_ids": [],
                "gps_fragment_ids": [stop.get("fragment_id")],
                "point_refs": stop.get("point_refs", []),
                "consequence": {"duration_s": stop.get("duration_s")},
                "source": "gps_match",
                "review": {"state": "open", "reason": None},
            }
        )
    for p in passages:
        observed.append(dict(p))
        if not p.get("entry_utc") or not p.get("edge_id"):
            continue  # наблюдение без времени/ребра сравнивать не с чем
        active = _active_version(snapshot_store, p.get("entry_utc"))
        active_id = active.get("plan_version_id")
        active_steps = (active or {}).get("steps", [])
        # Resolve against the actual active version steps. Reissued plans may
        # reuse ordinal step IDs, so filtering a cross-version index is unsafe.
        candidates = [
            s
            for s in active_steps
            if s.get("type") == "work"
            and p.get("edge_id") in s.get("edge_ids", [])
            and (active_id, s["step_id"]) not in used
            and s.get("start_utc")
            and (not p.get("vehicle_id") or s.get("vehicle_id") == p.get("vehicle_id"))
        ]
        eligible = p.get("confidence", 0) >= float(
            profile.get("min_confidence", 0.55)
        ) and not p.get("ambiguous")
        if candidates and eligible:
            # nearest planned time, while respecting direction and active version.
            pe = _dt(p["entry_utc"])
            if pe is None:
                continue
            candidates.sort(key=lambda s: _abs_seconds(pe, _dt(s["start_utc"])))
            s = candidates[0]
            used.add((active_id, s["step_id"]))
            start = _dt(s["start_utc"])
            delay = (pe - (start or pe)).total_seconds()
            if delay >= float(profile.get("late_s", 180)):
                events.append(_event("late", p, s, consequence={"delay_s": delay}))
        elif eligible:
            planned_transit = any(
                p.get("edge_id") in s.get("edge_ids", []) and s.get("type") == "travel"
                for s in active_steps
            )
            if planned_transit:
                continue
            active_work_edges = {
                eid
                for s in active_steps
                if s.get("type") == "work"
                for eid in s.get("edge_ids", [])
            }
            if p.get("edge_id") in active_work_edges:
                # Повторный проезд по ребру, чьи назначения уже закрыты.
                used_step = next(
                    (
                        s
                        for s in active_steps
                        if s.get("type") == "work"
                        and p.get("edge_id") in s.get("edge_ids", [])
                        and (active_id, s.get("step_id")) in used
                        and (not p.get("vehicle_id") or s.get("vehicle_id") == p.get("vehicle_id"))
                    ),
                    None,
                )
                planned_edge_id = (used_step.get("edge_ids") or [None])[0] if used_step else None
                events.append(
                    _event(
                        "extra_pass",
                        p,
                        None,
                        consequence={
                            "edge_id": p.get("edge_id"),
                            "planned_edge_id": planned_edge_id,
                            "reason": "assignment_already_used",
                        },
                    )
                )
                if active_id == latest_id:
                    extra_latest += 1
                    extra_km += _edge_length(edge_by_id, p.get("edge_id"))
            else:
                planned = _nearest_planned_step(active_steps, p)
                planned_edge_id = (planned.get("edge_ids") or [None])[0] if planned else None
                events.append(
                    _event(
                        "deviation",
                        p,
                        None,
                        consequence={
                            "edge_id": p.get("edge_id"),
                            "planned_edge_id": planned_edge_id,
                            "planned_step_id": planned.get("step_id") if planned else None,
                            "reason": "route_deviation",
                        },
                    )
                )
    # Missing is only safe when all fragments covering the planned interval
    # are present.
    completeness = _completeness(matched, profile)
    reliable_missing = completeness >= float(
        profile.get("missing_completeness", 0.8)
    ) and not matched.get("gaps")
    missing_steps = [s for s in latest_steps if (latest_id, s["step_id"]) not in used]
    if reliable_missing:
        for s in missing_steps:
            events.append(
                _event("missing_pass", None, s, consequence={"reason": "no_observed_passage"})
            )
    elif latest_steps:
        events.append(
            {
                "event_id": "E-INSUFFICIENT-001",
                "type": "insufficient_data",
                "confidence": round(completeness, 4),
                "interval": {"start_utc": None, "end_utc": None},
                "gps_fragment_ids": [f.get("fragment_id") for f in matched.get("fragments", [])],
            }
        )
    planned_km = sum(_edge_length(edge_by_id, s.get("edge_ids", [""])[0]) for s in latest_steps)
    covered_km = sum(
        _edge_length(edge_by_id, s.get("edge_ids", [""])[0])
        for s in latest_steps
        if (latest_id, s["step_id"]) in used
    )
    coverage = {
        "plan_version_id": latest_id,
        "reliable": reliable_missing,
        "planned_passes": len(latest_steps),
        "covered_passes": len(latest_steps) - len(missing_steps),
        "missing_passes": len(missing_steps),
        "extra_passages": extra_latest,
        "planned_km": round(planned_km, 3),
        "covered_km": round(covered_km, 3),
        "missing_km": round(max(0.0, planned_km - covered_km), 3),
        "extra_km": round(extra_km, 3),
        "missing_task_ids": sorted(_task_key(s) for s in missing_steps),
    }
    for i, event in enumerate(events, 1):
        event["event_id"] = f"E-{i:04d}-{event.get('type')}"  # unique within merged analysis
    return {
        "schema_version": "shiftplan-analysis/1",
        "plan_version_ids": [v.get("plan_version_id") for v in versions],
        "observed_passages": observed,
        "events": events,
        "coverage": coverage,
        "metrics": {
            "assigned_passes": len(used),
            "planned_passes": len(latest_steps),
            "covered_passes": coverage["covered_passes"],
            "missing_passes": coverage["missing_passes"],
            "extra_passages": coverage["extra_passages"],
            "gps_completeness": completeness,
            "unknown_passes": coverage["missing_passes"],
        },
    }


def _completeness(matched, profile):
    total = sum(f.get("point_count", 0) for f in matched.get("fragments", []))
    gaps = sum(1 for _ in matched.get("gaps", []))
    if not total:
        return 0.0
    return max(0.0, min(1.0, 1.0 - gaps / max(1.0, total + gaps)))


def _event(kind, passage, step, consequence):
    seed = (passage or {}).get("edge_id") or (step or {}).get("step_id") or kind
    event = {
        "event_id": f"E-{kind.upper()}-{seed}",
        "type": kind,
        "confidence": (passage or {}).get("confidence", 1.0),
        "interval": {
            "start_utc": (passage or {}).get("entry_utc") or (step or {}).get("start_utc"),
            "end_utc": (passage or {}).get("exit_utc") or (step or {}).get("end_utc"),
        },
        "vehicle_id": (passage or {}).get("vehicle_id") or (step or {}).get("vehicle_id"),
        "plan_step_ids": [step["step_id"]] if step else [],
        "gps_fragment_ids": [(passage or {}).get("fragment_id")] if passage else [],
        "point_refs": (passage or {}).get("point_refs", []),
        "consequence": consequence,
        "source": "gps_match",
        "review": {"state": "open", "reason": None},
    }
    return event


def analyze_shift(points, snapshot_store, *, vehicle_id=None, profile=None):
    from .match import match_track

    graph = snapshot_store["graph"]
    pts = [p for p in points if vehicle_id is None or p.get("vehicle_id") == vehicle_id]
    # Fragment and match each vehicle independently; a gap on one tracker
    # must not bridge onto another vehicle's route.
    vehicles = sorted({p.get("vehicle_id") for p in pts})
    matched_by_vehicle = [
        match_track([p for p in pts if p.get("vehicle_id") == vid], graph, profile=profile)
        for vid in vehicles
    ]
    if len(matched_by_vehicle) <= 1:
        return compare_plan(
            matched_by_vehicle[0]
            if matched_by_vehicle
            else {"fragments": [], "gaps": [], "observed_passages": []},
            snapshot_store,
            profile=profile,
        )
    merged = {"fragments": [], "gaps": [], "stops": [], "observed_passages": []}
    for m in matched_by_vehicle:
        merged["fragments"].extend(m.get("fragments", []))
        merged["gaps"].extend(m.get("gaps", []))
        merged["stops"].extend(m.get("stops", []))
        merged["observed_passages"].extend(m.get("observed_passages", []))
    return compare_plan(merged, snapshot_store, profile=profile)
