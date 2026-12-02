"""T3.5: the demo plan and the demo GPS traces cannot drift apart."""

import json
from pathlib import Path

from shiftplan.services import demo

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "data" / "examples"


def _load(name):
    with open(EXAMPLES / name, encoding="utf-8") as stream:
        return json.load(stream)


def test_demo_artifacts_share_graph_version():
    plan = _load("demo_plan_city.json")
    gps = _load("demo_gps_city.json")
    current = demo.graph_version(str(demo.DEFAULT_GRAPH))

    assert plan["meta"]["graph_version"] == current
    assert gps["graph_version"] == current
    assert plan["meta"]["graph_version"] == gps["graph_version"]


def test_demo_artifacts_share_generated_at():
    plan = _load("demo_plan_city.json")
    gps = _load("demo_gps_city.json")

    assert plan["meta"]["generated_at"]
    assert plan["meta"]["generated_at"] == gps["generated_at"]
