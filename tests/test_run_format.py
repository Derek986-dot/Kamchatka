"""Saved-run contract tests for ``data/runs/README.md``."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from routing_factories import MapBuilder
from solver_factories import depot_of, speeds, task

from kamchatka.errors import RunFormatError, SolutionVerificationError, UnsupportedShiftLimitError
from kamchatka.exact import (
    ExactResult,
    SolveLimits,
    SolveStatus,
    Task,
    solve_exact,
    verify_no_route,
)
from kamchatka.graph import RoadGraph
from kamchatka.model import EdgeKey, VertexRef
from kamchatka.run import (
    RunDocument,
    RunStatus,
    SolverInfo,
    build_run_document,
    read_run,
    restore_limits,
    restore_scenario,
    write_run,
)
from kamchatka.scenario import EdgeOverride, EdgePatch, Scenario

TOP_LEVEL = {"schema_version", "run_id", "map_sha256", "solver", "scenario", "result"}
SOLVER_KEYS = {"name", "version", "seed", "parameters"}
SCENARIO_KEYS = {"depot", "vehicle", "tasks", "overrides"}
VEHICLE_KEYS = {
    "vehicle_id",
    "service_speed_kmh",
    "transit_speed_kmh",
    "max_shift_s",
}
TASK_KEYS = {"task_id", "way_id", "from_vertex", "to_vertex", "priority"}
RESULT_KEYS = {"status", "steps", "unserved", "totals"}
STEP_KEYS = {
    "way_id",
    "from_vertex",
    "to_vertex",
    "mode",
    "task_id",
    "distance_m",
    "duration_s",
}
TOTALS_KEYS = {
    "service_distance_m",
    "transit_distance_m",
    "service_duration_s",
    "transit_duration_s",
}


def _graph() -> RoadGraph:
    return RoadGraph(
        MapBuilder()
        .way(10, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)], osm_nodes=(10, 11, 12))
        .way(20, [(0.001, 0.0), (0.001, 0.001)], osm_nodes=(11, 21))
        .build()
    )


def _solved() -> tuple[RoadGraph, Scenario, VertexRef, list[Task], ExactResult]:
    graph = _graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    tasks = [task("a", 10, 1, 0), task("b", 20, 1, 0)]
    result = solve_exact(graph, scenario, depot, tasks)
    assert result.status.value == "complete"
    return graph, scenario, depot, tasks, result


def _document() -> RunDocument:
    graph, scenario, depot, tasks, result = _solved()
    return build_run_document(
        run_id="test-run",
        graph=graph,
        scenario=scenario,
        depot=depot,
        tasks=tasks,
        vehicle_id="plow-1",
        result=result,
    )


def test_document_exposes_exactly_the_documented_keys() -> None:
    graph, _, _, _, _ = _solved()
    payload = _document().to_dict()

    assert set(payload) == TOP_LEVEL
    assert payload["schema_version"] == 2
    assert payload["run_id"] == "test-run"
    assert payload["map_sha256"] == graph.map_sha256

    assert set(payload["solver"]) == SOLVER_KEYS
    assert payload["solver"]["name"] == "exact"
    assert payload["solver"]["seed"] is None

    assert set(payload["scenario"]) == SCENARIO_KEYS
    assert set(payload["scenario"]["depot"]) == {"way_id", "vertex_index"}
    assert set(payload["scenario"]["vehicle"]) == VEHICLE_KEYS
    assert payload["scenario"]["vehicle"]["vehicle_id"] == "plow-1"
    assert payload["scenario"]["vehicle"]["max_shift_s"] is None
    assert all(set(item) == TASK_KEYS for item in payload["scenario"]["tasks"])

    assert set(payload["result"]) == RESULT_KEYS
    assert payload["result"]["status"] == "complete"
    assert payload["result"]["unserved"] == []
    assert all(set(item) == STEP_KEYS for item in payload["result"]["steps"])
    assert set(payload["result"]["totals"]) == TOTALS_KEYS


def test_document_round_trips_through_its_dict() -> None:
    document = _document()

    assert RunDocument.from_dict(document.to_dict()) == document


def test_written_run_reads_back_identically(tmp_path: Path) -> None:
    document = _document()
    path = write_run(document, tmp_path / f"{document.run_id}.json")

    assert path.exists()
    assert read_run(path) == document


def test_write_requires_the_run_id_as_the_file_name(tmp_path: Path) -> None:
    document = _document()

    with pytest.raises(RunFormatError):
        write_run(document, tmp_path / "another-name.json")


def test_shift_limit_is_rejected() -> None:
    graph, scenario, depot, tasks, result = _solved()

    with pytest.raises(UnsupportedShiftLimitError):
        build_run_document(
            run_id="test-run",
            graph=graph,
            scenario=scenario,
            depot=depot,
            tasks=tasks,
            vehicle_id="plow-1",
            result=result,
            max_shift_s=60.0,
        )


def test_from_dict_rejects_unknown_keys() -> None:
    payload = _document().to_dict()

    with pytest.raises(RunFormatError):
        RunDocument.from_dict({**payload, "extra": True})

    broken_solver = {**payload["solver"], "extra": True}
    with pytest.raises(RunFormatError):
        RunDocument.from_dict({**payload, "solver": broken_solver})


def test_from_dict_rejects_missing_keys() -> None:
    payload = _document().to_dict()
    broken = {key: value for key, value in payload.items() if key != "run_id"}

    with pytest.raises(RunFormatError):
        RunDocument.from_dict(broken)


@pytest.mark.parametrize("closed", [False, True])
def test_replay_preserves_effective_edge_settings(tmp_path: Path, closed: bool) -> None:
    graph, original, depot, tasks, baseline = _solved()
    scenario = graph.with_override(
        original, EdgeKey(10, 1, 0), EdgePatch(closed=closed, service_speed_kmh=2, width_m=5)
    )
    result = solve_exact(graph, scenario, depot, tasks)
    assert result.status.value == ("no_route" if closed else "complete")
    assert result.cost != baseline.cost
    document = build_run_document(
        run_id="replay", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )
    saved = read_run(write_run(document, tmp_path / "replay.json"))
    restored = restore_scenario(saved, graph)
    restored_tasks = [
        task(item.task_id, item.way_id, item.from_vertex, item.to_vertex)
        for item in saved.scenario.tasks
    ]
    assert restored == scenario
    assert solve_exact(graph, restored, saved.scenario.depot, restored_tasks) == result
    if closed:
        verify_no_route(graph, restored, depot, tasks, result)
        with pytest.raises(SolutionVerificationError, match="a complete route exists"):
            verify_no_route(graph, original, depot, tasks, result)


def test_legacy_runs_can_be_read_but_require_explicit_scenario_for_replay() -> None:
    payload = _document().to_dict()
    payload["schema_version"] = 1
    del payload["scenario"]["overrides"]
    document = RunDocument.from_dict(payload)
    assert document.to_dict() == payload
    with pytest.raises(RunFormatError, match="v1 may have lost"):
        restore_scenario(document, _graph())


def test_document_rejects_a_complete_result_after_a_required_edge_is_closed() -> None:
    graph, scenario, depot, tasks, result = _solved()
    closed = graph.with_override(scenario, EdgeKey(10, 1, 0), EdgePatch(closed=True))

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="closed", graph=graph, scenario=closed, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "step_cost"
    assert "cannot be costed" in str(error.value)


def test_document_rejects_a_result_with_times_from_another_speed() -> None:
    graph, _, depot, tasks, result = _solved()
    slower = graph.new_scenario(service_speed_kmh=9.0, transit_speed_kmh=36.0)

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="slow", graph=graph, scenario=slower, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "service_cost"
    assert "metrics are not the graph sums" in str(error.value)


def test_document_rejects_a_scenario_from_another_graph() -> None:
    _, scenario, depot, tasks, result = _solved()
    other = _graph()

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="foreign", graph=other, scenario=scenario, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "scenario"
    assert "incompatible" in str(error.value)


def test_document_rejects_a_depot_that_the_result_does_not_use() -> None:
    graph, scenario, _, tasks, result = _solved()

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="depot", graph=graph, scenario=scenario, depot=VertexRef(10, 2),
            tasks=tasks, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "starts_at_depot"


def test_document_rejects_tasks_that_the_result_did_not_solve() -> None:
    graph, scenario, depot, tasks, result = _solved()
    renamed = [task("renamed", 10, 1, 0), tasks[1]]

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="renamed", graph=graph, scenario=scenario, depot=depot,
            tasks=renamed, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "service_task"


def test_document_rejects_a_task_set_of_another_size() -> None:
    graph, scenario, depot, tasks, result = _solved()

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="short", graph=graph, scenario=scenario, depot=depot,
            tasks=tasks[:1], vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "stats"


def test_document_still_accepts_a_consistent_complete_trip() -> None:
    graph, scenario, depot, tasks, result = _solved()

    document = build_run_document(
        run_id="consistent", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )

    assert document.result.status is RunStatus.COMPLETE
    assert document.result.unserved == ()


def test_document_accepts_an_empty_complete_trip() -> None:
    graph = _graph()
    scenario = speeds(graph)
    depot = depot_of(graph, 10, 0)
    result = solve_exact(graph, scenario, depot, [])

    document = build_run_document(
        run_id="empty", graph=graph, scenario=scenario, depot=depot,
        tasks=[], vehicle_id="plow-1", result=result,
    )

    assert document.result.status is RunStatus.COMPLETE
    assert document.result.steps == ()
    assert document.result.totals.service_distance_m == 0


def test_document_still_accepts_a_genuine_no_route_claim() -> None:
    graph, scenario, depot, tasks, _ = _solved()
    closed = graph.with_override(scenario, EdgeKey(10, 1, 0), EdgePatch(closed=True))
    result = solve_exact(graph, closed, depot, tasks)
    assert result.status.value == "no_route"

    document = build_run_document(
        run_id="no-route", graph=graph, scenario=closed, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )

    assert document.result.status is RunStatus.NO_ROUTE


@pytest.mark.parametrize("override", [EdgeOverride(), EdgeOverride(width_m=5)])
def test_v1_document_rejects_any_non_empty_overrides(override: EdgeOverride) -> None:
    """v1 never serialises overrides, so a non-empty mapping cannot be accepted."""
    base = _document()
    scenario = replace(
        base.scenario, overrides={EdgeKey(10, 1, 0): override}
    )

    with pytest.raises(RunFormatError, match=r"does not support scenario\.overrides"):
        RunDocument(
            run_id=base.run_id,
            map_sha256=base.map_sha256,
            solver=base.solver,
            scenario=scenario,
            result=base.result,
            schema_version=1,
        )


def test_downgrading_a_v2_document_with_overrides_to_v1_is_rejected() -> None:
    """``replace`` must not smuggle overrides into a v1 document."""
    base = _document()
    scenario = replace(
        base.scenario,
        overrides={EdgeKey(10, 1, 0): EdgeOverride(width_m=5)},
    )
    patched = replace(base, scenario=scenario)
    assert patched.schema_version == 2

    with pytest.raises(RunFormatError, match=r"does not support scenario\.overrides"):
        replace(patched, schema_version=1)


def test_v1_document_allows_empty_overrides() -> None:
    """A v1 document with no edge tweaks stays valid and keeps its v1 shape."""
    legacy = replace(_document(), schema_version=1)

    assert legacy.schema_version == 1
    assert legacy.scenario.overrides == {}
    assert "overrides" not in legacy.to_dict()["scenario"]


def test_v2_document_preserves_overrides_through_write_and_read(tmp_path: Path) -> None:
    """A real v2 override survives build/write/read/restore without loss."""
    graph = _graph()
    scenario = graph.with_override(
        speeds(graph), EdgeKey(10, 1, 0), EdgePatch(width_m=5)
    )
    depot = depot_of(graph, 10, 0)
    tasks = [task("a", 10, 1, 0), task("b", 20, 1, 0)]
    result = solve_exact(graph, scenario, depot, tasks)
    assert result.status.value == "complete"

    document = build_run_document(
        run_id="v2-overrides", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )
    assert document.schema_version == 2

    saved = read_run(write_run(document, tmp_path / "v2-overrides.json"))
    restored = restore_scenario(saved, graph)

    assert restored == scenario
    assert restored.effective_width(EdgeKey(10, 1, 0)) == 5


def _closed_scenario(
    graph: RoadGraph, scenario: Scenario
) -> Scenario:
    return graph.with_override(scenario, EdgeKey(10, 1, 0), EdgePatch(closed=True))


def test_document_rejects_a_no_route_from_another_scenario() -> None:
    """A no_route produced for a closed scenario cannot back an open document."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    result = solve_exact(graph, closed, depot, tasks)
    assert result.status.value == "no_route"

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="stale-no-route", graph=graph, scenario=scenario, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "no_route_binding"
    assert "no_route" in str(error.value)


