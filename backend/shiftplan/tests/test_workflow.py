# -*- coding: utf-8 -*-
"""ALG-13/14/16/17: операторский цикл без GPS (на сохранённых наблюдениях)."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.analytics import workflow  # noqa: E402
from shiftplan.analytics.protocol import ProtocolStore  # noqa: E402
from shiftplan.model import load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "examples",
                                      "input.json"))
SHIFTS = ("zone/2026-11-21", "zone/2026-11-22", "zone/2026-11-23")


def observation(shift_id, ratio, *, group="plow:work", priority=2):
    return {
        "shift_id": shift_id, "vehicle_id": "П-01",
        "vehicle_class": "plow", "mode": "work", "group": group,
        "edge_id": "A1", "priority": priority, "baseline_s": 100.0,
        "observed_s": round(100.0 * ratio, 3), "confidence": 0.95,
        "confirmed": True, "operator_confirmed": True,
        "source": "operator_review",
    }


def event(event_id="E-0001-late", vehicle="П-01"):
    return {"event_id": event_id, "type": "late", "vehicle_id": vehicle,
            "confidence": 0.9, "interval": {"start_utc": "2026-11-21T01:00:00Z",
                                            "end_utc": "2026-11-21T01:01:00Z"},
            "consequence": {"delay_s": 65}}


def make_store(tmp_path):
    return ProtocolStore(str(tmp_path / "analytics.sqlite"))


def seed_shift(store, shift_id, ratio, *, observations=4, close=True):
    obs = [observation(shift_id, ratio)] * observations
    protocol = store.create(
        shift_id, events=[event(event_id="late-" + shift_id.rsplit("/", 1)[-1])],
        observations=obs, author="tester")
    if close:
        store.close_protocol(protocol["protocol_id"],
                             version=protocol["version"], author="tester")
    return protocol


def test_review_queue_and_close(tmp_path):
    store = make_store(tmp_path)
    seed_shift(store, SHIFTS[0], 1.2, close=False)
    queue = workflow.review_queue(store, SHIFTS[0])
    assert queue["protocol_status"] == "open"
    assert queue["review_counts"].get("open") == 1
    event_id = queue["open_events"][0]["event_id"]
    assert event_id == "late-2026-11-21"
    reviewed = store.review(event_id, protocol_version=1, status="confirmed",
                            reason="traffic", author="operator1",
                            comment="пробка")
    assert reviewed["review"]["status"] == "confirmed"
    closed = workflow.close_shift(store, SHIFTS[0], author="operator1")
    assert closed["status"] == "closed"
    assert workflow.review_queue(store, SHIFTS[0])["protocol_status"] == "closed"
    assert len(store.observations(SHIFTS[0])) == 4


def test_candidate_requires_closed_protocols(tmp_path):
    store = make_store(tmp_path)
    seed_shift(store, SHIFTS[0], 1.2, close=False)
    with pytest.raises(workflow.WorkflowError, match="закрыт"):
        workflow.build_candidate(store, min_support=1, min_shifts=1)
    workflow.close_shift(store, SHIFTS[0], author="op")
    one_shift = workflow.build_candidate(store, min_support=1, min_shifts=1,
                                         author="analyst")
    assert one_shift["status"] == "candidate"
    assert one_shift["metrics"]["sufficient"] is False  # нужен holdout
    assert one_shift["metrics"]["eligible_observations"] == 4
    seed_shift(store, SHIFTS[1], 1.3)
    profile = workflow.build_candidate(store, min_support=1, min_shifts=1,
                                       author="analyst")
    assert profile["status"] == "candidate"
    assert profile["metrics"]["sufficient"] is True
    assert profile["metrics"]["eligible_observations"] == 8


def test_candidate_approve_reject_rollback_and_apply(tmp_path):
    store = make_store(tmp_path)
    for shift, ratio in zip(SHIFTS, (1.1, 1.2, 1.3)):
        seed_shift(store, shift, ratio)
    first = workflow.build_candidate(store, min_support=1, min_shifts=1,
                                     author="analyst")
    approved = store.approve_profile(first["version"], author="lead",
                                     comment="holdout ok")
    assert approved["status"] == "approved"
    assert store.active_profile()["version"] == first["version"]

    # второй кандидат на новых данных
    seed_shift(store, "zone/2026-11-24", 1.5)
    second = workflow.build_candidate(store, min_support=1, min_shifts=1,
                                      author="analyst")
    assert second["version"] != first["version"]
    store.approve_profile(second["version"], author="lead")
    assert store.active_profile()["version"] == second["version"]

    rolled = store.rollback_profile(author="lead", comment="вернули")
    assert rolled["version"] == first["version"]
    assert store.active_profile()["version"] == first["version"]

    # отклонить кандидата и запретить approve неполного
    seed_shift(store, "zone/2026-11-25", 1.1)
    third = workflow.build_candidate(store, min_support=1, min_shifts=1,
                                     author="analyst")
    rejected = store.reject_profile(third["version"], author="lead",
                                    comment="мало данных")
    assert rejected["status"] == "rejected"
    with pytest.raises(ValueError, match="статусе rejected"):
        store.approve_profile(third["version"], author="lead")

    # apply approved-профиля в следующий вход
    out = tmp_path / "next_input.json"
    report = workflow.apply_profile(store, INPUT, str(out))
    assert report["profile_version"] == first["version"]
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["meta"]["calibration_profile"]["version"] == first["version"]
    problem = load_problem(str(out))
    plan = build_plan(problem, engine="swgi")
    assert plan["metrics"]["total"]["windrows"] > 0


def test_approve_requires_sufficient_metrics(tmp_path):
    store = make_store(tmp_path)
    profile = {"version": "CP-manual", "status": "candidate", "groups": {}}
    store.save_candidate(profile, metrics={"sufficient": False},
                         based_on=[], holdout=[], author="x")
    with pytest.raises(ValueError, match="sufficient"):
        store.approve_profile("CP-manual", author="lead")


def test_cli_status_and_review(tmp_path, capsys):
    store = make_store(tmp_path)
    seed_shift(store, SHIFTS[0], 1.2, close=False)
    db = str(tmp_path / "analytics.sqlite")
    assert workflow.main(["status", "--db", db]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["shifts"] == [SHIFTS[0]]
    assert workflow.main([
        "review", "--db", db, "--event", "late-2026-11-21",
        "--protocol-version", "1", "--status", "confirmed",
        "--reason", "traffic", "--author", "op"]) == 0
    assert json.loads(capsys.readouterr().out)["review"]["status"] == \
        "confirmed"
    assert workflow.main(["queue", "--db", db, "--shift", SHIFTS[0]]) == 0
    queue = json.loads(capsys.readouterr().out)
    assert queue["review_counts"]["confirmed"] == 1
