"""Saved-run contract tests for ``data/runs/README.md``."""

from __future__ import annotations

from pathlib import Path

import pytest
from routing_factories import MapBuilder
from solver_factories import depot_of, speeds, task

from kamchatka.errors import RunFormatError, UnsupportedShiftLimitError
from kamchatka.exact import ExactResult, Task, solve_exact
from kamchatka.graph import RoadGraph
from kamchatka.model import VertexRef
from kamchatka.run import RunDocument, build_run_document, read_run, write_run
from kamchatka.scenario import Scenario

TOP_LEVEL = {"schema_version", "run_id", "map_sha256", "solver", "scenario", "result"}
SOLVER_KEYS = {"name", "version", "seed", "parameters"}
SCENARIO_KEYS = {"depot", "vehicle", "tasks"}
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
    assert payload["schema_version"] == 1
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
