# -*- coding: utf-8 -*-
"""MAP-07: пространственный индекс кандидатов GPS-матчера.

Индекс — это фильтр кандидатов, а не матчер: он обязан возвращать надмножество
рёбер, до которых реальное расстояние <= радиуса, и не менять ни порядок
кандидатов, ни результат ``match_track``.
"""
import json
import math
import os
import random
import sys
import time
import tracemalloc

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.analytics import match as match_module  # noqa: E402
from shiftplan.analytics.match import (EdgeSpatialIndex, _dist_bearing,  # noqa: E402
                                       _edge_candidates, clear_index_cache,
                                       match_track)

RADIUS = 40.0


def _grid(rows=12, cols=10, step_m=50.0, lat0=53.0, lon0=158.6):
    """Небольшой регулярный граф: узлы сетки и горизонтальные рёбра по строкам."""
    dlat = step_m / 111320.0
    dlon = step_m / (111320.0 * math.cos(math.radians(lat0)))
    nodes = [{"id": r * cols + c, "lon": lon0 + c * dlon, "lat": lat0 + r * dlat}
             for r in range(rows) for c in range(cols)]
    edges = []
    for r in range(rows):
        for c in range(cols - 1):
            a = r * cols + c
            edges.append({"id": f"E{a}-{a + 1}", "from_node": a,
                          "to_node": a + 1})
    return nodes, edges


def _nodes_map(nodes):
    return {n["id"]: (float(n["lon"]), float(n["lat"])) for n in nodes}


def _sample_points(nodes, edges, count=40, seed=3, jitter_m=8.0):
    """Точки рядом с рёбрами: у каждой есть заведомо близкое ребро."""
    rng = random.Random(seed)
    by_id = {n["id"]: n for n in nodes}
    points = []
    for i in range(count):
        edge = edges[rng.randrange(len(edges))]
        a, b = by_id[edge["from_node"]], by_id[edge["to_node"]]
        t = rng.random()
        dlat = rng.uniform(-jitter_m, jitter_m) / 111320.0
        dlon = rng.uniform(-jitter_m, jitter_m) / (
            111320.0 * math.cos(math.radians(a["lat"])))
        points.append({"source_point_id": f"P{i}",
                       "lat": a["lat"] + (b["lat"] - a["lat"]) * t + dlat,
                       "lon": a["lon"] + (b["lon"] - a["lon"]) * t + dlon,
                       "heading_deg": rng.choice([None, 0, 90, 180, 270])})
    return points


def test_index_candidates_equal_full_scan():
    """Индекс не меняет список кандидатов: те же рёбра, тот же порядок, те же
    оценки (score/dist/heading_delta)."""
    nodes, edges = _grid()
    graph = {"nodes": nodes, "edges": edges}
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    points = _sample_points(nodes, edges)
    for point in points:
        brute = _edge_candidates(point, edges, nodes_map, RADIUS)
        fast = _edge_candidates(point, edges, nodes_map, RADIUS, index)
        assert brute, "синтетическая точка должна иметь кандидатов"
        assert [(c[1]["id"], c[2], c[3], c[4]) for c in fast] == \
               [(c[1]["id"], c[2], c[3], c[4]) for c in brute]
    # четырёхаргументный вызов остаётся полным перебором (обратная совместимость)
    assert _edge_candidates(points[0], edges, nodes_map, RADIUS)


def test_near_covers_every_edge_within_radius():
    """near() — надмножество: ни одно ребро в радиусе не теряется."""
    nodes, edges = _grid()
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    for point in _sample_points(nodes, edges, count=60, seed=17, jitter_m=30.0):
        near_ids = {e["id"] for e in index.near(point["lat"], point["lon"], RADIUS)}
        for edge in edges:
            a, b = nodes_map[edge["from_node"]], nodes_map[edge["to_node"]]
            dist = _dist_bearing(point["lat"], point["lon"], a, b)[0]
            if dist <= RADIUS:
                assert edge["id"] in near_ids


def test_near_finds_long_edge_crossing_the_window():
    """Ребро с далёкими концами, проходящее рядом с точкой, обязано найтись."""
    nodes = [{"id": 0, "lon": 158.20, "lat": 53.0},
             {"id": 1, "lon": 159.00, "lat": 53.0}]
    edges = [{"id": "LONG", "from_node": 0, "to_node": 1}]
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    point = {"lat": 53.0002, "lon": 158.60}
    assert [e["id"] for e in index.near(point["lat"], point["lon"], RADIUS)] == ["LONG"]
    assert [c[1]["id"] for c in _edge_candidates(point, edges, nodes_map, RADIUS, index)] \
        == ["LONG"]


