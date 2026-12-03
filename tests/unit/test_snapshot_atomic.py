"""T3.6 (MAP-04): снимок пишется атомарно и несёт meta."""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.domain.model import Problem, load_problem  # noqa: E402
from shiftplan.domain.snapshot import issue_snapshot  # noqa: E402
from tests.support.greedy_planner import build_greedy_plan  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "data", "examples", "input.json"))


def _problem_with_two_loaders():
    with open(INPUT, encoding="utf-8") as stream:
        data = json.load(stream)
    base = data["vehicles"]["loaders"][0]
    data["vehicles"]["loaders"] = [
        dict(base, id="Погрузчик-01"),
        dict(base, id="Погрузчик-02"),
    ]
    return Problem(data)


def _plan(problem):
    return build_greedy_plan(problem)


def test_snapshot_carries_meta(tmp_path):
    problem = load_problem(INPUT)
    target = tmp_path / "snapshot.json"
    store, appended = issue_snapshot(
        str(target),
        problem,
        _plan(problem),
        engine="greedy",
        issued_at_utc="2026-12-02T00:00:00+12:00",
    )
    assert appended is True
    version = store["versions"][-1]
    meta = version["meta"]
    assert meta["zone"] == problem.meta["zone"]
    assert meta["engine"] == "greedy"
    assert meta["seed"] is None
    assert meta["graph_version"] == version["graph_version"]


def test_failed_replace_keeps_previous_snapshot_and_no_temp_file(tmp_path, monkeypatch):
    problem = load_problem(INPUT)
    target = tmp_path / "snapshot.json"
    issue_snapshot(
        str(target),
        problem,
        _plan(problem),
        engine="greedy",
        issued_at_utc="2026-12-02T00:00:00+12:00",
    )
    before = target.read_bytes()

    # Другой план => другой plan_version_id => вторая версия потребует записи.
    other = _problem_with_two_loaders()

    def boom(*_args, **_kwargs):
        raise OSError("replace failed")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        issue_snapshot(
            str(target),
            other,
            _plan(other),
            engine="greedy",
            issued_at_utc="2026-12-02T01:00:00+12:00",
        )

    assert target.read_bytes() == before
    leftovers = [entry.name for entry in tmp_path.iterdir() if entry.name != target.name]
    assert leftovers == []
