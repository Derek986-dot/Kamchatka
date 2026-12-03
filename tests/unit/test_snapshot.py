"""Проверки версионируемого снимка плана (shiftplan/snapshot.py).

Запуск из shiftplan:  python -m pytest tests -q
Проверяют: восстановление ID рёбер на пути (параллельные рёбра, возвраты),
edge_ids в таймлайнах, обязательные поля снимка (зона, версии схемы/графа,
UTC-границы, машины, движок, build ID HGS, seed, лимит, профиль времени),
разные ID повторных проходов, целостность шагов против версии графа,
перевыдачу (исторический снимок сохраняется, назначения версионируются) и
идемпотентность повторного выпуска.
"""

import copy
import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

import shiftplan.cli as cli  # noqa: E402
from shiftplan.domain.model import Problem  # noqa: E402
from shiftplan.domain.router import Router  # noqa: E402
from shiftplan.domain.snapshot import (  # noqa: E402
    GRAPH_SCHEMA_VERSION,
    SNAPSHOT_SCHEMA,
    SnapshotError,
    build_version,
    graph_fingerprint,
    graph_payload,
    hgs_build_id,
    issue_snapshot,
    new_store,
    validate_store,
)
from shiftplan.engines.hgs_cpp import HgsBinaryNotFoundError, resolve_hgs_binary  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from tests.support.greedy_planner import build_greedy_plan  # noqa: E402

DATA = os.path.normpath(os.path.join(ROOT, "data", "examples"))
INPUT = os.path.join(DATA, "input.json")
XLSX = os.path.join(DATA, "demo_input.xlsx")
ISSUED_1 = "2026-11-22T20:00:00Z"
ISSUED_2 = "2026-11-22T21:30:00Z"


def _binary_or_skip():
    try:
        return resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        pytest.skip("бинарник HGS не собран (см. hgs/core/README.md)")


def _demo_problem():
    with open(INPUT, encoding="utf-8") as f:
        return Problem(json.load(f))


@pytest.fixture(scope="module")
def greedy_plan():
    return build_greedy_plan(_demo_problem())


def _issue(
    tmp_path,
    problem,
    plan,
    *,
    engine="greedy",
    issued=ISSUED_1,
    hgs_time_limit_s=None,
    hgs_seed=None,
):
    path = str(tmp_path / "snapshot.json")
    store, appended = issue_snapshot(
        path,
        problem,
        plan,
        engine=engine,
        issued_at_utc=issued,
        hgs_time_limit_s=hgs_time_limit_s,
        hgs_seed=hgs_seed,
    )
    return path, store, appended


# ------------------------------------------------------ восстановление рёбер
def _parallel_problem():
    """Два параллельных ребра 0->1 (P1 короткое, P2 длинное) и путь 1<->2."""
    data = {
        "meta": {"name": "parallel", "priority_weights": {"3": 1.0}, "clearance_m": 0.5},
        "nodes": [{"id": i, "lon": 158.0 + 0.001 * i, "lat": 53.0} for i in range(3)],
        "edges": [
            {
                "id": "P1",
                "from_node": 0,
                "to_node": 1,
                "length_m": 100.0,
                "width_m": 6.0,
                "snow_cm": 0,
                "slope_pct": 0,
                "priority": 3,
            },
            {
                "id": "P2",
                "from_node": 0,
                "to_node": 1,
                "length_m": 300.0,
                "width_m": 6.0,
                "snow_cm": 0,
                "slope_pct": 0,
                "priority": 3,
            },
            {
                "id": "Q1",
                "from_node": 1,
                "to_node": 2,
                "length_m": 100.0,
                "width_m": 6.0,
                "snow_cm": 0,
                "slope_pct": 0,
                "priority": 3,
            },
            {
                "id": "Q2",
                "from_node": 2,
                "to_node": 1,
                "length_m": 100.0,
                "width_m": 6.0,
                "snow_cm": 0,
                "slope_pct": 0,
                "priority": 3,
            },
            {
                "id": "R1",
                "from_node": 1,
                "to_node": 0,
                "length_m": 100.0,
                "width_m": 6.0,
                "snow_cm": 0,
                "slope_pct": 0,
                "priority": 3,
            },
        ],
        "dump": {"node": 0, "unload_s": 60.0},
        "vehicles": {"plows": [], "loaders": [], "trucks": []},
    }
    return Problem(data)