def test_index_keeps_candidate_order_of_graph():
    """Порядок кандидатов = порядок рёбер в графе (нужно для стабильного
    tie-breaking в match_track)."""
    nodes, edges = _grid(rows=2, cols=6, step_m=20.0)
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    point = {"lat": nodes[0]["lat"], "lon": nodes[0]["lon"] + 0.00005}
    returned = [e["id"] for e in index.near(point["lat"], point["lon"], 60.0)]
    order = [e["id"] for e in edges]
    assert returned == [eid for eid in order if eid in set(returned)]
    assert len(returned) > 1


def test_huge_radius_falls_back_to_full_scan():
    """Аварийный клапан: радиус больше bbox возвращает все рёбра и совпадает с
    полным перебором."""
    nodes, edges = _grid()
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    point = {"lat": nodes[0]["lat"], "lon": nodes[0]["lon"], "heading_deg": 90}
    near_ids = [e["id"] for e in index.near(point["lat"], point["lon"], 500000.0)]
    assert near_ids == [e["id"] for e in edges]
    brute = _edge_candidates(point, edges, nodes_map, 500000.0)
    fast = _edge_candidates(point, edges, nodes_map, 500000.0, index)
    assert [c[1]["id"] for c in fast] == [c[1]["id"] for c in brute]


def _track(points, graph, **profile):
    clear_index_cache()
    try:
        return match_track(points, graph, profile=profile)
    finally:
        clear_index_cache()


def test_match_track_index_equals_brute_force():
    """Полный результат match_track с индексом совпадает с перебором."""
    nodes, edges = _grid(rows=8, cols=8, step_m=60.0)
    graph = {"nodes": nodes, "edges": edges}
    points = []
    for i, point in enumerate(_sample_points(nodes, edges, count=24, seed=5)):
        point = dict(point)
        point["timestamp"] = f"2026-11-23T08:{i // 60:02d}:{i % 60:02d}Z"
        point["speed_kmh"] = 20.0
        points.append(point)
    fast = _track(points, graph)
    brute = _track(points, graph, use_spatial_index=False)
    assert fast["observed_passages"], "смена должна дать хотя бы один проход"
    assert json.dumps(fast, sort_keys=True, ensure_ascii=False) == \
           json.dumps(brute, sort_keys=True, ensure_ascii=False)


def test_index_is_built_once_per_match_track(monkeypatch):
    """Индекс строится один раз на граф, а не на точку и не на вызов."""
    calls = []
    original = match_module.EdgeSpatialIndex

    class CountingIndex(original):
        def __init__(self, *args, **kwargs):
            calls.append(1)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(match_module, "EdgeSpatialIndex", CountingIndex)
    nodes, edges = _grid(rows=8, cols=8, step_m=60.0)
    graph = {"nodes": nodes, "edges": edges}
    points = []
    for i, point in enumerate(_sample_points(nodes, edges, count=30, seed=7)):
        point = dict(point)
        point["timestamp"] = f"2026-11-23T08:{i // 60:02d}:{i % 60:02d}Z"
        points.append(point)
    clear_index_cache()
    try:
        match_track(points, graph)
        assert len(calls) == 1
        # повторный прогон по тому же объекту графа берёт индекс из кэша
        match_track(points, graph)
        assert len(calls) == 1
        # другой граф — свой индекс
        other_nodes, other_edges = _grid(rows=3, cols=3, step_m=60.0, lat0=53.2)
        match_track(points[:2], {"nodes": other_nodes, "edges": other_edges})
        assert len(calls) == 2
        # отключённый индекс не строит его вовсе
        match_track(points, graph, profile={"use_spatial_index": False})
        assert len(calls) == 2
    finally:
        clear_index_cache()


def test_edges_with_unknown_nodes_are_skipped():
    """Ребро с неизвестным узлом не ломает построение индекса и не попадает в
    кандидаты (матчить его всё равно нельзя)."""
    nodes = [{"id": 0, "lon": 158.6, "lat": 53.0},
             {"id": 1, "lon": 158.601, "lat": 53.0}]
    edges = [{"id": "OK", "from_node": 0, "to_node": 1},
             {"id": "BROKEN", "from_node": 0, "to_node": 99}]
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    assert index.stats()["skipped_edges"] == 1
    point = {"lat": 53.0, "lon": 158.6005}
    assert [e["id"] for e in index.near(point["lat"], point["lon"], RADIUS)] == ["OK"]


