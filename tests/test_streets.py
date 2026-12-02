"""Tests for street clustering and the ``/api/plan/cluster`` surface.

The indexing and request-validation tests run on the real snapshot and need no
PyVRP. The end-to-end planning test is skipped when ``pyvrp`` is unavailable,
which is the default in the lightweight virtual environment.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kamchatka.api import MAX_CLUSTER_TASKS, RouteService
from kamchatka.graph import RoadGraph, load_graph
from kamchatka.streets import (
    PRESET_CLUSTERS,
    StreetIndex,
    preset_clusters,
)

MAP_PATH = Path(__file__).resolve().parents[1] / "data" / "input" / "khabarovsk.geojson"

KNOWN_STREETS = {
    "улица Ленина",
    "Ленинградская улица",
    "улица Серышева",
    "улица Калинина",
    "улица Запарина",
}


@pytest.fixture(scope="module")
def graph() -> RoadGraph:
    return load_graph(MAP_PATH)


@pytest.fixture(scope="module")
def index(graph: RoadGraph) -> StreetIndex:
    return StreetIndex(graph)


@pytest.fixture(scope="module")
def service(graph: RoadGraph) -> RouteService:
    return RouteService(graph)


# ------------------------------------------------------------------ indexing


def test_list_streets_is_sorted_and_contains_known_names(index: StreetIndex) -> None:
    streets = index.list_streets()
    names = [street.name for street in streets]
    assert names == sorted(names)
    assert KNOWN_STREETS <= {street.name for street in streets}
    assert all(street.way_count >= 1 for street in streets)


def test_known_names_is_frozenset(index: StreetIndex) -> None:
    names = index.known_names()
    assert isinstance(names, frozenset)
    assert KNOWN_STREETS <= names


# -------------------------------------------------------------------- presets


def test_preset_clusters_cover_expected_ids() -> None:
    ids = [record["cluster_id"] for record in preset_clusters()]
    assert ids == list(PRESET_CLUSTERS)
    assert set(ids) == {
        "lenina",
        "serysheva",
        "leningradskaya",
        "zaparina",
        "kalinina",
        "center",
    }


def test_center_preset_lists_all_five_streets() -> None:
    assert set(PRESET_CLUSTERS["center"]) == KNOWN_STREETS


def test_resolve_names_returns_preset(index: StreetIndex) -> None:
    assert index.resolve_names(cluster_id="lenina") == ("улица Ленина",)


def test_resolve_names_accepts_explicit_names(index: StreetIndex) -> None:
    resolved = index.resolve_names(streets=["улица Ленина", "улица Ленина"])
    assert resolved == ("улица Ленина",)


def test_resolve_names_rejects_unknown(index: StreetIndex) -> None:
    with pytest.raises(KeyError):
        index.resolve_names(cluster_id="nope")
    with pytest.raises(KeyError):
        index.resolve_names(streets=["улица Несуществующая"])
    with pytest.raises(KeyError):
        index.resolve_names(streets=[])


# ---------------------------------------------------------------------- tasks


def test_build_tasks_emits_geometry_and_depot(index: StreetIndex, graph: RoadGraph) -> None:
    summary = index.build_tasks(("улица Ленина",))
    assert summary.task_count > 0
    assert summary.total_length_m > 0
    assert len(summary.geometry) >= summary.task_count
    way = graph.get_way(summary.depot.way_id)
    assert 0 <= summary.depot.vertex_index < way.vertex_count


@pytest.mark.parametrize("cluster_id", list(PRESET_CLUSTERS))
def test_every_preset_has_tasks(index: StreetIndex, cluster_id: str) -> None:
    summary = index.build_tasks(PRESET_CLUSTERS[cluster_id])
    assert summary.task_count > 0
    assert summary.total_length_m > 0


def test_center_cluster_within_limit(index: StreetIndex) -> None:
    summary = index.build_tasks(PRESET_CLUSTERS["center"])
    assert summary.task_count <= MAX_CLUSTER_TASKS


def test_ways_for_bbox_filters(index: StreetIndex) -> None:
    names = ("улица Ленина",)
    everything = index.ways_for(names)
    assert everything
    # A tiny box around the first vertex keeps at most the same number of ways.
    (_, way), *_ = everything
    lon, lat = way.coordinates[0]
    box = (lon - 1e-5, lat - 1e-5, lon + 1e-5, lat + 1e-5)
    inside = index.ways_for(names, bbox=box)
    assert 0 < len(inside) <= len(everything)


# -------------------------------------------------------------- API surface


def _call(
    service: RouteService, method: str, path: str, payload: object | None = None
) -> tuple[int, object]:
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    return service.handle_request(method, path, body)


def test_streets_endpoint(service: RouteService) -> None:
    status, payload = _call(service, "GET", "/api/streets")
    assert status == 200
    assert isinstance(payload, dict)
    names = {street["name"] for street in payload["streets"]}
    assert KNOWN_STREETS <= names


def test_clusters_endpoint(service: RouteService, graph: RoadGraph) -> None:
    status, payload = _call(service, "GET", "/api/clusters")
    assert status == 200
    assert payload["map_sha256"] == graph.map_sha256
    ids = {cluster["cluster_id"] for cluster in payload["clusters"]}
    assert {"lenina", "center"} <= ids


def test_streets_rejects_post(service: RouteService) -> None:
    status, payload = _call(service, "POST", "/api/streets", {})
    assert status == 405
    assert payload["error"]["code"] == "method_not_allowed"


def test_plan_cluster_rejects_non_object(service: RouteService) -> None:
    status, payload = _call(service, "POST", "/api/plan/cluster", [])
    assert status == 400
    assert payload["error"]["code"] == "invalid_cluster"


def test_plan_cluster_requires_map_sha(service: RouteService) -> None:
    status, payload = _call(
        service, "POST", "/api/plan/cluster", {"cluster_id": "lenina"}
    )
    assert status == 400
    assert payload["error"]["code"] == "invalid_cluster"


def test_plan_cluster_detects_map_mismatch(service: RouteService) -> None:
    status, payload = _call(
        service,
        "POST",
        "/api/plan/cluster",
        {"map_sha256": "stale", "cluster_id": "lenina"},
    )
    assert status == 409
    assert payload["error"]["code"] == "map_mismatch"


def test_plan_cluster_rejects_unknown_cluster(
    service: RouteService, graph: RoadGraph
) -> None:
    status, payload = _call(
        service,
        "POST",
        "/api/plan/cluster",
        {"map_sha256": graph.map_sha256, "cluster_id": "nope"},
    )
    assert status == 400
    assert payload["error"]["code"] == "invalid_cluster"


def test_plan_cluster_requires_selection(
    service: RouteService, graph: RoadGraph
) -> None:
    status, payload = _call(
        service, "POST", "/api/plan/cluster", {"map_sha256": graph.map_sha256}
    )
    assert status == 400
    assert payload["error"]["code"] == "invalid_cluster"


def test_plan_cluster_rejects_unknown_vehicle_kind(
    service: RouteService, graph: RoadGraph
) -> None:
    status, payload = _call(
        service,
        "POST",
        "/api/plan/cluster",
        {
            "map_sha256": graph.map_sha256,
            "cluster_id": "lenina",
            "vehicles": [{"kind": "rocket"}],
        },
    )
    assert status == 400
    assert payload["error"]["code"] == "invalid_request"


def test_plan_cluster_requires_a_plow(
    service: RouteService, graph: RoadGraph
) -> None:
    status, payload = _call(
        service,
        "POST",
        "/api/plan/cluster",
        {
            "map_sha256": graph.map_sha256,
            "cluster_id": "lenina",
            "vehicles": [{"kind": "kamaz", "count": 1}],
        },
    )
    assert status == 400
    assert payload["error"]["code"] == "invalid_request"


# ------------------------------------------------------------- end-to-end plan


def test_plan_cluster_end_to_end(service: RouteService, graph: RoadGraph) -> None:
    pytest.importorskip("pyvrp")
    status, payload = _call(
        service,
        "POST",
        "/api/plan/cluster",
        {
            "map_sha256": graph.map_sha256,
            "cluster_id": "lenina",
            "vehicles": [
                {"kind": "tractor", "count": 2},
                {"kind": "kamaz", "count": 1},
            ],
        },
    )
    assert status == 200
    assert payload["status"] == "complete"
    assert payload["cluster"]["id"] == "lenina"
    assert payload["cluster"]["task_count"] > 0
    assert payload["cluster"]["geometry"]
    assert payload["vehicles"]
    haul = payload["haul"]
    assert haul is not None
    assert haul["status"] == "complete"
    assert haul["trip_count"] >= 0
    assert haul["trucks"][0]["truck_id"].startswith("kamaz")