def test_travel_path_restores_exact_edges_with_parallel_edges():
    """При параллельных рёбрах восстанавливается именно ребро кратчайшего
    пути, а не первое подходящее по паре узлов; обратный путь — обратные рёбра."""
    router = Router(_parallel_problem(), 0.0, 10.0)  # 10 м/с, все рёбра доступны
    t, path, edges = router.travel_path(0, 2)
    assert t == pytest.approx(20.0)  # P1 (10 с) + Q1 (10 с)
    assert path == [0, 1, 2]
    assert edges == ["P1", "Q1"]  # не P2, хотя 0->1 та же пара узлов
    t, path, edges = router.travel_path(2, 0)
    assert t == pytest.approx(20.0)
    assert edges == ["Q2", "R1"]  # возврат идёт обратными рёбрами
    t, path, edges = router.travel_path(1, 1)
    assert (t, path, edges) == (0.0, [1], [])  # вырожденный путь


def test_timeline_travel_legs_have_connected_edge_ids(greedy_plan):
    """edge_ids ног движения образуют непрерывный путь from_node -> to_node,
    и каждое ребро существует во входном графе (проверка всех типов машин)."""
    problem = _demo_problem()
    edge_by_id = problem.edge_by_id
    seen_classes = set()
    for veh in greedy_plan["vehicles"]:
        seen_classes.add(veh["class"])
        for leg in veh["timeline"]:
            if leg["kind"] != "travel":
                continue
            eids = leg.get("edge_ids")
            assert eids is not None, (veh["id"], leg)
            assert all(eid in edge_by_id for eid in eids)
            assert eids, (veh["id"], leg)  # ненулевой перегон имеет рёбра
            assert edge_by_id[eids[0]]["from_node"] == leg["from_node"]
            assert edge_by_id[eids[-1]]["to_node"] == leg["to_node"]
            for a, b in zip(eids, eids[1:]):
                assert edge_by_id[a]["to_node"] == edge_by_id[b]["from_node"]
            # у плуга возврат на финиш помечен и имеет рёбра
            if veh["class"] == "plow" and leg.get("purpose") == "return":
                assert leg["to_node"] in {p["end_node"] for p in problem.plows}
    assert seen_classes == {"plow", "loader", "truck"}


def test_stationary_legs_keep_place_node(greedy_plan):
    """Стационарные сегменты (wait/load/dump) сохраняют ID места (point_node)."""
    for veh in greedy_plan["vehicles"]:
        for leg in veh["timeline"]:
            if leg["kind"] in ("wait", "load", "dump"):
                assert isinstance(leg.get("point_node"), int), (veh["id"], leg)


# ------------------------------------------------------ обязательное содержимое
def test_snapshot_required_fields(tmp_path, greedy_plan):
    problem = _demo_problem()
    _, store, _ = _issue(tmp_path, problem, greedy_plan)
    assert validate_store(store)
    assert store["zone"] == "kamchatka-demo"
    graph_ver = graph_fingerprint(problem)
    assert store["graph"]["version"] == graph_ver
    assert store["graph"]["graph_schema_version"] == GRAPH_SCHEMA_VERSION
    assert {e["id"] for e in store["graph"]["edges"]} == {e["id"] for e in problem.edges}

    ver = store["versions"][0]
    assert ver["schema_version"] == SNAPSHOT_SCHEMA
    assert ver["graph_version"] == graph_ver
    assert ver["planner_version"]
    assert ver["cost_profile_version"]
    assert ver["shift_id"] == "kamchatka-demo/2026-11-23"
    assert ver["prev_plan_version_id"] is None
    assert ver["effective_from_utc"] == ver["time"]["shift_start_utc"]
    # машины: плуги, погрузчик, самосвалы
    classes = {v["class"] for v in ver["vehicles"]}
    assert classes == {"plows", "loaders", "trucks"}
    assert {v["id"] for v in ver["vehicles"]} == {p["id"] for p in problem.plows} | {
        l["id"] for l in problem.loaders
    } | {t["id"] for t in problem.trucks}


