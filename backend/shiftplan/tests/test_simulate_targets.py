# -*- coding: utf-8 -*-
"""ALG-06: целевые рёбра калибровки не привязаны к demo-графу."""
import json
import os
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.simulator import simulate  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "examples",
                                      "input.json"))


def _problem(edges, meta=None):
    return SimpleNamespace(meta=meta or {}, edges=edges)


def test_demo_graph_uses_demo_targets():
    with open(INPUT, encoding="utf-8") as f:
        data = json.load(f)
    ids, source = simulate.resolve_target_edges(
        SimpleNamespace(meta=data["meta"], edges=data["edges"]))
    assert source == "demo"
    assert ids == ["E1", "E2", "I1", "I2"]


def test_explicit_beats_meta_and_demo():
    p = _problem([{"id": "A", "slope_pct": 1}, {"id": "B", "slope_pct": 9}],
                 meta={"target_edges": ["A"]})
    assert simulate.resolve_target_edges(p, ["B"]) == (["B"], "explicit")


def test_meta_beats_demo():
    p = _problem([{"id": "E1", "slope_pct": 4}, {"id": "X", "slope_pct": 8}],
                 meta={"target_edges": ["X"]})
    assert simulate.resolve_target_edges(p) == (["X"], "meta")


def test_generic_graph_falls_back_to_slope():
    p = _problem([{"id": "flat", "slope_pct": 0},
                  {"id": "hill", "slope_pct": 7},
                  {"id": "hill2", "slope_pct": 4}])
    ids, source = simulate.resolve_target_edges(p)
    assert source == "slope"
    assert ids == ["hill", "hill2"]


def test_generic_graph_without_hills_is_explicit_about_empty():
    ids, source = simulate.resolve_target_edges(
        _problem([{"id": "flat", "slope_pct": 0}]))
    assert (ids, source) == ([], "slope")


def test_vary_day_keeps_target_edges_required():
    with open(INPUT, encoding="utf-8") as f:
        base = json.load(f)
    data, _info = simulate.vary_day(base, "seed:day", ("E1", "I1"))
    by_id = {e["id"]: e for e in data["edges"]}
    assert by_id["E1"].get("required", True)
    assert by_id["I1"].get("required", True)
    # исходный вход не мутирован
    assert {e["id"]: e for e in base["edges"]}["E1"].get("required", True)
