# -*- coding: utf-8 -*-
"""End-to-end scenario tests for the demo API and city plan generator.

Runs with the stdlib only:

    py -3 tests/backend/test_scenarios.py -v

The suite starts the real HTTP API in a background thread and exercises valid
plans, extreme fleets, bad payloads, graph viewport queries and the GPS demo.
"""
import json
import math
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend", "api"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import server as api_server  # noqa: E402
import make_demo_routes as generator  # noqa: E402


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


class ApiScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = api_server.make_server("127.0.0.1", 0)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def request(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8")
            error.close()
            return error.code, json.loads(body)

    def build(self, **payload):
        payload.setdefault("contractor_id", "mup")
        return self.request("POST", "/api/plans/build", payload)

    # ------------------------------------------------------------- invariants
    def assert_plan(self, plan, plows=None, loaders=None, trucks=None):
        vehicles = plan["vehicles"]
        depot = plan["depot"]
        dump = plan["dump"]
        self.assertTrue(vehicles)
        self.assertIn("polygon", dump)
        self.assertGreaterEqual(len(dump["polygon"]), 4)

        classes = {}
        for vehicle in vehicles:
            classes[vehicle["class"]] = classes.get(vehicle["class"], 0) + 1
            timeline = vehicle["timeline"]
            self.assertTrue(timeline, vehicle["id"])
            self.assertAlmostEqual(timeline[0]["start_s"], 0.0, places=6)
            self.assertLess(
                distance_m(end_point(timeline[-1]), [depot["lon"], depot["lat"]]),
                2.0,
                vehicle["id"],
            )
            for first, second in zip(timeline, timeline[1:]):
                self.assertLessEqual(first["end_s"], second["start_s"] + 1e-6)

        if plows is not None:
            self.assertEqual(classes.get("plow"), plows)
        if loaders is not None:
            self.assertEqual(classes.get("loader"), loaders)
        if trucks is not None:
            self.assertEqual(classes.get("truck"), trucks)

        truck_vehicles = [v for v in vehicles if v["class"] == "truck"]
        loader_vehicles = [v for v in vehicles if v["class"] == "loader"]
        for truck in truck_vehicles:
            dumps = [s for s in truck["timeline"] if s["kind"] == "dump"]
            self.assertEqual(len(dumps), plan["meta"]["truck_cycles"], truck["id"])
            for item in dumps:
                self.assertLess(
                    distance_m(point_of(item), [dump["lon"], dump["lat"]]), 1.0
                )

        loader_loads = [s for v in loader_vehicles for s in v["timeline"]
                        if s["kind"] == "load"]
        self.assertTrue(loader_loads)
        truck_loads = [s for v in truck_vehicles for s in v["timeline"]
                       if s["kind"] == "load"]
        for load in loader_loads:
            here = point_of(load)
            synced = any(
                distance_m(here, point_of(item)) < 1.0
                and item["start_s"] < load["end_s"] - 1e-6
                and item["end_s"] > load["start_s"] + 1e-6
                for item in truck_loads
            )
            self.assertTrue(synced, "loader load without a truck at the same point")

    # --------------------------------------------------------------- happy path
    def test_health_and_contractors(self):
        status, payload = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")

        status, payload = self.request("GET", "/api/contractors")
        self.assertEqual(status, 200)
        contractors = payload["contractors"]
        self.assertEqual(len(contractors), 3)
        for contractor in contractors:
            self.assertEqual(len(contractor["district"]), 4)
            west, south, east, north = contractor["district"]
            self.assertLess(west, east)
            self.assertLess(south, north)

    def test_build_each_contractor(self):
        for contractor_id in ("mup", "dorservice", "snegov"):
            status, payload = self.build(contractor_id=contractor_id, snow_cm=8)
            self.assertEqual(status, 200, payload)
            plan = payload["plan"]
            self.assert_plan(plan)
            self.assertIn("gps", payload["analytics"])
            self.assertTrue(payload["analytics"]["gps"])
            self.assertTrue(payload["analytics"]["deviations"])
            deviation = payload["analytics"]["deviations"][0]
            self.assertEqual(deviation["reason"], "wrong_street")
            self.assertGreater(len(deviation["geometry"]), 2)

    def test_snow_changes_trips_and_duration(self):
        status, low = self.build(snow_cm=2)
        self.assertEqual(status, 200)
        status, mild = self.build(snow_cm=8)
        self.assertEqual(status, 200)
        status, heavy = self.build(snow_cm=24)
        self.assertEqual(status, 200)

        low_plan, mild_plan, heavy_plan = low["plan"], mild["plan"], heavy["plan"]
        self.assertLessEqual(low_plan["meta"]["truck_cycles"],
                             mild_plan["meta"]["truck_cycles"])
        self.assertLessEqual(mild_plan["meta"]["truck_cycles"],
                             heavy_plan["meta"]["truck_cycles"])
        self.assertLess(low_plan["meta"]["passes"], heavy_plan["meta"]["passes"])

        def max_end(plan):
            return max(v["timeline"][-1]["end_s"] for v in plan["vehicles"])

        self.assertLess(max_end(low_plan), max_end(mild_plan))
        self.assertLess(max_end(mild_plan), max_end(heavy_plan))

    def test_one_plow_and_hundred_trucks(self):
        status, payload = self.build(plows=1, loaders=2, trucks=100, snow_cm=8)
        self.assertEqual(status, 200, payload)
        self.assert_plan(payload["plan"], plows=1, loaders=2, trucks=100)
        self.assertEqual(len(payload["plan"]["vehicles"]), 103)

    def test_low_snow_single_trip(self):
        status, payload = self.build(snow_cm=1)
        self.assertEqual(status, 200)
        self.assertEqual(payload["plan"]["meta"]["truck_cycles"], 1)
        self.assertEqual(payload["plan"]["meta"]["passes"], 1)

    def test_graph_viewport(self):
        status, payload = self.request(
            "GET",
            "/api/maps/graph_city_data.js?format=geojson"
            "&bbox=158.55,53.00,158.65,53.05&max_edges=1&priority_max=2",
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["features"]), 1)
        self.assertTrue(payload["truncated"])
        self.assertTrue(all(f["geometry"]["type"] == "LineString"
                            for f in payload["features"]))

        status, payload = self.request(
            "GET",
            "/api/maps/graph_city_data.js?format=geojson"
            "&bbox=158.63,53.00,158.67,53.04&max_edges=5000&nodes=1",
        )
        self.assertEqual(status, 200)
        self.assertTrue(any(f["geometry"]["type"] == "Point"
                            for f in payload["features"]))

    def test_demo_endpoints(self):
        status, payload = self.request("GET", "/api/plans/demo")
        self.assertEqual(status, 200)
        self.assertTrue(payload["plan"]["vehicles"])
        status, payload = self.request("GET", "/api/analytics/demo")
        self.assertEqual(status, 200)
        self.assertTrue(payload["demo"]["gps"])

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
            ({"contractor_id": "mup", "loaders": 0, "trucks": 4}, 422),
            ({"contractor_id": "mup", "ways_per_plow": 0}, 400),
            ({"contractor_id": "mup", "ways_per_plow": 21}, 400),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                status, _ = self.request("POST", "/api/plans/build", body)
                self.assertEqual(status, expected, body)

    def test_bad_graph_query(self):
        for query in (
            "?format=geojson&bbox=1,2,3",
            "?format=geojson&bbox=158.72,53.06,158.60,53.0",
            "?format=geojson&bbox=158.6,53.0,158.62,53.02&simplify=abc",
        ):
            status, _ = self.request("GET", "/api/maps/graph_city_data.js" + query)
            self.assertEqual(status, 400, query)


class GeneratorScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = generator.load_graph(generator.DEFAULT_GRAPH)
        cls.bbox = [158.60, 53.00, 158.72, 53.06]

    def test_snow_profile_monotonic(self):
        values = [generator.snow_profile(cm) for cm in (0, 4, 8, 16, 24, 40, 1000)]
        for low, high in zip(values, values[1:]):
            self.assertLessEqual(low["truck_cycles"], high["truck_cycles"])
            self.assertLessEqual(low["passes"], high["passes"])
            self.assertLessEqual(low["load_s"], high["load_s"])
            self.assertLessEqual(low["dump_s"], high["dump_s"])
        self.assertLessEqual(values[-1]["truck_cycles"], 6)
        self.assertLessEqual(values[-1]["snow_cm"], 60.0)

    def test_empty_district_fails(self):
        with self.assertRaises(SystemExit):
            generator.build_plan(self.graph, 1, 1, 1, 1, bbox=[0, 0, 0.1, 0.1])

    def test_one_plow_one_truck(self):
        plan = generator.build_plan(self.graph, 1, 1, 1, 1, bbox=self.bbox,
                                    snow_cm=8)
        self.assertEqual(len(plan["vehicles"]), 3)
        self.assertEqual(plan["vehicles"][1]["class"], "loader")
        self.assertEqual(plan["vehicles"][2]["class"], "truck")

    def test_invalid_counts(self):
        for args in ((0, 1, 1, 1), (1, 0, 1, 1), (1, 1, 0, 1),
                     (51, 1, 1, 1), (1, 1, 201, 1), (1, 1, 1, 0)):
            with self.subTest(args=args):
                with self.assertRaises(SystemExit):
                    generator.build_plan(self.graph, *args, bbox=self.bbox)


if __name__ == "__main__":
    unittest.main(verbosity=2)
