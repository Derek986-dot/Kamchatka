"""Tests for node identity and vertex indexing built by the loader."""

from __future__ import annotations

from pathlib import Path

from factories import line_feature, synthetic_map

from kamchatka.loader import load_map
from kamchatka.model import EdgeKey, Severity, VertexRef, local_node_id


def test_shared_osm_node_joins_two_lines(tmp_path: Path) -> None:
    first = line_feature(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=[10, 20])
    second = line_feature(2, [(0.001, 0.0), (0.002, 0.0)], osm_nodes=[20, 30])

    data = load_map(synthetic_map(tmp_path, [first, second]))

    shared = data.nodes[20]
    assert set(shared.refs) == {VertexRef(1, 1), VertexRef(2, 0)}
    incoming = [edge for edge in data.edges.values() if edge.to_node == 20]
    outgoing = [edge for edge in data.edges.values() if edge.from_node == 20]
    assert incoming
    assert outgoing


def test_identical_coordinates_with_different_osm_ids_stay_separate(
    tmp_path: Path,
) -> None:
    first = line_feature(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=[10, 101])
    second = line_feature(2, [(0.0, 0.0), (0.0, 0.001)], osm_nodes=[11, 102])

    data = load_map(synthetic_map(tmp_path, [first, second]))

    assert data.nodes[10].coordinates == (0.0, 0.0)
    assert data.nodes[11].coordinates == (0.0, 0.0)
    assert data.nodes[10] is not data.nodes[11]
    assert not any(
        edge.from_node == 10 and edge.to_node == 11 for edge in data.edges.values()
    )


def test_two_null_vertices_at_identical_coordinates_stay_separate(
    tmp_path: Path,
) -> None:
    first = line_feature(1, [(0.0, 0.0), (0.001, 0.0)])
    second = line_feature(2, [(0.0, 0.0), (0.0, 0.001)])

    data = load_map(synthetic_map(tmp_path, [first, second]))

    first_id = local_node_id(1, 0)
    second_id = local_node_id(2, 0)
    assert first_id != second_id
    assert data.nodes[first_id].coordinates == (0.0, 0.0)
    assert data.nodes[second_id].coordinates == (0.0, 0.0)
    assert not any(
        edge.from_node == first_id and edge.to_node == second_id
        for edge in data.edges.values()
    )


def test_internal_null_vertex_keeps_traversal_in_its_line(tmp_path: Path) -> None:
    feature = line_feature(1, [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0)])
    data = load_map(synthetic_map(tmp_path, [feature]))

    middle_id = local_node_id(1, 1)
    middle = data.nodes[middle_id]
    assert middle.osm_node_id is None
    assert middle.refs == (VertexRef(1, 1),)
    assert EdgeKey(1, 0, 1) in data.edges
    assert EdgeKey(1, 1, 2) in data.edges
    assert data.edges[EdgeKey(1, 0, 1)].to_node == middle_id
    assert data.edges[EdgeKey(1, 1, 2)].from_node == middle_id


def test_conflicting_osm_coordinates_are_not_merged(tmp_path: Path) -> None:
    first = line_feature(1, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=[10, 20])
    second = line_feature(2, [(0.002, 0.0), (0.003, 0.0)], osm_nodes=[20, 30])

    data = load_map(synthetic_map(tmp_path, [first, second]))

    local_id = local_node_id(2, 0)
    assert data.nodes[20].coordinates == (0.001, 0.0)
    assert data.nodes[20].osm_node_id == 20
    assert data.nodes[local_id].coordinates == (0.002, 0.0)
    assert data.nodes[local_id].osm_node_id is None
    assert data.nodes[20] is not data.nodes[local_id]
    assert data.nodes[20].refs == (VertexRef(1, 1),)
    assert data.nodes[local_id].refs == (VertexRef(2, 0),)
    assert data.ways[2].node_ids == (local_id, 30)

    conflicts = [
        diagnostic
        for diagnostic in data.diagnostics.errors
        if diagnostic.code == "inconsistent_node_coordinates"
    ]
    assert len(conflicts) == 1
    assert conflicts[0].severity is Severity.ERROR
    assert str(20) in conflicts[0].message
    assert conflicts[0].feature_id == 2

    assert not any(
        {edge.from_node, edge.to_node} == {20, local_id}
        for edge in data.edges.values()
    )
    assert {
        edge.way_id
        for edge in data.edges.values()
        if edge.from_node == 20 or edge.to_node == 20
    } == {1}
    assert {
        edge.way_id
        for edge in data.edges.values()
        if edge.from_node == local_id or edge.to_node == local_id
    } == {2}


def test_vertex_indices_are_preserved(tmp_path: Path) -> None:
    coordinates = [(0.0, 0.0), (0.001, 0.0), (0.002, 0.0), (0.003, 0.0)]
    feature = line_feature(9, coordinates)

    data = load_map(synthetic_map(tmp_path, [feature]))

    way = data.ways[9]
    assert [data.nodes[node_id].coordinates for node_id in way.node_ids] == coordinates
    assert set(way.node_ids) == {local_node_id(9, index) for index in range(4)}
    for index in range(3):
        assert EdgeKey(9, index, index + 1) in data.edges
        assert EdgeKey(9, index + 1, index) in data.edges