def test_document_accepts_a_no_route_replayed_with_an_equivalent_scenario() -> None:
    """A separately built scenario of the same graph is equivalent by value."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    equivalent = _closed_scenario(graph, speeds(graph))
    assert equivalent is not closed
    result = solve_exact(graph, closed, depot, tasks)

    document = build_run_document(
        run_id="equivalent", graph=graph, scenario=equivalent, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )

    assert document.result.status is RunStatus.NO_ROUTE


def test_document_rejects_a_no_route_from_another_graph() -> None:
    """A twin graph with identical keys and geometry is still a different table."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    result = solve_exact(graph, closed, depot, tasks)

    twin = _graph()
    twin_closed = _closed_scenario(twin, speeds(twin))
    assert set(twin.edges) == set(graph.edges)

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="twin", graph=twin, scenario=twin_closed, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=result,
        )

    assert error.value.check == "no_route_binding"
    assert "different graph" in str(error.value)


def test_document_rejects_a_no_route_without_a_binding() -> None:
    """A hand-built no_route with no provenance must be refused."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    result = solve_exact(graph, closed, depot, tasks)
    unbound = replace(result, no_route_binding=None)

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="unbound", graph=graph, scenario=closed, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=unbound,
        )

    assert error.value.check == "no_route_binding"
    assert "not bound" in str(error.value)


def test_valid_no_route_round_trips_and_resolves_to_the_same_claim(
    tmp_path: Path,
) -> None:
    """A genuine no_route survives build/write/read/restore/re-solve."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    limits = SolveLimits(max_tasks=10, max_states=50_000)
    result = solve_exact(graph, closed, depot, tasks, limits=limits)
    assert result.status is SolveStatus.NO_ROUTE

    document = build_run_document(
        run_id="no-route-limits", graph=graph, scenario=closed, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )
    saved = read_run(write_run(document, tmp_path / "no-route-limits.json"))
    restored = restore_scenario(saved, graph)
    assert restored == closed

    restored_tasks = [
        task(
            item.task_id, item.way_id, item.from_vertex, item.to_vertex,
            priority=item.priority,
        )
        for item in saved.scenario.tasks
    ]
    replay = solve_exact(
        graph, restored, saved.scenario.depot, restored_tasks, limits=limits
    )
    assert replay == result
    verify_no_route(
        graph, restored, saved.scenario.depot, restored_tasks, result,
        limits=limits,
    )