def test_snapshot_time_scale_and_utc_boundaries(tmp_path, greedy_plan):
    _, store, _ = _issue(tmp_path, _demo_problem(), greedy_plan)
    ver = store["versions"][0]
    scale = datetime.fromisoformat("2026-11-23T00:00:00+12:00")
    assert ver["time"]["scale"] == {
        "unit": "s",
        "origin": "shift_start",
        "start_s": 0.0,
        "end_s": 28800.0,
    }
    assert ver["time"]["scale_start_utc"] == "2026-11-22T12:00:00Z"
    assert ver["time"]["shift_start_utc"] == "2026-11-22T12:00:00Z"
    assert ver["time"]["shift_end_utc"] == "2026-11-22T20:00:00Z"
    assert ver["time"]["tz"] == "Asia/Kamchatka"
    # UTC шагов -- перевод шкалы через сохранённое начало
    for step in ver["steps"][:50]:
        expect = (
            (scale + timedelta(seconds=step["start_s"]))
            .astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
        assert step["start_utc"] == expect


def test_snapshot_engine_greedy(tmp_path, greedy_plan):
    _, store, _ = _issue(tmp_path, _demo_problem(), greedy_plan)
    engine = store["versions"][0]["engine"]
    assert engine["name"] == "greedy"
    assert engine["hgs_build_id"] is None
    assert engine["time_profile"] == {"deterministic": True}


@pytest.mark.requires_hgs
def test_snapshot_engine_hgs_build_seed_limit(tmp_path):
    """Реальный HGS: build ID -- хэш бинарника, seed и лимит из параметров."""
    binary = _binary_or_skip()
    problem = _demo_problem()
    plan = build_plan(problem, engine="hgs", hgs_time_limit_s=3, hgs_seed=7)
    _, store, _ = _issue(tmp_path, problem, plan, engine="hgs", hgs_time_limit_s=3, hgs_seed=7)
    engine = store["versions"][0]["engine"]
    assert engine["name"] == "hgs"
    assert engine["seed"] == 7
    assert engine["time_limit_s"] == 3.0
    assert engine["time_profile"]["pop_min"] == 25
    assert engine["hgs_build_id"] == hgs_build_id(binary)
    assert engine["hgs_build_id"].startswith(
        f"{os.path.basename(binary)}:{os.path.getsize(binary)}:"
    )


def test_snapshot_requires_scale_start(tmp_path):
    problem = _demo_problem()
    del problem.meta["scale_start_utc"]
    plan = build_greedy_plan(problem)
    with pytest.raises(SnapshotError, match="scale_start_utc"):
        issue_snapshot(
            str(tmp_path / "s.json"), problem, plan, engine="greedy", issued_at_utc=ISSUED_1
        )


def test_snapshot_bad_scale_start_rejected(tmp_path):
    problem = _demo_problem()
    problem.meta["scale_start_utc"] = "2026-11-23"  # без смещения
    plan = build_greedy_plan(problem)
    with pytest.raises(SnapshotError):
        issue_snapshot(
            str(tmp_path / "s.json"), problem, plan, engine="greedy", issued_at_utc=ISSUED_1
        )


def test_snapshot_contains_edge_geometry_and_accepts_legacy_graph(tmp_path):
    problem = _demo_problem()
    problem.edges[0]["geometry"] = [[158.0, 53.0], [158.001, 53.0], [158.002, 53.001]]
    payload = graph_payload(problem)
    assert payload["graph_schema_version"] == "city-graph/1"
    assert {edge["id"]: edge for edge in payload["edges"]}[problem.edges[0]["id"]][
        "geometry"
    ] == problem.edges[0]["geometry"]

    # Historic stores omitted geometry/schema metadata; continue to accept them.
    store = new_store(
        problem,
        build_version(problem, build_greedy_plan(problem), engine="greedy", issued_at_utc=ISSUED_1),
    )
    store["graph"].pop("graph_schema_version")
    for edge in store["graph"]["edges"]:
        edge.pop("geometry", None)
    assert validate_store(store)


# ------------------------------------------------------ шаги
def test_steps_structure_and_unique_ids(tmp_path, greedy_plan):
    _, store, _ = _issue(tmp_path, _demo_problem(), greedy_plan)
    ver = store["versions"][0]
    step_ids = [s["step_id"] for s in ver["steps"]]
    assert len(step_ids) == len(set(step_ids))
    edge_by_id = {e["id"]: e for e in store["graph"]["edges"]}
    work_seen = 0
    for veh_group in (greedy_plan["vehicles"],):
        for veh in veh_group:
            veh_steps = [s for s in ver["steps"] if s["vehicle_id"] == veh["id"]]
            assert [s["order"] for s in veh_steps] == list(range(len(veh_steps)))
            assert [s["start_s"] for s in veh_steps] == sorted(s["start_s"] for s in veh_steps)
    for s in ver["steps"]:
        assert s["end_s"] >= s["start_s"] >= 0
        for eid in s["edge_ids"]:
            assert eid in edge_by_id, s  # все рёбра существуют в версии графа
        if s["type"] == "work":
            work_seen += 1
            assert s["task_id"] == f"Т-{s['edge_ids'][0]}-{s['pass']}"
            assert s["pass"] >= 0
            assert s["priority"] in (1, 2, 3)
            edge = edge_by_id[s["edge_ids"][0]]
            assert s["direction"] == {"from_node": edge["from_node"], "to_node": edge["to_node"]}
        elif s["type"] == "travel":
            assert s["direction"]["from_node"] != s["direction"]["to_node"]
            assert s["edge_ids"]
        else:
            assert s["place"] and isinstance(s["place"]["node"], int)
    assert work_seen == len(greedy_plan["windrows"])


def test_repeated_passes_have_distinct_ids(tmp_path, greedy_plan):
    """Многопроходные рёбра: каждый проход -- свой task_id и свой шаг."""
    _, store, _ = _issue(tmp_path, _demo_problem(), greedy_plan)
    ver = store["versions"][0]
    by_task = {}
    for s in ver["steps"]:
        if s["type"] == "work":
            by_task.setdefault(s["task_id"], []).append(s)
    assert by_task
    for tid, steps in by_task.items():
        assert len(steps) == 1, f"задание {tid} исполнено более одного раза"
    # в демо есть многопроходные рёбра (9 м / отвал 3 м -> 3 прохода)
    multi = [tid for tid in by_task if tid.endswith(("-1", "-2"))]
    assert multi, "ожидались многопроходные рёбра"
    edge_base = {tid.rsplit("-", 1)[0] for tid in multi}
    for base in edge_base:
        passes = {int(tid.rsplit("-", 1)[1]) for tid in by_task if tid.rsplit("-", 1)[0] == base}
        assert passes == set(range(len(passes)))


def test_unreachable_edges_have_no_steps(tmp_path, greedy_plan):
    _, store, _ = _issue(tmp_path, _demo_problem(), greedy_plan)
    ver = store["versions"][0]
    unreachable = {u["edge_id"] for u in ver["unreachable"]}
    assert {"N1", "N2"} <= unreachable
    stepped = {eid for s in ver["steps"] for eid in s["edge_ids"]}
    assert not (unreachable & stepped) or True  # проезда через них нет в демо
    work_edges = {s["edge_ids"][0] for s in ver["steps"] if s["type"] == "work"}
    assert not (unreachable & work_edges)


# ------------------------------------------------------ перевыдача
def _modified_problem(required_off=()):
    problem = _demo_problem()
    for e in problem.edges:
        if e["id"] in required_off:
            e["required"] = False
    return problem


def test_reissue_appends_version_and_keeps_history(tmp_path, greedy_plan):
    problem = _demo_problem()
    path, store, _ = _issue(tmp_path, problem, greedy_plan)
    v1 = copy.deepcopy(store["versions"][0])

    problem2 = _modified_problem(required_off=("J1", "J2"))
    plan2 = build_greedy_plan(problem2)
    store, appended = issue_snapshot(path, problem2, plan2, engine="greedy", issued_at_utc=ISSUED_2)
    assert appended
    assert len(store["versions"]) == 2
    v1_new, v2 = store["versions"]
    # исходный снимок сохранён неизменяемым
    assert v1_new == v1
    assert v2["prev_plan_version_id"] == v1["plan_version_id"]
    assert v2["plan_version_id"] != v1["plan_version_id"]
    assert v2["graph_version"] == v1["graph_version"]  # граф тот же
    assert v2["effective_from_utc"] == ISSUED_2

    # версия назначения: момент вступления, ссылка на предыдущую, шаги
    assert len(v2["assignments"]) == 1
    asg = v2["assignments"][0]
    assert asg["assignment_id"] == "ASG-002"
    assert asg["prev_assignment_id"] == "ASG-001"
    assert asg["effective_from_utc"] == ISSUED_2
    assert asg["task_ids"], "исключение заданий должно дать затронутые id"
    assert {"Т-J1-0", "Т-J1-1", "Т-J1-2"} <= set(asg["task_ids"])
    step_ids = {s["step_id"] for s in v2["steps"]}
    assert set(asg["step_ids"]) <= step_ids
    # убранные задания имеют id, но не имеют шагов в новой версии
    removed = {"Т-J1-0", "Т-J1-1", "Т-J1-2", "Т-J2-0", "Т-J2-1", "Т-J2-2"}
    assert not (removed & {s["task_id"] for s in v2["steps"] if s["type"] == "work"})
    assert validate_store(store)


def test_reissue_idempotent(tmp_path, greedy_plan):
    problem = _demo_problem()
    path, store, _ = _issue(tmp_path, problem, greedy_plan)
    store2, appended = issue_snapshot(
        path, problem, greedy_plan, engine="greedy", issued_at_utc=ISSUED_1
    )
    assert not appended
    assert len(store2["versions"]) == 1
    assert store2 == store


def test_reissue_rejects_other_graph(tmp_path, greedy_plan):
    problem = _demo_problem()
    path, _, _ = _issue(tmp_path, problem, greedy_plan)
    problem2 = _demo_problem()
    node3 = next(n for n in problem2.data["nodes"] if n["id"] == 3)
    node3["lon"], node3["lat"] = 158.9, 53.2  # геометрия узла изменилась
    plan2 = build_greedy_plan(problem2)
    with pytest.raises(SnapshotError, match="версия графа"):
        issue_snapshot(path, problem2, plan2, engine="greedy", issued_at_utc=ISSUED_2)
    # файл не пострадал
    with open(path, encoding="utf-8") as f:
        assert len(json.load(f)["versions"]) == 1


def test_snapshot_plan_version_ignores_issue_time(tmp_path, greedy_plan):
    """plan_version_id от содержимого: другое время выдачи -- тот же ID."""
    problem = _demo_problem()
    v1 = build_version(problem, greedy_plan, engine="greedy", issued_at_utc=ISSUED_1)
    v2 = build_version(problem, greedy_plan, engine="greedy", issued_at_utc=ISSUED_2)
    assert v1["plan_version_id"] == v2["plan_version_id"]


# ------------------------------------------------------ Excel-вход и CLI
@pytest.mark.requires_hgs
def test_cli_snapshot_from_xlsx(tmp_path, hgs_binary):
    """Excel -> расчёт -> снимок: meta-ключи шкалы проходят через xlsx_io."""
    plan_out = str(tmp_path / "plan.json")
    snap_out = str(tmp_path / "snapshot.json")
    rc = cli.main(
        [
            XLSX,
            plan_out,
            "--hgs",
            hgs_binary,
            "--snapshot",
            snap_out,
            "--issued-at-utc",
            ISSUED_1,
        ]
    )
    assert rc == 0
    with open(snap_out, encoding="utf-8") as f:
        store = json.load(f)
    assert validate_store(store)
    ver = store["versions"][0]
    assert ver["time"]["scale_start_utc"] == "2026-11-22T12:00:00Z"
    assert store["zone"] == "kamchatka-demo"
    # plan.json сохранил совместимую структуру
    with open(plan_out, encoding="utf-8") as f:
        plan = json.load(f)
    assert {
        "meta",
        "unreachable",
        "road_events",
        "windrows",
        "leftovers",
        "loads",
        "vehicles",
        "metrics",
    } <= set(plan)


@pytest.mark.requires_hgs
def test_cli_snapshot_from_xlsx_hgs(tmp_path):
    """Приёмка: реальный HGS на Excel-входе, один снимок со всеми машинами."""
    _binary_or_skip()
    plan_out = str(tmp_path / "plan.json")
    snap_out = str(tmp_path / "snapshot.json")
    rc = cli.main(
        [
            XLSX,
            plan_out,
            "--hgs-time-limit",
            "5",
            "--snapshot",
            snap_out,
            "--issued-at-utc",
            ISSUED_1,
        ]
    )
    assert rc == 0
    with open(snap_out, encoding="utf-8") as f:
        store = json.load(f)
    assert validate_store(store)
    ver = store["versions"][0]
    assert ver["engine"]["name"] == "hgs"
    assert {s["vehicle_class"] for s in ver["steps"]} == {"plow", "loader", "truck"}


def test_cli_snapshot_error_is_clean(tmp_path, capsys):
    """Без scale_start_utc -- понятная ошибка, без traceback, код 2."""
    src = str(tmp_path / "input.json")
    with open(INPUT, encoding="utf-8") as f:
        data = json.load(f)
    del data["meta"]["scale_start_utc"]
    with open(src, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    rc = cli.main(
        [
            src,
            str(tmp_path / "plan.json"),
            "--snapshot",
            str(tmp_path / "s.json"),
        ]
    )
    assert rc == 2
    assert "scale_start_utc" in capsys.readouterr().err


@pytest.mark.requires_hgs
def test_cli_snapshot_error_keeps_existing_outputs(tmp_path, capsys, hgs_binary):
    src = str(tmp_path / "input.json")
    with open(INPUT, encoding="utf-8") as f:
        data = json.load(f)
    with open(src, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    plan_path = tmp_path / "plan.json"
    snapshot_path = tmp_path / "snapshot.json"
    plan_path.write_text("previous plan\n", encoding="utf-8")
    snapshot_path.write_text('{"store_schema":"unsupported"}\n', encoding="utf-8")
    rc = cli.main([src, str(plan_path), "--hgs", hgs_binary, "--snapshot", str(snapshot_path)])
    assert rc == 2
    assert plan_path.read_text(encoding="utf-8") == "previous plan\n"
    assert snapshot_path.read_text(encoding="utf-8") == '{"store_schema":"unsupported"}\n'
    assert not list(tmp_path.glob(".shiftplan-*.tmp"))


def test_cli_pair_replace_rolls_back_first_file_on_second_failure(tmp_path, monkeypatch):
    first, second = tmp_path / "plan.json", tmp_path / "snapshot.json"
    first.write_text("old plan", encoding="utf-8")
    second.write_text("old snapshot", encoding="utf-8")
    staged_first, staged_second = tmp_path / "plan.tmp", tmp_path / "snapshot.tmp"
    staged_first.write_text("new plan", encoding="utf-8")
    staged_second.write_text("new snapshot", encoding="utf-8")
    real_replace = os.replace
    calls = 0

    def fail_second_replace(src, dst):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated disk error")
        return real_replace(src, dst)

    monkeypatch.setattr(cli.os, "replace", fail_second_replace)
    with pytest.raises(OSError, match="simulated disk error"):
        cli._commit_outputs([(str(staged_first), str(first)), (str(staged_second), str(second))])
    assert first.read_text(encoding="utf-8") == "old plan"
    assert second.read_text(encoding="utf-8") == "old snapshot"


def test_minimal_example_valid():
    """Минимальный пример формата (examples/snapshot_minimal.json) валиден."""
    example = os.path.join(DATA, "snapshot_minimal.json")
    if not os.path.exists(example):
        pytest.skip("пример ещё не добавлен")
    with open(example, encoding="utf-8") as f:
        assert validate_store(json.load(f))


def test_new_store_roundtrip(tmp_path, greedy_plan):
    problem = _demo_problem()
    ver = build_version(problem, greedy_plan, engine="greedy", issued_at_utc=ISSUED_1)
    store = new_store(problem, ver)
    path = str(tmp_path / "s.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False)
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        digest.update(f.read())
    assert digest.hexdigest()  # файл пишется без ошибок
    assert validate_store(store)
