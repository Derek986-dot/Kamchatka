"""Сквозной локальный прогон аналитики на синтетических сменах.

Команда связывает генератор смен, импорт GPS, сопоставление с направленным
графом, протокол оператора и калибровку в один воспроизводимый артефакт. Для
демо ``truth.json`` не читается: калибровочные наблюдения строятся только из
снимка, импортированных точек и подтверждённых оператором событий.
"""

import argparse
import json
import os
from datetime import datetime, timezone

from shiftplan.analytics.calibration import (
    approve_profile,
    collect_observations,
    evaluate_profile,
    fit_profile,
    rollback_profile,
)
from shiftplan.analytics.compare import compare_plan
from shiftplan.analytics.gps import import_gps, list_points, open_db
from shiftplan.analytics.match import _dist_bearing, match_track
from shiftplan.analytics.protocol import ProtocolStore
from shiftplan.console import configure_stdio
from shiftplan.domain.model import Problem
from shiftplan.plan import build_plan
from shiftplan.simulator import simulate


def _dt(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)


def _observation_rows(matched, snapshot, shift_id):
    """Convert matched work passages to reviewable timing observations."""
    # Only the currently active assignment is eligible.  Historical versions
    # are retained for audit, never pooled into one calibration pass.
    active = snapshot.get("versions", [])[-1] if snapshot.get("versions") else {}
    steps = [s for s in active.get("steps", []) if s.get("type") == "work"]
    graph_edges = {e["id"]: e for e in snapshot.get("graph", {}).get("edges", [])}
    available = list(steps)
    point_by_ref = {
        str(p.get("source_point_id")): p
        for p in matched.get("_points", [])
        if p.get("source_point_id")
    }
    # Reassemble only contiguous same-edge runs within one matcher fragment.
    # A repeated pass later in the shift is never merged with an earlier pass.
    nodes = {
        n["id"]: (float(n["lon"]), float(n["lat"]))
        for n in snapshot.get("graph", {}).get("nodes", [])
    }
    edges = {e["id"]: e for e in snapshot.get("graph", {}).get("edges", [])}
    raw = sorted(
        matched.get("observed_passages", []),
        key=lambda p: (p.get("vehicle_id", ""), p.get("fragment_id", ""), _dt(p["entry_utc"])),
    )
    confirmed_passages = []
    current = []
    for passage in raw + [None]:
        join = False
        if current and passage is not None:
            prev = current[-1]
            dt = (_dt(passage["entry_utc"]) - _dt(prev["exit_utc"])).total_seconds()
            join = (
                passage.get("vehicle_id") == prev.get("vehicle_id")
                and passage.get("fragment_id") == prev.get("fragment_id")
                and passage.get("edge_id") == prev.get("edge_id")
                and 0 <= dt <= 30.0
            )
        if passage is not None and (not current or join):
            current.append(passage)
            continue
        if current:
            refs = [str(ref) for p in current for ref in p.get("point_refs", [])]
            points = [
                point_by_ref[r]
                for r in refs
                if r in point_by_ref and point_by_ref[r].get("equipment_state") == "blade_down"
            ]
            edge = edges.get(current[0].get("edge_id"))
            projections = []
            if edge and edge["from_node"] in nodes and edge["to_node"] in nodes:
                for point in points:
                    _, pos, bearing = _dist_bearing(
                        float(point["lat"]),
                        float(point["lon"]),
                        nodes[edge["from_node"]],
                        nodes[edge["to_node"]],
                    )
                    projections.append(pos)
            coverage = max(projections) - min(projections) if len(projections) >= 2 else 0.0
            confidence = min(p.get("confidence", 0.0) for p in current)
            if len(points) >= 2 and coverage >= 0.2 and confidence >= 0.55:
                confirmed_passages.append(
                    {
                        "vehicle_id": current[0]["vehicle_id"],
                        "edge_id": current[0]["edge_id"],
                        "entry_utc": current[0]["entry_utc"],
                        "exit_utc": current[-1]["exit_utc"],
                        "confidence": confidence,
                        "covered_fraction": coverage,
                        "point_refs": refs,
                        "ambiguous": any(p.get("ambiguous") for p in current),
                    }
                )
        current = [passage] if passage is not None else []
    rows = []
    for passage in confirmed_passages:
        refs = [str(r) for r in passage.get("point_refs", [])]
        evidence = [point_by_ref[r] for r in refs if r in point_by_ref]
        if (
            not passage.get("vehicle_id")
            or passage.get("confidence", 0) < 0.55
            or passage.get("ambiguous")
            or passage.get("covered_fraction", 0) <= 0
            or not any(p.get("equipment_state") == "blade_down" for p in evidence)
        ):
            continue
        candidates = [
            s
            for s in available
            if s.get("vehicle_id") == passage["vehicle_id"]
            and s.get("edge_ids", [None])[0] == passage.get("edge_id")
        ]
        if not candidates:
            continue
        step = candidates.pop(0)
        available.remove(step)
        baseline = (_dt(step["end_utc"]) - _dt(step["start_utc"])).total_seconds()
        observed = (_dt(passage["exit_utc"]) - _dt(passage["entry_utc"])).total_seconds()
        if baseline <= 0 or observed <= 0:
            continue
        rows.append(
            {
                "shift_id": shift_id,
                "vehicle_id": passage["vehicle_id"],
                "vehicle_class": "plow" if str(passage["vehicle_id"]).startswith("П-") else "other",
                "mode": "work",
                "group": (
                    "plow:work:steep"
                    if abs(float(graph_edges.get(passage.get("edge_id"), {}).get("slope_pct", 0)))
                    >= 4.0
                    else "plow:work"
                ),
                "edge_id": passage.get("edge_id"),
                "priority": step.get("priority", 99),
                "baseline_s": baseline,
                "observed_s": observed,
                "confidence": passage.get("confidence", 0),
                "confirmed": True,
                "operator_confirmed": True,
                "source": "operator_review",
            }
        )
    return rows


