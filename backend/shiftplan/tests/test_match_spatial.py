"""Spatial-index and polyline regressions for GPS matching."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.analytics.match import EdgeSpatialIndex, match_track  # noqa: E402


def test_match_uses_polyline_geometry_and_spatial_candidates():
    nodes = [
        {"id": 1, "lon": 158.6, "lat": 53.0},
        {"id": 2, "lon": 158.602, "lat": 53.0},
        {"id": 3, "lon": 159.0, "lat": 53.0},
        {"id": 4, "lon": 159.001, "lat": 53.0},
    ]
    edges = [{"id": "curve", "from_node": 1, "to_node": 2,
              "geometry": [[158.6, 53.0], [158.601, 53.001],
                           [158.602, 53.0]]},
             {"id": "far", "from_node": 3, "to_node": 4,
              "geometry": [[159.0, 53.0], [159.001, 53.0]]}]
    graph = {"nodes": nodes, "edges": edges}
    index = EdgeSpatialIndex(edges, {n["id"]: (n["lon"], n["lat"])
                                     for n in nodes})
    point = {"seq": 1, "lon": 158.601, "lat": 53.001}
    candidates = index.nearby(point["lat"], point["lon"], 40.0)
    assert candidates == [0]
    result = match_track([point], graph, spatial_index=index)
    assert result["observed_passages"][0]["edge_id"] == "curve"
    assert result["observed_passages"][0]["covered_fraction"] == 0.0
