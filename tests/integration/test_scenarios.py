"""End-to-end scenario tests for the demo API and city plan generator.

    PYTHONPATH=src python -m pytest tests/integration/test_scenarios.py -v

The API suite runs the FastAPI app in-process via ``TestClient`` and exercises
valid plans, extreme fleets, bad payloads, graph viewport queries and the GPS
demo. ``GeneratorScenarios`` keeps testing the canonical demo generator.
"""

from __future__ import annotations

import math
import os
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import make_demo_routes as generator  # noqa: E402  # pyright: ignore[reportMissingImports]

from shiftplan.api.app import create_app  # noqa: E402


def distance_m(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    dx = (b[0] - a[0]) * 111_320 * math.cos(lat)
    dy = (b[1] - a[1]) * 111_320
    return math.hypot(dx, dy)


def end_point(segment):
    geometry = segment["geometry"]
    if geometry["type"] == "LineString":
        return geometry["coordinates"][-1]
    return geometry["coordinates"]


def point_of(segment):
    geometry = segment["geometry"]
    if geometry["type"] == "LineString":
        return geometry["coordinates"][0]
    return geometry["coordinates"]


class TestApiScenarios:
    @classmethod
    def setup_class(cls):
        cls.client = TestClient(create_app())

    @classmethod
    def teardown_class(cls):
        cls.client.close()

    def request(self, method, path, body=None):
        if body is None:
            response = self.client.request(method, path)
        else:
            response = self.client.request(method, path, json=body)
        return response.status_code, response.json()

    def build(self, **payload):
        payload.setdefault("contractor_id", "mup")
        return self.request("POST", "/api/plans/build", payload)

    # ------------------------------------------------------------- invariants
    def assert_plan(self, plan, plows=None, loaders=None, trucks=None):
        vehicles = plan["vehicles"]
        depot = plan["depot"]
        dump = plan["dump"]
        assert vehicles
        assert "polygon" in dump
        assert len(dump["polygon"]) >= 4

        classes = {}
        for vehicle in vehicles:
            classes[vehicle["class"]] = classes.get(vehicle["class"], 0) + 1
            timeline = vehicle["timeline"]
            assert timeline, vehicle["id"]
            assert timeline[0]["start_s"] == pytest.approx(0.0, abs=1e-6)
            assert distance_m(end_point(timeline[-1]), [depot["lon"], depot["lat"]]) < 2.0, vehicle[
                "id"
            ]
            for first, second in zip(timeline, timeline[1:]):
                assert first["end_s"] <= second["start_s"] + 1e-6

        if plows is not None:
            assert classes.get("plow") == plows
        if loaders is not None:
            assert classes.get("loader") == loaders
        if trucks is not None:
            assert classes.get("truck") == trucks

        truck_vehicles = [v for v in vehicles if v["class"] == "truck"]
        loader_vehicles = [v for v in vehicles if v["class"] == "loader"]
        for truck in truck_vehicles:
            dumps = [s for s in truck["timeline"] if s["kind"] == "dump"]
            assert len(dumps) == plan["meta"]["truck_cycles"], truck["id"]
            for item in dumps:
                assert distance_m(point_of(item), [dump["lon"], dump["lat"]]) < 1.0

        loader_loads = [s for v in loader_vehicles for s in v["timeline"] if s["kind"] == "load"]
        assert loader_loads
        truck_loads = [s for v in truck_vehicles for s in v["timeline"] if s["kind"] == "load"]
        for load in loader_loads:
            here = point_of(load)
            synced = any(
                distance_m(here, point_of(item)) < 1.0
                and item["start_s"] < load["end_s"] - 1e-6
                and item["end_s"] > load["start_s"] + 1e-6
                for item in truck_loads
            )
            assert synced, "loader load without a truck at the same point"

    # --------------------------------------------------------------- happy path
    def test_health_and_contractors(self):
        status, payload = self.request("GET", "/api/health")
        assert status == 200
        assert payload["status"] == "ok"

        status, payload = self.request("GET", "/api/contractors")
        assert status == 200
        contractors = payload["contractors"]
        assert len(contractors) == 3
        for contractor in contractors:
            assert len(contractor["district"]) == 4
            west, south, east, north = contractor["district"]
            assert west < east
            assert south < north

    def test_build_each_contractor(self):
        for contractor_id in ("mup", "dorservice", "snegov"):
            status, payload = self.build(contractor_id=contractor_id, snow_cm=8)
            assert status == 200, payload
            plan = payload["plan"]
            self.assert_plan(plan)
            assert "gps" in payload["analytics"]
            assert payload["analytics"]["gps"]
            assert payload["analytics"]["deviations"]
            deviation = payload["analytics"]["deviations"][0]
            assert deviation["reason"] == "wrong_street"
            assert len(deviation["geometry"]) > 2

    def test_snow_changes_trips_and_duration(self):
        status, low = self.build(snow_cm=2)
        assert status == 200
        status, mild = self.build(snow_cm=8)
        assert status == 200
        status, heavy = self.build(snow_cm=24)
        assert status == 200

        low_plan, mild_plan, heavy_plan = low["plan"], mild["plan"], heavy["plan"]
        assert low_plan["meta"]["truck_cycles"] <= mild_plan["meta"]["truck_cycles"]
        assert mild_plan["meta"]["truck_cycles"] <= heavy_plan["meta"]["truck_cycles"]
        assert low_plan["meta"]["passes"] < heavy_plan["meta"]["passes"]

        def max_end(plan):
            return max(v["timeline"][-1]["end_s"] for v in plan["vehicles"])

        assert max_end(low_plan) < max_end(mild_plan)
        assert max_end(mild_plan) < max_end(heavy_plan)

    def test_one_plow_and_hundred_trucks(self):
        status, payload = self.build(plows=1, loaders=2, trucks=100, snow_cm=8)
        assert status == 200, payload
        self.assert_plan(payload["plan"], plows=1, loaders=2, trucks=100)
        assert len(payload["plan"]["vehicles"]) == 103

    def test_low_snow_single_trip(self):
        status, payload = self.build(snow_cm=1)
        assert status == 200
        assert payload["plan"]["meta"]["truck_cycles"] == 1
        assert payload["plan"]["meta"]["passes"] == 1

    def test_graph_viewport(self):
        status, payload = self.request(
            "GET",
            "/api/maps/graph_city_data.js?format=geojson"
            "&bbox=158.55,53.00,158.65,53.05&max_edges=1&priority_max=2",
        )
        assert status == 200
        assert len(payload["features"]) == 1
        assert payload["truncated"]
        assert all(f["geometry"]["type"] == "LineString" for f in payload["features"])

        status, payload = self.request(
            "GET",
            "/api/maps/graph_city_data.js?format=geojson"
            "&bbox=158.63,53.00,158.67,53.04&max_edges=5000&nodes=1",
        )
        assert status == 200
        assert any(f["geometry"]["type"] == "Point" for f in payload["features"])

    def test_demo_endpoints(self):
        status, payload = self.request("GET", "/api/plans/demo")
        assert status == 200
        assert payload["plan"]["vehicles"]
        status, payload = self.request("GET", "/api/analytics/demo")
        assert status == 200
        assert payload["demo"]["gps"]

    # ------------------------------------------------------------------- errors
    def test_bad_payloads(self):
        cases = [
            ({}, 404),
            ({"contractor_id": "nope"}, 404),
            ({"contractor_id": "mup", "bbox": [158.6, 53.0, 158.62]}, 400),
            ({"contractor_id": "mup", "bbox": [158.72, 53.06, 158.60, 53.0]}, 400),
            ({"contractor_id": "mup", "bbox": [0, 0, 1, 1]}, 422),
            ({"contractor_id": "mup", "snow_cm": "толстый"}, 400),
            ({"contractor_id": "mup", "plows": 0}, 400),
            ({"contractor_id": "mup", "plows": 51}, 400),
            ({"contractor_id": "mup", "trucks": 0}, 400),
            ({"contractor_id": "mup", "trucks": 201}, 400),
            # T3.2: loaders=0 — невалидный запрос (400), а не 422 из движка.
            ({"contractor_id": "mup", "loaders": 0, "trucks": 4}, 400),
            ({"contractor_id": "mup", "ways_per_plow": 0}, 400),
            ({"contractor_id": "mup", "ways_per_plow": 21}, 400),
        ]
        for body, expected in cases:
            status, _ = self.request("POST", "/api/plans/build", body)
            assert status == expected, body

    def test_bad_graph_query(self):
        for query in (
            "?format=geojson&bbox=1,2,3",
            "?format=geojson&bbox=158.72,53.06,158.60,53.0",
            "?format=geojson&bbox=158.6,53.0,158.62,53.02&simplify=abc",
        ):
            status, _ = self.request("GET", "/api/maps/graph_city_data.js" + query)
            assert status == 400, query


class TestGeneratorScenarios:
    @classmethod
    def setup_class(cls):
        cls.graph = generator.load_graph(generator.DEFAULT_GRAPH)
        cls.bbox = [158.60, 53.00, 158.72, 53.06]

    def test_snow_profile_monotonic(self):
        values = [generator.snow_profile(cm) for cm in (0, 4, 8, 16, 24, 40, 1000)]
        for low, high in zip(values, values[1:]):
            assert low["truck_cycles"] <= high["truck_cycles"]
            assert low["passes"] <= high["passes"]
            assert low["load_s"] <= high["load_s"]
            assert low["dump_s"] <= high["dump_s"]
        assert values[-1]["truck_cycles"] <= 6
        assert values[-1]["snow_cm"] <= 60.0

    def test_empty_district_fails(self):
        with pytest.raises(SystemExit):
            generator.build_plan(self.graph, 1, 1, 1, 1, bbox=[0, 0, 0.1, 0.1])

    def test_one_plow_one_truck(self):
        plan = generator.build_plan(self.graph, 1, 1, 1, 1, bbox=self.bbox, snow_cm=8)
        assert len(plan["vehicles"]) == 3
        assert plan["vehicles"][1]["class"] == "loader"
        assert plan["vehicles"][2]["class"] == "truck"

    def test_invalid_counts(self):
        for args in (
            (0, 1, 1, 1),
            (1, 0, 1, 1),
            (1, 1, 0, 1),
            (51, 1, 1, 1),
            (1, 1, 201, 1),
            (1, 1, 1, 0),
        ):
            with pytest.raises(SystemExit):
                generator.build_plan(self.graph, *args, bbox=self.bbox)
