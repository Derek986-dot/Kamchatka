"""Versioned operator protocol storage and the dashboard JSON contract.

The module deliberately uses only the standard library so the pilot can run
from a checkout without a web framework.  ``ProtocolStore`` provides the
same optimistic-concurrency semantics used by the HTTP adapter.
"""
import csv
import io
import json
import sqlite3
import uuid
from datetime import datetime, timezone

REASONS = ("closure", "dispatcher_change", "traffic", "equipment_fault",
           "loading_queue", "gps_gap", "other", "unknown")


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def event_contract(event):
    """Normalize an event for the frontend and product API consumers."""
    review = event.get("review") or {}
    # compare.py (the matcher adapter) uses the compact plan_step_ids and
    # gps_fragment_ids fields; retain those values while exposing the richer
    # nested objects expected by the dashboard.
    plan = event.get("plan") or {"step_ids": list(event.get("plan_step_ids", []))}
    gps = event.get("gps") or {"fragment_ids": list(event.get("gps_fragment_ids", [])),
                                "point_refs": list(event.get("point_refs", []))}
    required = ("event_id", "analysis_id", "vehicle_id", "type",
                "interval", "plan", "gps", "consequence", "confidence",
                "reason", "source", "review")
    out = {key: event.get(key) for key in required}
    out["event_id"] = out["event_id"] or "event-" + uuid.uuid4().hex
    out["analysis_id"] = out["analysis_id"] or event.get("calculation_id")
    out["plan"] = plan
    out["gps"] = gps
    out["reason"] = out["reason"] if out["reason"] in REASONS else "unknown"
    out["related_step_ids"] = list(event.get("related_step_ids", event.get("plan_step_ids", [])))
    out["gps_fragment_ids"] = list(event.get("gps_fragment_ids", gps.get("fragment_ids", [])))
    out["review"] = {"status": review.get("status", review.get("state", "open")),
                      "author": review.get("author"), "comment": review.get("comment"),
                      "source": review.get("source")}
    return out


SCHEMA = """
CREATE TABLE IF NOT EXISTS protocols (
 protocol_id TEXT PRIMARY KEY, shift_id TEXT NOT NULL, version INTEGER NOT NULL,
 status TEXT NOT NULL, snapshot_json TEXT NOT NULL, analysis_id TEXT,
 summary_json TEXT NOT NULL, created_at TEXT NOT NULL, closed_at TEXT,
 author TEXT, UNIQUE(shift_id, version));
CREATE TABLE IF NOT EXISTS protocol_events (
 event_id TEXT PRIMARY KEY, protocol_id TEXT NOT NULL REFERENCES protocols,
 event_json TEXT NOT NULL, review_version INTEGER NOT NULL DEFAULT 0,
 updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS analyses (
 shift_id TEXT PRIMARY KEY, analysis_json TEXT NOT NULL, updated_at TEXT NOT NULL);
"""


class ConflictError(RuntimeError):
    """The supplied protocol or review version is stale."""


