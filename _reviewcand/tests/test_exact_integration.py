"""Integration test: one exact trip on the real Khabarovsk map snapshot."""

from __future__ import annotations

from pathlib import Path

import pytest
from solver_factories import speeds

from kamchatka.errors import InconclusiveSearchError, StateLimitExceeded
from kamchatka.exact import SolveStatus, Task, solve_exact, verify_solution
from kamchatka.graph import RoadGraph, load_graph
from kamchatka.model import Direction, SpanRef, VertexRef
from kamchatka.run import build_run_document, read_run, write_run

MAP_PATH = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"
MAP_SHA256 = "66afbc1219c6c2e3fd36fec6034f8add11a71ac143a56f6067947e5a274c369b"
CANDIDATE_LIMIT = 25


@pytest.fixture(scope="session")
def khabarovsk() -> RoadGraph:
    if not MAP_PATH.exists():
        pytest.fail(f"the integration map is missing: {MAP_PATH}")
    return load_graph(MAP_PATH, strict_restrictions=True)


def test_selected_span_trip_is_verified_and_saved(
    khabarovsk: RoadGraph, tmp_path: Path
) -> None:
    assert khabarovsk.map_sha256 == MAP_SHA256

    scenario = speeds(khabarovsk)
    candidates = sorted(
        way_id
        for way_id, way in khabarovsk.ways.items()
        if way.direction is Direction.BOTH and way.vertex_count >= 3
    )

    for way_id in candidates[:CANDIDATE_LIMIT]:
        way = khabarovsk.get_way(way_id)
        depot = VertexRef(way_id, 0)
        tasks = [
            Task(
                task_id=f"span-{way_id}",
                span=SpanRef(way_id, 0, way.vertex_count - 1),
            )
        ]
        try:
            result = solve_exact(khabarovsk, scenario, depot, tasks)
        except (StateLimitExceeded, InconclusiveSearchError):
            continue
        if result.status is not SolveStatus.COMPLETE:
            continue

        verify_solution(khabarovsk, scenario, depot, tasks, result)
        assert result.totals.service_distance_mm > 0
        assert result.totals.transit_distance_mm > 0

        run_id = f"integration-{way_id}"
        document = build_run_document(
            run_id=run_id,
            graph=khabarovsk,
            scenario=scenario,
            depot=depot,
            tasks=tasks,
            vehicle_id="plow-1",
            result=result,
        )
        path = write_run(document, tmp_path / f"{run_id}.json")
        assert read_run(path) == document
        assert document.map_sha256 == MAP_SHA256
        return

    pytest.fail("no candidate span produced a complete verified trip")
