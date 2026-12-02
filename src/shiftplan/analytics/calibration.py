"""Conservative, auditable calibration of plow work-time profiles."""

import hashlib
import json
import math
import re
import statistics
from datetime import datetime, timezone


def _shift_date(o):
    value = str(o.get("shift_date") or o.get("shift_id", "").rsplit("/", 1)[-1])
    m = re.search(r"(\d{4}-\d{2}-\d{2})$", value)
    return m.group(1) if m else value


def collect_observations(protocols, *, allow_general_travel=False):
    """Extract eligible observations from closed protocols.

    Work observations require explicit confirmation and equipment work mode;
    GPS-only records are never silently treated as confirmed work.
    """
    out = []
    for protocol in protocols:
        if protocol.get("status") not in (None, "closed", "approved"):
            continue
        for o in protocol.get("observations", protocol.get("calibration_observations", [])):
            base, observed = o.get("baseline_s"), o.get("observed_s")
            if (
                not base
                or not observed
                or base <= 0
                or observed <= 0
                or not math.isfinite(float(base))
                or not math.isfinite(float(observed))
            ):
                continue
            mode = o.get("mode") or o.get("equipment_state")
            confirmed = bool(o.get("confirmed") or o.get("operator_confirmed"))
            excluded = o.get("excluded_reason")
            if mode in ("work", "plowing", "plow"):
                eligible = confirmed and not excluded
            elif allow_general_travel and mode in ("travel", "moving"):
                eligible = not excluded and o.get("confidence", 0) >= 0.8
            else:
                eligible = False
            rec = dict(
                o,
                shift_date=_shift_date(
                    dict(o, shift_id=o.get("shift_id", protocol.get("shift_id", "")))
                ),
            )
            rec.update(
                {
                    "eligible": eligible,
                    "ratio": observed / base,
                    "excluded_reason": excluded
                    or (None if eligible else "unconfirmed_or_unknown_mode"),
                }
            )
            out.append(rec)
    return out


def fit_profile(
    observations,
    *,
    min_support=30,
    min_shifts=3,
    ratio_bounds=(0.5, 3.0),
    validation_shift_ids=None,
):
    """Fit medians using whole early shifts; report insufficient groups."""
    eligible = [o for o in observations if o.get("eligible")]
    dates = sorted({_shift_date(o) for o in eligible})
    validation = {_shift_date({"shift_id": x}) for x in (validation_shift_ids or [])}
    # Chronological holdout by whole shift is the safe default: late shifts
    # never influence the candidate fitted on earlier evidence.
    if not validation and len(dates) >= 2:
        validation = {dates[-1]}
    train = [o for o in eligible if not validation or _shift_date(o) not in validation]
    groups = {}
    for o in train:
        key = o.get("group") or f"{o.get('vehicle_class', 'plow')}:{o.get('mode', 'work')}"
        groups.setdefault(key, []).append(o)
    fitted, insufficient = {}, []
    lo, hi = ratio_bounds
    for key, rows in sorted(groups.items()):
        shifts = {_shift_date(r) for r in rows}
        if len(rows) < min_support or len(shifts) < min_shifts:
            insufficient.append({"group": key, "support": len(rows), "shifts": len(shifts)})
            continue
        ratio = max(lo, min(hi, statistics.median(r["ratio"] for r in rows)))
        fitted[key] = {
            "multiplier": ratio,
            "support": len(rows),
            "shifts": len(shifts),
            "priority_support": sum(1 for r in rows if int(r.get("priority", 99)) == 1),
        }
    profile = {
        "schema_version": "shiftplan-calibration/1",
        "status": "candidate",
        "groups": fitted,
        "baseline": "problem.work_speed_ms",
        "bounds": list(ratio_bounds),
        "training_shift_ids": sorted({_shift_date(o) for o in train}),
        "validation_shift_ids": sorted(validation),
        "insufficient_groups": insufficient,
    }
    profile["version"] = (
        "CP-"
        + hashlib.sha256(
            json.dumps(profile, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()[:12]
    )
    return profile


def evaluate_profile(observations, profile):
    """Evaluate baseline and calibrated absolute timing errors."""
    rows = [o for o in observations if o.get("eligible")]
    held_out = {_shift_date({"shift_id": x}) for x in profile.get("validation_shift_ids", [])}
    if held_out:
        rows = [o for o in rows if _shift_date(o) in held_out]
    errors = {"baseline": [], "calibrated": []}
    priorities = {"baseline": [], "calibrated": []}
    for o in rows:
        key = o.get("group") or f"{o.get('vehicle_class', 'plow')}:{o.get('mode', 'work')}"
        m = profile.get("groups", {}).get(key, {}).get("multiplier", 1.0)
        errors["baseline"].append(abs(o["observed_s"] - o["baseline_s"]))
        errors["calibrated"].append(abs(o["observed_s"] - o["baseline_s"] * m))
        if int(o.get("priority", 99)) == 1:
            priorities["baseline"].append(errors["baseline"][-1])
            priorities["calibrated"].append(errors["calibrated"][-1])

    def stats(a):
        return {
            "n": len(a),
            "median_abs_error_s": statistics.median(a) if a else None,
            "p90_abs_error_s": sorted(a)[max(0, math.ceil(0.9 * len(a)) - 1)] if a else None,
        }

    return {
        "baseline": stats(errors["baseline"]),
        "calibrated": stats(errors["calibrated"]),
        "priority_1": {
            "baseline": stats(priorities["baseline"]),
            "calibrated": stats(priorities["calibrated"]),
        },
    }


def approve_profile(profile, *, approved_by, approved_at_utc=None):
    result = json.loads(json.dumps(profile))
    result.update(
        {
            "status": "approved",
            "approved_by": approved_by,
            "approved_at_utc": approved_at_utc
            or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    )
    return result


def rollback_profile(history, version=None):
    """Return the previous approved profile, never mutate existing snapshots."""
    approved = [p for p in history if p.get("status") == "approved"]
    if version:
        approved = [p for p in approved if p.get("version") != version]
    return json.loads(json.dumps(approved[-1])) if approved else None