def test_build_run_document_never_repeats_the_search(monkeypatch: pytest.MonkeyPatch) -> None:
    """Building a no_route document must not call the solver or re-verifier."""
    import kamchatka.exact as exact_module

    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    result = solve_exact(graph, closed, depot, tasks)

    def _forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("build_run_document must not repeat the search")

    monkeypatch.setattr(exact_module, "solve_exact", _forbidden)
    monkeypatch.setattr(exact_module, "verify_no_route", _forbidden)

    document = build_run_document(
        run_id="no-search", graph=graph, scenario=closed, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )

    assert document.result.status is RunStatus.NO_ROUTE


# ------------------------------------------------------- search budget


def _limits_of(document: RunDocument) -> object:
    return document.solver.parameters.get("limits")


def _restored_tasks(document: RunDocument) -> list[Task]:
    return [
        task(
            item.task_id, item.way_id, item.from_vertex, item.to_vertex,
            priority=item.priority,
        )
        for item in document.scenario.tasks
    ]


def test_complete_run_records_non_default_limits_through_round_trip(
    tmp_path: Path,
) -> None:
    graph, scenario, depot, tasks, _ = _solved()
    limits = SolveLimits(max_tasks=6, max_states=7_777)
    result = solve_exact(graph, scenario, depot, tasks, limits=limits)
    assert result.status is SolveStatus.COMPLETE

    document = build_run_document(
        run_id="limits-complete", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )
    expected = {"max_tasks": 6, "max_states": 7_777}
    assert _limits_of(document) == expected

    saved = read_run(write_run(document, tmp_path / "limits-complete.json"))
    assert _limits_of(saved) == expected
    assert restore_limits(saved) == limits