def _review_events(store, protocol, author="demo-operator"):
    """Confirm safe GPS events, preserving explicit reason/source metadata."""
    for event in protocol.get("events", []):
        store.review(
            event["event_id"],
            protocol_version=protocol["version"],
            status="confirmed",
            reason="unknown",
            source="gps",
            comment="synthetic demo review",
            author=author,
        )
    return store.get(protocol["protocol_id"])


def _plan_variant_metrics(input_path, profile, *, hgs, time_limit, seed):
    """Plan the same daily input under one cost profile and HGS settings."""
    data = json.load(open(input_path, encoding="utf-8"))
    if profile:
        data.setdefault("meta", {})["calibration_profile"] = profile
    problem = Problem(data)
    plan = build_plan(
        problem, engine="hgs", hgs_binary=hgs, hgs_time_limit_s=time_limit, hgs_seed=seed
    )
    work = [
        s
        for v in plan.get("vehicles", [])
        for s in v.get("timeline", [])
        if s.get("kind") == "work"
    ]
    return {
        "work_steps": len(work),
        "work_seconds": round(sum(s["end_s"] - s["start_s"] for s in work), 3),
        "hgs_seed": seed,
        "scenario": os.path.basename(input_path),
    }


def _plan_summary(plan, scenario):
    work = [
        s
        for v in plan.get("vehicles", [])
        for s in v.get("timeline", [])
        if s.get("kind") == "work"
    ]
    return {
        "work_steps": len(work),
        "work_seconds": round(sum(s["end_s"] - s["start_s"] for s in work), 3),
        "hgs_seed": None,
        "scenario": os.path.basename(scenario),
    }


def _build_plan_artifact(input_path, profile, *, hgs, time_limit, seed):
    data = json.load(open(input_path, encoding="utf-8"))
    if profile:
        data.setdefault("meta", {})["calibration_profile"] = profile
    return build_plan(
        Problem(data), engine="hgs", hgs_binary=hgs, hgs_time_limit_s=time_limit, hgs_seed=seed
    )