class ProtocolStore:
    def __init__(self, db):
        self.db = (sqlite3.connect(str(db), check_same_thread=False)
                   if not isinstance(db, sqlite3.Connection) else db)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def save_analysis(self, shift_id, analysis):
        self.db.execute("INSERT INTO analyses(shift_id,analysis_json,updated_at) VALUES(?,?,?) ON CONFLICT(shift_id) DO UPDATE SET analysis_json=excluded.analysis_json, updated_at=excluded.updated_at", (shift_id, _json(analysis), utc_now()))
        self.db.commit()

    def get_analysis(self, shift_id):
        row = self.db.execute("SELECT analysis_json FROM analyses WHERE shift_id=?", (shift_id,)).fetchone()
        return json.loads(row["analysis_json"]) if row else None

    def analysis_shifts(self):
        return [r["shift_id"] for r in self.db.execute("SELECT shift_id FROM analyses ORDER BY shift_id")]

    def create(self, shift_id, *, snapshot=None, analysis_id=None, summary=None,
               events=(), author=None):
        prior = self.db.execute("SELECT COALESCE(MAX(version), 0) v FROM protocols WHERE shift_id=?", (shift_id,)).fetchone()["v"]
        version = prior + 1
        pid = f"protocol-{uuid.uuid4().hex}"
        now = utc_now()
        self.db.execute("INSERT INTO protocols VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (pid, shift_id, version, "open", _json(snapshot or {}),
                         analysis_id, _json(summary or {}), now, None, author))
        for raw in events:
            event = event_contract(raw)
            self.db.execute("INSERT INTO protocol_events VALUES(?,?,?,?,?)",
                            (event["event_id"], pid, _json(event), 0, now))
        self.db.commit()
        return self.get(pid)

    def get(self, protocol_id):
        row = self.db.execute("SELECT * FROM protocols WHERE protocol_id=?", (protocol_id,)).fetchone()
        if not row:
            return None
        events = [json.loads(r["event_json"]) for r in self.db.execute(
            "SELECT event_json FROM protocol_events WHERE protocol_id=? ORDER BY event_id", (protocol_id,))]
        return {"protocol_id": row["protocol_id"], "shift_id": row["shift_id"],
                "version": row["version"], "status": row["status"],
                "snapshot": json.loads(row["snapshot_json"]),
                "analysis_id": row["analysis_id"], "summary": json.loads(row["summary_json"]),
                "created_at": row["created_at"], "closed_at": row["closed_at"],
                "author": row["author"], "events": events}

    def history(self, shift_id):
        """Return immutable protocol versions, newest first."""
        return [self.get(r["protocol_id"]) for r in self.db.execute(
            "SELECT protocol_id FROM protocols WHERE shift_id=? ORDER BY version DESC",
            (shift_id,))]

    def get_version(self, shift_id, version):
        row = self.db.execute(
            "SELECT protocol_id FROM protocols WHERE shift_id=? AND version=?",
            (shift_id, int(version))).fetchone()
        return self.get(row["protocol_id"]) if row else None

    def review(self, event_id, *, protocol_version, status, reason="unknown",
               source=None, comment=None, author=None):
        row = self.db.execute("SELECT e.*, p.version FROM protocol_events e JOIN protocols p ON p.protocol_id=e.protocol_id WHERE e.event_id=?", (event_id,)).fetchone()
        if not row or row["version"] != protocol_version:
            raise ConflictError("protocol version is stale or event is missing")
        if status not in ("confirmed", "rejected", "open"):
            raise ValueError("status must be confirmed, rejected, or open")
        if reason not in REASONS:
            raise ValueError("unknown reason code")
        event = json.loads(row["event_json"])
        event["reason"] = reason
        event["review"] = {"status": status, "source": source,
                            "comment": comment, "author": author,
                            "updated_at": utc_now()}
        now = utc_now()
        changed = self.db.execute("UPDATE protocol_events SET event_json=?, review_version=review_version+1, updated_at=? WHERE event_id=? AND review_version=?", (_json(event), now, event_id, row["review_version"])).rowcount
        if not changed:
            raise ConflictError("event was changed by another operator")
        self.db.commit()
        return event

    def close_protocol(self, protocol_id, *, version, author=None):
        changed = self.db.execute("UPDATE protocols SET status='closed', closed_at=?, author=COALESCE(?, author) WHERE protocol_id=? AND version=? AND status!='closed'", (utc_now(), author, protocol_id, version)).rowcount
        if not changed:
            raise ConflictError("protocol version is stale or already closed")
        self.db.commit()
        return self.get(protocol_id)

    def export_json(self, protocol_id):
        return _json(self.get(protocol_id))

    def export_events_csv(self, protocol_id):
        protocol = self.get(protocol_id)
        out = io.StringIO()
        fields = ("event_id", "analysis_id", "vehicle_id", "type", "start_utc",
                  "end_utc", "consequence", "confidence", "reason", "source",
                  "review_status", "review_comment")
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        for event in protocol["events"]:
            interval = event.get("interval") or {}
            review = event.get("review") or {}
            writer.writerow({"event_id": event.get("event_id"), "analysis_id": event.get("analysis_id"),
                             "vehicle_id": event.get("vehicle_id"), "type": event.get("type"),
                             "start_utc": interval.get("start_utc"), "end_utc": interval.get("end_utc"),
                             "consequence": event.get("consequence"), "confidence": event.get("confidence"),
                             "reason": event.get("reason"), "source": event.get("source"),
                             "review_status": review.get("status"), "review_comment": review.get("comment")})
        return out.getvalue()