def test_no_route_run_records_non_default_limits_through_round_trip(
    tmp_path: Path,
) -> None:
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    limits = SolveLimits(max_tasks=4, max_states=3_333)
    result = solve_exact(graph, closed, depot, tasks, limits=limits)
    assert result.status is SolveStatus.NO_ROUTE
    assert result.limits == result.no_route_binding.limits

    document = build_run_document(
        run_id="limits-no-route", graph=graph, scenario=closed, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )
    expected = {"max_tasks": 4, "max_states": 3_333}
    assert _limits_of(document) == expected

    saved = read_run(write_run(document, tmp_path / "limits-no-route.json"))
    assert _limits_of(saved) == expected
    assert restore_limits(saved) == limits


def test_restored_limits_replay_the_restored_scenario(tmp_path: Path) -> None:
    graph, scenario, depot, tasks, _ = _solved()
    limits = SolveLimits(max_tasks=9, max_states=44_444)
    result = solve_exact(graph, scenario, depot, tasks, limits=limits)

    document = build_run_document(
        run_id="limits-replay", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )
    saved = read_run(write_run(document, tmp_path / "limits-replay.json"))
    restored = restore_scenario(saved, graph)
    restored_limits = restore_limits(saved)
    assert restored_limits == limits

    replay = solve_exact(
        graph, restored, saved.scenario.depot, _restored_tasks(saved),
        limits=restored_limits,
    )
    assert replay == result


