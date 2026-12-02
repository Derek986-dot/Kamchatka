"""Offline tests for the GeoJSON, CSV and GPX route exporters."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from kamchatka.export import (
    CSV_HEADER,
    GPX_NAMESPACE,
    RouteStep,
    StepKind,
    VehicleRoute,
    coerce_routes,
    to_csv_text,
    to_feature_collection,
    to_gpx_text,
    write_csv,
    write_geojson,
    write_gpx_files,
)
from kamchatka.model import TravelMode
from kamchatka.run import RunStep

START = (37.0, 48.0)
JOINT = (37.001, 48.0)
END = (37.002, 48.0)
HHMM = re.compile(r"\d{2}:\d{2}")


def _work_step() -> RouteStep:
    return RouteStep(
        vehicle="v1",
        order=1,
        kind=StepKind.WORK,
        way_id=10,
        from_vertex=0,
        to_vertex=1,
        length_m=120.0,
        start_s=0.0,
        end_s=600.0,
        geometry=(START, JOINT),
        task_id="field-1",
    )


def _deadhead_step() -> RouteStep:
    return RouteStep(
        vehicle="v1",
        order=2,
        kind=StepKind.DEADHEAD,
        way_id=10,
        from_vertex=1,
        to_vertex=2,
        length_m=80.0,
        start_s=600.0,
        end_s=900.0,
        geometry=(JOINT, END),
    )


def _route() -> VehicleRoute:
    return VehicleRoute(vehicle_id="v1", steps=(_work_step(), _deadhead_step()))


def test_geojson_feature_collection() -> None:
    collection = to_feature_collection(_route())

    assert collection["type"] == "FeatureCollection"
    features = collection["features"]
    assert len(features) == 2
    for feature in features:
        assert feature["type"] == "Feature"
        assert feature["geometry"]["type"] == "LineString"
        coordinates = feature["geometry"]["coordinates"]
        assert len(coordinates) == 2
        properties = feature["properties"]
        assert properties["vehicle"] == "v1"
        assert properties["kind"] in {"work", "deadhead"}
        assert isinstance(properties["order"], int)
        assert "length_m" in properties
        assert "edge_or_field_id" in properties

    assert [feature["properties"]["order"] for feature in features] == [1, 2]
    assert {feature["properties"]["kind"] for feature in features} == {"work", "deadhead"}


def test_csv_header_rows_and_times() -> None:
    text = to_csv_text(_route())
    lines = text.splitlines()

    assert lines[0] == "vehicle,step,kind,start_time,end_time,length_m,edge_or_field_id"
    assert tuple(lines[0].split(",")) == CSV_HEADER
    assert len(lines) == 1 + 2

    for line in lines[1:]:
        fields = line.split(",")
        assert len(fields) == len(CSV_HEADER)
        assert HHMM.fullmatch(fields[3])
        assert HHMM.fullmatch(fields[4])

    assert lines[1].split(",")[3:5] == ["00:00", "00:10"]
    assert lines[2].split(",")[3:5] == ["00:10", "00:15"]


def test_gpx_track_and_points() -> None:
    text = to_gpx_text(_route())
    root = ET.fromstring(text)
    namespace = {"gpx": GPX_NAMESPACE}

    tracks = root.findall("gpx:trk", namespace)
    assert len(tracks) == 1
    name = tracks[0].find("gpx:name", namespace)
    assert name is not None
    assert name.text == "v1"

    points = tracks[0].findall("gpx:trkseg/gpx:trkpt", namespace)
    assert len(points) == 3
    assert [point.attrib["lon"] for point in points] == [
        "37.0000000",
        "37.0010000",
        "37.0020000",
    ]
    assert [point.attrib["lat"] for point in points] == [
        "48.0000000",
        "48.0000000",
        "48.0000000",
    ]


def test_coerce_run_steps_with_resolver() -> None:
    steps = (
        RunStep(
            way_id=10,
            from_vertex=0,
            to_vertex=1,
            mode=TravelMode.SERVICE,
            task_id="t1",
            distance_m=120.0,
            duration_s=600.0,
        ),
        RunStep(
            way_id=10,
            from_vertex=1,
            to_vertex=2,
            mode=TravelMode.TRANSIT,
            task_id=None,
            distance_m=80.0,
            duration_s=300.0,
        ),
    )
    geometry = {(0, 1): (START, JOINT), (1, 2): (JOINT, END)}

    def resolver(way_id: int, from_vertex: int, to_vertex: int) -> tuple:
        assert way_id == 10
        return geometry[(from_vertex, to_vertex)]

    routes = coerce_routes(steps, vehicle_id="v2", resolver=resolver)

    assert len(routes) == 1
    route = routes[0]
    assert route.vehicle_id == "v2"
    assert [step.kind for step in route.steps] == [StepKind.WORK, StepKind.DEADHEAD]
    assert [step.order for step in route.steps] == [1, 2]
    assert route.steps[0].start_s == 0.0
    assert route.steps[1].start_s == 600.0
    assert len(route.coordinates()) == 3


def test_disk_writers(tmp_path: Path) -> None:
    route = _route()

    csv_path = write_csv(route, tmp_path / "route.csv")
    assert csv_path.read_text(encoding="utf-8").splitlines()[0] == ",".join(CSV_HEADER)

    geojson_path = write_geojson(route, tmp_path / "route.geojson")
    assert geojson_path.read_text(encoding="utf-8").startswith("{")

    gpx_paths = write_gpx_files((route,), tmp_path / "tracks")
    assert len(gpx_paths) == 1
    assert gpx_paths[0].name == "v1.gpx"
    root = ET.fromstring(gpx_paths[0].read_text(encoding="utf-8"))
    assert root.tag == f"{{{GPX_NAMESPACE}}}gpx"