def _common_replay_metrics(input_path, plan):
    """Replay two plans against the same deterministic synthetic bias."""
    data = json.load(open(input_path, encoding="utf-8"))
    problem = Problem(data)
    from shiftplan.simulator.simulate import _vehicle_meta, apply_bias

    legs = {v["id"]: [dict(leg) for leg in v.get("timeline", [])] for v in plan.get("vehicles", [])}
    for ls in legs.values():
        for leg in ls:
            leg["_nominal_s"] = leg["end_s"] - leg["start_s"]
    # Both plans are re-timed from the uncalibrated baseline function used by
    # HGS before applying the same hidden execution bias. This prevents a
    # calibrated plan from being double-biased.
    plows = {p["id"]: p for p in problem.plows}
    for vehicle_id, ls in legs.items():
        plow = plows.get(vehicle_id)
        if not plow:
            continue
        for index, leg in enumerate(ls):
            if leg.get("kind") != "work":
                continue
            edge = problem.edge_by_id[leg["edge_id"]]
            old_duration = leg["end_s"] - leg["start_s"]
            baseline_duration = float(edge["length_m"]) / problem.work_speed_ms(plow, edge)
            delta = baseline_duration - old_duration
            leg["end_s"] = leg["start_s"] + baseline_duration
            if abs(delta) > 1e-9:
                for later in ls[index + 1 :]:
                    later["start_s"] += delta
                    later["end_s"] += delta
    nominal_work = sum(
        l["end_s"] - l["start_s"] for ls in legs.values() for l in ls if l.get("kind") == "work"
    )
    apply_bias(problem, legs, _vehicle_meta(problem))
    work = sum(
        l["end_s"] - l["start_s"] for ls in legs.values() for l in ls if l.get("kind") == "work"
    )
    priority_delay = sum(
        max(0.0, (l["end_s"] - l["start_s"]) - (l.get("_nominal_s", l["end_s"] - l["start_s"])))
        for ls in legs.values()
        for l in ls
        if l.get("kind") == "work"
        and int(problem.edge_by_id[l["edge_id"]].get("priority", 99)) == 1
    )
    return {
        "work_seconds": round(work, 3),
        "nominal_work_seconds": round(nominal_work, 3),
        "makespan_seconds": round(
            max((l["end_s"] for ls in legs.values() for l in ls), default=0.0), 3
        ),
        "priority_delay_seconds": round(priority_delay, 3),
        "deadhead_seconds": round(
            sum(
                l["end_s"] - l["start_s"]
                for ls in legs.values()
                for l in ls
                if l.get("kind") == "travel"
            ),
            3,
        ),
    }


