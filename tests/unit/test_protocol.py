import pytest

from shiftplan.analytics.protocol import ConflictError, ProtocolStore


def event(eid="e-1"):
    return {
        "event_id": eid,
        "analysis_id": "a-1",
        "vehicle_id": "П-01",
        "type": "route_deviation",
        "interval": {"start_utc": "2026-11-23T01:00:00Z", "end_utc": "2026-11-23T01:10:00Z"},
        "plan": {"plan_version_id": "pv-1"},
        "gps": {"fragment_ids": ["g-1"]},
        "consequence": "12 min delay",
        "confidence": 0.9,
        "reason": "unknown",
        "source": "gps",
        "review": {"status": "open"},
    }


def test_protocol_version_review_close_and_exports(tmp_path):
    s = ProtocolStore(tmp_path / "p.sqlite")
    p = s.create("zone/2026-11-23", snapshot={"plan_version_id": "pv-1"}, events=[event()])
    assert p["version"] == 1 and p["status"] == "open"
    reviewed = s.review(
        "e-1",
        protocol_version=1,
        status="confirmed",
        reason="closure",
        source="dispatcher",
        comment="подтверждено",
        author="op",
    )
    assert reviewed["reason"] == "closure" and reviewed["review"]["status"] == "confirmed"
    closed = s.close_protocol(p["protocol_id"], version=1, author="op")
    assert closed["status"] == "closed" and closed["closed_at"]
    assert "closure" in s.export_json(p["protocol_id"])
    assert "event_id" in s.export_events_csv(p["protocol_id"])
    s.close()


def test_stale_protocol_version_rejected(tmp_path):
    s = ProtocolStore(tmp_path / "p.sqlite")
    p = s.create("zone/day", events=[event()])
    with pytest.raises(ConflictError):
        s.review("e-1", protocol_version=2, status="confirmed")
    s.review("e-1", protocol_version=1, status="confirmed")
    with pytest.raises(ConflictError):
        s.close_protocol(p["protocol_id"], version=2)


def test_analysis_survives_store_restart(tmp_path):
    path = tmp_path / "p.sqlite"
    first = ProtocolStore(path)
    first.save_analysis(
        "zone/day", {"shift_id": "zone/day", "events": [{"gps": {"coordinates": [158.6, 53.0]}}]}
    )
    first.close()
    second = ProtocolStore(path)
    assert second.get_analysis("zone/day")["events"][0]["gps"]["coordinates"] == [158.6, 53.0]
    assert second.analysis_shifts() == ["zone/day"]
