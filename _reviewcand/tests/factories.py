"""Builders for synthetic GeoJSON snapshots used by the test suite.

The helpers keep tests declarative: a test states which lines, signals and
turn restrictions exist instead of duplicating the GeoJSON envelope. Nothing
here writes into ``data/input``; callers pass a ``tmp_path`` directory.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

Coordinate = tuple[float, float]
Member = Sequence[Any]


def line_feature(
    way_id: int,
    coordinates: Sequence[Coordinate],
    *,
    direction: str = "both",
    osm_nodes: Sequence[int | None] | None = None,
    name: str | None = None,
    width_m: float | None = 6.0,
    slope_pct: float | None = None,
) -> dict[str, Any]:
    """Build a road ``LineString`` feature.

    ``osm_nodes`` defaults to one ``null`` per vertex, which keeps every vertex
    local to the line while still joining adjacent segments of that line.
    """
    nodes = list(osm_nodes) if osm_nodes is not None else [None] * len(coordinates)
    return {
        "type": "Feature",
        "id": way_id,
        "geometry": {
            "type": "LineString",
            "coordinates": [[lon, lat] for lon, lat in coordinates],
        },
        "properties": {
            "name": name,
            "direction": direction,
            "width_m": width_m,
            "slope_pct": slope_pct,
        },
        "osm_nodes": nodes,
    }


def point_feature(
    object_id: str,
    coordinates: Coordinate,
    *,
    kind: str = "intersection",
    links: Sequence[Mapping[str, Any]] | None = None,
    timings: Sequence[Mapping[str, Any]] | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    """Build a traffic signal ``Point`` feature."""
    properties: dict[str, Any] = {
        "object_id": object_id,
        "name": name,
        "kind": kind,
        "links": list(links) if links is not None else [],
    }
    if timings is not None:
        properties["timings"] = list(timings)
    return {
        "type": "Feature",
        "id": object_id,
        "geometry": {"type": "Point", "coordinates": [coordinates[0], coordinates[1]]},
        "properties": properties,
    }


def signal_link(osm_node_id: int, way_ids: Sequence[int]) -> dict[str, Any]:
    """Build one ``links`` entry of a signal."""
    return {
        "osm_node_id": osm_node_id,
        "roads": [{"osm_way_id": way_id} for way_id in way_ids],
    }


def timing(**fields: Any) -> dict[str, Any]:
    """Build a partial ``timings`` entry; every field stays optional."""
    return dict(fields)


def restriction_relation(
    relation_id: int,
    restriction: str,
    *,
    from_way: int | None = None,
    to_way: int | None = None,
    via_node: int | None = None,
    via_way: int | None = None,
    members: Sequence[Member] | None = None,
    tags: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a ``turn_restrictions`` relation.

    Pass ``members`` to control the ordering of roles explicitly, which is how
    the tests cover the real world variance of OSM member order.
    """
    if members is None:
        if via_node is not None:
            via_member: list[Any] = ["via", via_node, 0]
        elif via_way is not None:
            via_member = ["via", via_way, 1]
        else:
            raise ValueError("either via_node or via_way is required")
        members = [["from", from_way, 1], via_member, ["to", to_way, 1]]
    merged_tags: dict[str, Any] = {"type": "restriction", "restriction": restriction}
    if tags is not None:
        merged_tags.update(tags)
    return {
        "id": relation_id,
        "tags": merged_tags,
        "members": [list(member) for member in members],
    }


def feature_collection(
    features: Sequence[Mapping[str, Any]],
    restrictions: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Wrap features and restrictions into a top level FeatureCollection."""
    return {
        "type": "FeatureCollection",
        "features": [dict(feature) for feature in features],
        "turn_restrictions": [dict(relation) for relation in restrictions or ()],
    }


def write_geojson(path: Path, data: Mapping[str, Any]) -> Path:
    """Serialise ``data`` to ``path`` as UTF-8 JSON and return the path."""
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def synthetic_map(
    tmp_path: Path,
    features: Sequence[Mapping[str, Any]],
    restrictions: Sequence[Mapping[str, Any]] | None = None,
    *,
    name: str = "map.geojson",
) -> Path:
    """Write a synthetic FeatureCollection into ``tmp_path``."""
    return write_geojson(tmp_path / name, feature_collection(features, restrictions))