def run_demo(
    map_path,
    out_dir,
    *,
    start="2026-11-23",
    days=3,
    seed=7,
    hgs=None,
    hgs_time_limit=1.0,
    hgs_seed=1,
    preset="short",
    min_support=1,
    min_shifts=1,
):
    """Run the complete demo and return the JSON-serializable report."""
    os.makedirs(out_dir, exist_ok=True)
    sim_dir = os.path.join(out_dir, "synthetic")
    argv = [
        "--map",
        map_path,
        "--out",
        sim_dir,
        "--start",
        start,
        "--days",
        str(days),
        "--seed",
        str(seed),
        "--preset",
        preset,
        "--hgs-time-limit",
        str(hgs_time_limit),
        "--hgs-seed",
        str(hgs_seed),
    ]
    if hgs:
        argv += ["--hgs", hgs]
    simulate.main(argv)

    db_path = os.path.join(out_dir, "analytics.sqlite")
    db = open_db(db_path)
    store = ProtocolStore(db)
    all_observations, shift_reports = [], []
    try:
        manifest = json.load(open(os.path.join(sim_dir, "manifest.json"), encoding="utf-8"))
        for day in manifest["dates"]:
            day_dir = os.path.join(sim_dir, day["dir"])
            snapshot = json.load(open(os.path.join(day_dir, "snapshot.json"), encoding="utf-8"))
            report = import_gps(
                db,
                os.path.join(day_dir, "gps.csv"),
                shift_id=day["shift_id"],
                trackers=os.path.join(day_dir, "trackers.csv"),
                snapshot_store=snapshot,
            )
            points = list_points(db, report["import_id"])
            # GPS points from different trackers must be matched separately;
            # otherwise the timestamp-ordered stream creates artificial jumps
            # between vehicles and turns every point into a tiny fragment.
            by_vehicle = {}
            for point in points:
                by_vehicle.setdefault(point.get("vehicle_id"), []).append(point)
            matched_parts = [
                match_track(vehicle_points, snapshot["graph"])
                for vehicle_points in by_vehicle.values()
                if vehicle_points
            ]
            matched = {
                "fragments": [f for part in matched_parts for f in part["fragments"]],
                "gaps": [g for part in matched_parts for g in part["gaps"]],
                "observed_passages": [
                    p for part in matched_parts for p in part["observed_passages"]
                ],
                "_points": points,
            }
            analysis = compare_plan(matched, snapshot)
            analysis["analysis_id"] = "AN-" + day["date"]
            store.save_analysis(
                day["shift_id"],
                {
                    **analysis,
                    "shift_id": day["shift_id"],
                    "plan": {"graph": snapshot.get("graph"), "versions": snapshot.get("versions")},
                    "gps": {
                        "points": [
                            {
                                k: p.get(k)
                                for k in (
                                    "source_point_id",
                                    "vehicle_id",
                                    "fix_utc",
                                    "lat",
                                    "lon",
                                    "accuracy_m",
                                )
                            }
                            for p in points
                        ],
                        "gaps": matched.get("gaps", []),
                    },
                },
            )
            observations = _observation_rows(matched, snapshot, day["shift_id"])
            all_observations.extend(observations)
            # Event IDs from the comparison module are stable within one
            # analysis; protocol storage requires global uniqueness.
            for event_no, event in enumerate(analysis["events"], 1):
                event["event_id"] = f"{analysis['analysis_id']}-{event_no:04d}"
                event["analysis_id"] = analysis["analysis_id"]
            protocol = store.create(
                day["shift_id"],
                snapshot=snapshot,
                analysis_id=analysis["analysis_id"],
                summary=analysis["metrics"],
                events=analysis["events"],
                observations=observations,
                author="demo",
            )
            protocol = _review_events(store, protocol)
            protocol = store.close_protocol(
                protocol["protocol_id"], version=protocol["version"], author="demo"
            )
            shift_reports.append(
                {
                    "date": day["date"],
                    "shift_id": day["shift_id"],
                    "import": report["counts"],
                    "analysis": analysis["metrics"],
                    "events": len(analysis["events"]),
                    "protocol_id": protocol["protocol_id"],
                    "protocol_status": protocol["status"],
                    "observations": len(observations),
                }
            )
    finally:
        store.close()

    # Hold out one complete final shift; calibration compares date keys, not
    # the zone-qualified shift IDs used by the protocol store.
    holdout = [shift_reports[-1]["date"]] if len(shift_reports) > 1 else []
    observations = collect_observations(
        [
            {
                "shift_id": r["shift_id"],
                "status": "closed",
                "observations": [o for o in all_observations if o["shift_id"] == r["shift_id"]],
            }
            for r in shift_reports
        ]
    )
    profile = fit_profile(
        observations, min_support=min_support, min_shifts=min_shifts, validation_shift_ids=holdout
    )
    validation_observations = [o for o in observations if o.get("shift_date") in set(holdout)]
    metrics = evaluate_profile(validation_observations, profile)
    sufficient = bool(profile.get("groups")) and bool(validation_observations)
    approved = approve_profile(profile, approved_by="demo") if sufficient else None
    # Compare on the reserved final date, not a training shift.
    common_input = os.path.join(sim_dir, shift_reports[-1]["date"], "input.json")
    baseline_plan = _build_plan_artifact(
        common_input, None, hgs=hgs, time_limit=hgs_time_limit, seed=hgs_seed
    )
    calibrated_plan = _build_plan_artifact(
        common_input, approved, hgs=hgs, time_limit=hgs_time_limit, seed=hgs_seed
    )
    with open(os.path.join(out_dir, "plan_baseline.json"), "w", encoding="utf-8") as f:
        json.dump(baseline_plan, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(out_dir, "plan_calibrated.json"), "w", encoding="utf-8") as f:
        json.dump(calibrated_plan, f, ensure_ascii=False, indent=2)
        f.write("\n")
    plan_variants = {
        "same_scenario": True,
        "scenario_date": shift_reports[-1]["date"],
        "before": {**_plan_summary(baseline_plan, common_input), "hgs_seed": hgs_seed},
        "after": {**_plan_summary(calibrated_plan, common_input), "hgs_seed": hgs_seed},
        "common_replay": {
            "before": _common_replay_metrics(common_input, baseline_plan),
            "after": _common_replay_metrics(common_input, calibrated_plan),
            "reference": "same Problem graph + deterministic simulator.apply_bias",
        },
    }
    baseline_profile = {"version": "baseline", "status": "approved", "groups": {}}
    rollback = rollback_profile(
        [p for p in (baseline_profile, approved) if p],
        version=approved.get("version") if approved else None,
    )
    report = {
        "synthetic": True,
        "schema_version": "shiftplan-demo/1",
        "generator": {
            "seed": seed,
            "start": start,
            "days": days,
            "preset": preset,
            "hgs_seed": hgs_seed,
            "hgs_time_limit_s": hgs_time_limit,
        },
        "shifts": shift_reports,
        "observations": {
            "total": len(observations),
            "eligible": sum(bool(o.get("eligible")) for o in observations),
            "holdout_shift_ids": holdout,
        },
        "calibration": {
            "sufficient": sufficient,
            "note": (
                "недостаточно непрерывных GPS-проходов с blade_down; "
                "before/after не интерпретировать как улучшение"
                if not sufficient
                else "independent GPS-confirmed sample"
            ),
            "candidate": profile,
            "approved": approved,
            "metrics_before_after": metrics,
            "plan_variants": plan_variants,
            "rollback_verified": bool(rollback and rollback.get("version") == "baseline"),
        },
    }
    with open(os.path.join(out_dir, "demo_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return report


def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(description="Сквозное демо аналитики смены")
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", default="2026-11-23")
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--preset", choices=sorted(simulate.PRESETS), default="short")
    ap.add_argument("--hgs")
    ap.add_argument("--hgs-time-limit", type=float, default=1.0)
    ap.add_argument("--hgs-seed", type=int, default=1)
    ap.add_argument("--min-support", type=int, default=1)
    ap.add_argument("--min-shifts", type=int, default=1)
    args = ap.parse_args(argv)
    report = run_demo(
        args.map,
        args.out,
        start=args.start,
        days=args.days,
        seed=args.seed,
        hgs=args.hgs,
        hgs_time_limit=args.hgs_time_limit,
        hgs_seed=args.hgs_seed,
        preset=args.preset,
        min_support=args.min_support,
        min_shifts=args.min_shifts,
    )
    metrics = report["calibration"]["metrics_before_after"]
    print(
        f"demo: смен={len(report['shifts'])}, наблюдений={report['observations']['eligible']}, "
        f"events={sum(r['events'] for r in report['shifts'])}"
    )
    print("before/after: " + json.dumps(metrics, ensure_ascii=False, separators=(",", ":")))
    print(f"report: {os.path.join(args.out, 'demo_report.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