def test_old_v2_document_without_limits_has_unknown_budget(tmp_path: Path) -> None:
    """A document predating the metadata keeps an unknown budget, no defaults."""
    payload = _document().to_dict()
    assert "limits" in payload["solver"]["parameters"]
    del payload["solver"]["parameters"]["limits"]

    document = RunDocument.from_dict(payload)
    saved = read_run(write_run(document, tmp_path / "test-run.json"))

    assert "limits" not in saved.solver.parameters
    assert restore_limits(saved) is None


def test_v1_document_without_limits_has_unknown_budget() -> None:
    payload = _document().to_dict()
    payload["schema_version"] = 1
    del payload["scenario"]["overrides"]
    del payload["solver"]["parameters"]["limits"]

    legacy = RunDocument.from_dict(payload)

    assert legacy.schema_version == 1
    assert "limits" not in legacy.solver.parameters
    assert restore_limits(legacy) is None


def test_statistics_keep_their_values_and_place() -> None:
    graph, scenario, depot, tasks, result = _solved()

    document = build_run_document(
        run_id="stats", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result,
    )

    parameters = document.solver.parameters
    assert parameters["task_count"] == result.stats.task_count
    assert parameters["expanded_states"] == result.stats.expanded_states
    assert parameters["discovered_states"] == result.stats.discovered_states
    assert parameters["strict_restrictions"] is result.strict_restrictions


def test_user_solver_info_cannot_override_the_actual_budget() -> None:
    graph, scenario, depot, tasks, _ = _solved()
    limits = SolveLimits(max_tasks=6, max_states=6_000)
    result = solve_exact(graph, scenario, depot, tasks, limits=limits)
    user = SolverInfo(
        name="custom",
        version="9.9.9",
        seed=5,
        parameters={"limits": {"max_tasks": 1, "max_states": 2}, "note": "keep"},
    )

    document = build_run_document(
        run_id="user-solver", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=result, solver=user,
    )

    assert document.solver.name == "custom"
    assert document.solver.version == "9.9.9"
    assert document.solver.seed == 5
    assert document.solver.parameters["note"] == "keep"
    assert _limits_of(document) == {"max_tasks": 6, "max_states": 6_000}
    assert document.solver.parameters["strict_restrictions"] is result.strict_restrictions


def test_user_solver_info_cannot_fake_an_unknown_budget() -> None:
    graph, scenario, depot, tasks, result = _solved()
    unrecorded = replace(result, limits=None)
    user = SolverInfo(
        name="custom",
        version="1.0",
        parameters={"limits": {"max_tasks": 2, "max_states": 3}, "note": "keep"},
    )

    document = build_run_document(
        run_id="unknown-budget", graph=graph, scenario=scenario, depot=depot,
        tasks=tasks, vehicle_id="plow-1", result=unrecorded, solver=user,
    )

    assert "limits" not in document.solver.parameters
    assert document.solver.parameters["note"] == "keep"
    assert restore_limits(document) is None


def test_document_rejects_a_no_route_with_an_altered_budget() -> None:
    """The binding's budget is authoritative for a no_route document."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    limits = SolveLimits(max_tasks=7, max_states=1_234)
    result = solve_exact(graph, closed, depot, tasks, limits=limits)
    assert result.status is SolveStatus.NO_ROUTE
    altered = replace(result, limits=SolveLimits(max_tasks=9, max_states=8_888))

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="altered-budget", graph=graph, scenario=closed, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=altered,
        )

    assert error.value.check == "no_route_binding"
    assert "budget" in str(error.value)


def test_document_rejects_a_no_route_with_a_hidden_budget() -> None:
    """Dropping a known budget must not silently hide it from the JSON."""
    graph, scenario, depot, tasks, _ = _solved()
    closed = _closed_scenario(graph, scenario)
    limits = SolveLimits(max_tasks=7, max_states=1_234)
    result = solve_exact(graph, closed, depot, tasks, limits=limits)
    hidden = replace(result, limits=None)

    with pytest.raises(SolutionVerificationError) as error:
        build_run_document(
            run_id="hidden-budget", graph=graph, scenario=closed, depot=depot,
            tasks=tasks, vehicle_id="plow-1", result=hidden,
        )

    assert error.value.check == "no_route_binding"
    assert "budget" in str(error.value)