def test_index_query_stays_local():
    """Запрос читает окно вокруг точки, а не весь граф."""
    nodes, edges = _grid(rows=40, cols=40, step_m=40.0)
    nodes_map = _nodes_map(nodes)
    index = EdgeSpatialIndex(edges, nodes_map)
    point = {"lat": nodes[0]["lat"] + 0.001, "lon": nodes[0]["lon"] + 0.001}
    near = index.near(point["lat"], point["lon"], RADIUS)
    assert 0 < len(near) < len(edges) * 0.1
    assert index.stats()["cells"] > 0


# ---------------------------------------------------------------------------
# Бенчмарк MAP-07: 81k рёбер / 100 точек.
#
# Замер на машине разработки (Windows, Python 3.13, CPython), 81 029 рёбер:
#   match_track, холодный кэш (включая построение индекса): 0.23 с
#   match_track, тёплый кэш (тот же объект графа):          0.07 с
#   построение индекса:                                     0.19 с
#   полный перебор на тех же данных:                        ~9 с
#   память индекса:                                          4.4 МБ (пик 13.7 МБ)
# Порог ниже взят с запасом на медленный CI (более чем 10x).
# ---------------------------------------------------------------------------
BENCH_BUDGET_S = 3.0


def _bench_graph(rows=271, cols=300, step_m=30.0, lat0=53.0, lon0=158.6):
    """271 x 300 узлов, шаг 30 м -> 81 029 рёбер (~81k)."""
    dlat = step_m / 111320.0
    dlon = step_m / (111320.0 * math.cos(math.radians(lat0)))
    nodes = [{"id": r * cols + c, "lon": lon0 + c * dlon, "lat": lat0 + r * dlat}
             for r in range(rows) for c in range(cols)]
    edges = [{"id": f"E{r * cols + c}", "from_node": r * cols + c,
              "to_node": r * cols + c + 1}
             for r in range(rows) for c in range(cols - 1)]
    return nodes, edges


def _bench_points(rows=271, cols=300, step_m=30.0, lat0=53.0, lon0=158.6,
                  count=100):
    dlat = step_m / 111320.0
    dlon = step_m / (111320.0 * math.cos(math.radians(lat0)))
    points = []
    for i in range(count):
        r, c = (i * 37) % rows, (i * 53) % cols
        points.append({"source_point_id": f"P{i}",
                       "timestamp": f"2026-11-23T08:{i // 60:02d}:{i % 60:02d}Z",
                       "lat": lat0 + r * dlat + 0.00003,
                       "lon": lon0 + c * dlon + 0.00002,
                       "speed_kmh": 20.0, "heading_deg": 90.0})
    return points


def test_benchmark_81k_edges_100_points():
    nodes, edges = _bench_graph()
    points = _bench_points()
    assert len(edges) >= 81000
    graph = {"nodes": nodes, "edges": edges}
    clear_index_cache()
    try:
        started = time.perf_counter()
        matched = match_track(points, graph)
        elapsed = time.perf_counter() - started
        # индекс уже построен: второй прогон меряет только матчинг точек
        started = time.perf_counter()
        match_track(points, graph)
        warm = time.perf_counter() - started
    finally:
        clear_index_cache()
    passages = matched["observed_passages"]
    assert len(passages) == len(points), "каждая точка бенчмарка должна матчиться"
    assert sum(f["matched_points"] for f in matched["fragments"]) == len(points)
    assert elapsed < BENCH_BUDGET_S, (
        f"MAP-07: {len(points)} точек на {len(edges)} рёбрах за {elapsed:.2f} с "
        f"(порог {BENCH_BUDGET_S} с, тёплый прогон {warm:.2f} с)")


def test_index_memory_is_bounded():
    """Индекс не раздувает память: на 81k рёбер это единицы мегабайт."""
    nodes, edges = _bench_graph()
    nodes_map = _nodes_map(nodes)
    tracemalloc.start()
    try:
        index = EdgeSpatialIndex(edges, nodes_map)
        current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    stats = index.stats()
    assert stats["edges"] == len(edges)
    assert stats["registrations"] >= len(edges)
    assert stats["long_edges"] == 0
    assert peak < 64 * 1024 * 1024, f"пик памяти индекса {peak / 1e6:.1f} МБ"
    # сам индекс — небольшая структура: ячейки + целочисленные ссылки
    assert current < 32 * 1024 * 1024
