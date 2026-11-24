# -*- coding: utf-8 -*-
"""Проверки адаптера городской карты (shiftplan.city_map) и компактной
матрицы HGS на направленном графе с транзитным промежуточным узлом.

Граф-фикстура (id узлов строками, как в road_graph_project):

    1 == 2        way 100: двусторонняя, lanes=2, по полосе направление
    |    |        way 200: 2>7>3 транзитный коридор (7 -- транзитный узел,
    7<---|        не конец ни одной задачи/базы)
    |    v        way 300: 3>4 односторонняя (задача)
    3 --> 4       way 400: 4>5 односторонняя (задача)
    |     |       way 500: 5==6 общая однополосная (lanes_dir 1/0)
    8 <-- 7       way 600: 5>1 односторонняя (возврат)
    |             way 700: 7>8 односторонняя в тупик (обратная недостижимость)
    1 --> 9       way 800: узкая (2.4 м) -- габаритный допуск

Плуг П-01: старт/финиш 1, габарит 2.0, отвал 3.0, зазор 0.5.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.normpath(os.path.join(ROOT, "..", "..", "data"))
sys.path.insert(0, ROOT)

from shiftplan.city_map import (  # noqa: E402
    CityMapError, build_shiftplan_input, load_city_graph, load_scenario,
    load_signals, main as city_main, validate_city_graph,
)
from shiftplan.model import Problem, load_problem  # noqa: E402
from shiftplan.router import Router, build_routers  # noqa: E402
from shiftplan.plows import build_tasks  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402
from shiftplan.hgs_plows import build_hgs_instance  # noqa: E402

REQUIRED_IDS = ["100:1>2", "100:2>1", "300:3>4", "400:4>5",
                "500:5>6", "500:6>5", "700:7>8", "800:1>9"]


def _e(way, u, v, *, oneway, lanes, lanes_dir, width, length=100.0,
       slope=0.0, priority=3, geometry=None):
    return {
        "way_id": way, "id": f"{way}:{u}>{v}", "u": str(u), "v": str(v),
        "oneway": oneway, "lanes": lanes, "lanes_dir": lanes_dir,
        "lanes_source": "osm", "width_m": width, "length_m": length,
        "slope_pct": slope, "priority": priority,
        "geometry": geometry if geometry is not None
        else [[158.6 + 0.001 * u, 53.0], [158.6 + 0.001 * v, 53.0]],
    }


def city_graph():
    nodes = [{"id": str(i), "lon": 158.6 + 0.001 * i, "lat": 53.0}
             for i in range(1, 10)]
    edges = [
        _e("100", 1, 2, oneway=False, lanes=2, lanes_dir=1, width=6.0),
        _e("100", 2, 1, oneway=False, lanes=2, lanes_dir=1, width=6.0),
        _e("200", 2, 7, oneway=True, lanes=1, lanes_dir=1, width=5.0),
        _e("200", 7, 3, oneway=True, lanes=1, lanes_dir=1, width=5.0),
        _e("300", 3, 4, oneway=True, lanes=1, lanes_dir=1, width=4.0,
           slope=4.0, priority=1),
        _e("400", 4, 5, oneway=True, lanes=1, lanes_dir=1, width=4.0),
        _e("500", 5, 6, oneway=False, lanes=1, lanes_dir=1, width=4.5),
        _e("500", 6, 5, oneway=False, lanes=1, lanes_dir=0, width=4.5),
        _e("600", 5, 1, oneway=True, lanes=1, lanes_dir=1, width=4.0),
        _e("700", 7, 8, oneway=True, lanes=1, lanes_dir=1, width=4.0),
        _e("800", 1, 9, oneway=True, lanes=1, lanes_dir=1, width=2.4),
    ]
    return {"meta": {"name": "tiny city", "source": "test"},
            "nodes": nodes, "edges": edges}


def scenario():
    return {
        "meta": {"name": "tiny scenario", "priority_weights": {"1": 10.0,
                 "3": 1.0}, "clearance_m": 0.5, "snow_cm": 8.0},
        "vehicles": {
            "plows": [{"id": "П-01", "blade_width_m": 3.0, "width_m": 2.0,
                       "v_work_kmh": 15.0, "v_empty_kmh": 60.0,
                       "snow_ref_cm": 4.0, "start_node": "1",
                       "end_node": "1",
                       "shift_start_s": 0.0, "shift_end_s": 28800.0}],
            "loaders": [{"id": "Погр-1", "bucket_m3": 2.0, "cycle_s": 60.0,
                         "width_m": 2.0, "v_empty_kmh": 40.0,
                         "base_node": 1, "shift_start_s": 0.0,
                         "shift_end_s": 28800.0}],
            "trucks": [{"id": "С-01", "capacity_m3": 10.0, "width_m": 2.5,
                        "v_empty_kmh": 40.0, "start_node": 1,
                        "shift_start_s": 0.0, "shift_end_s": 28800.0}],
        },
        "dump": {"node": "1", "unload_s": 120.0},
        "load_points": [{"node": 1, "name": "база"}],
        "traffic_lights": [{"node": "2", "cycle_s": 60.0,
                            "avg_delay_s": 30.0}],
        "required": {"edges": REQUIRED_IDS},
    }


@pytest.fixture(scope="module")
def adapted():
    data, diag = build_shiftplan_input(city_graph(), scenario())
    return data, diag


# ------------------------------------------------------------------ адаптер
def test_adapter_end_to_end(adapted):
    data, diag = adapted
    # узлы int, WGS84 сохранены
    ids = [n["id"] for n in data["nodes"]]
    assert ids == list(range(1, 10)) and all(isinstance(i, int) for i in ids)
    assert data["nodes"][0]["lon"] == pytest.approx(158.601)
    # u/v -> from_node/to_node, ID/геометрия/slope/priority сохранены
    by_id = {e["id"]: e for e in data["edges"]}
    e12 = by_id["100:1>2"]
    assert (e12["from_node"], e12["to_node"]) == (1, 2)
    assert e12["geometry"][0] == [158.601, 53.0]
    assert by_id["300:3>4"]["slope_pct"] == 4.0
    assert by_id["300:3>4"]["priority"] == 1
    # снег явный, на всех дугах
    assert all(e["snow_cm"] == 8.0 for e in data["edges"])
    # транзитный граф полный: транзитные дуги есть и не обслуживаются
    assert by_id["200:2>7"]["required"] is False
    assert by_id["200:7>3"]["required"] is False
    # 8 выбрано, но у общей полосы (way 500) уборка одной стороны -> 7
    assert sum(1 for e in data["edges"] if e["required"]) == 7
    assert diag["required_selected"] == 7
    # светофоры из сценария перенесены с int-узлом
    assert data["traffic_lights"] == [{"node": 2, "cycle_s": 60.0,
                                       "avg_delay_s": 30.0}]
    # ссылки сценария нормализованы к int
    assert data["vehicles"]["plows"][0]["start_node"] == 1
    assert data["dump"]["node"] == 1
    # веса покрывают приоритеты выбранных дуг
    assert set(data["meta"]["priority_weights"]) == {"1", "3"}
    assert "city_map" in data["meta"]["comment"]
    # диагностика: без отброшенных, shared-пары разрешены
    assert diag["dropped_zero_length"] == []
    assert diag["shared_pairs"]["transit_only"] == 1


def test_width_rules(adapted):
    by_id = {e["id"]: e for e in adapted[0]["edges"]}
    # oneway -> полная ширина
    assert by_id["300:3>4"]["width_m"] == 4.0
    # lanes_dir>0 -> доля полос (6.0 * 1/2 = 3.0), обе стороны суммарно = 6.0
    assert by_id["100:1>2"]["width_m"] == 3.0
    assert by_id["100:2>1"]["width_m"] == 3.0
    # общая полоса: обеим дугам полная ширина
    assert by_id["500:5>6"]["width_m"] == 4.5
    assert by_id["500:6>5"]["width_m"] == 4.5


def test_shared_lane_cleaned_once(adapted):
    """У общей однополосной пары уборка ровно у одной дуги (детерминированно)."""
    by_id = {e["id"]: e for e in adapted[0]["edges"]}
    pair = [by_id["500:5>6"], by_id["500:6>5"]]
    assert sorted(e["required"] for e in pair) == [False, True]
    # выбор детерминирован: направление с полосой (lanes_dir=1) предпочтительнее
    assert by_id["500:5>6"]["required"] is True
    assert by_id["500:6>5"]["required"] is False
    # повторный прогон даёт тот же результат
    data2, _ = build_shiftplan_input(city_graph(), scenario())
    by_id2 = {e["id"]: e for e in data2["edges"]}
    assert by_id2["500:5>6"]["required"] is True


def test_zero_length_dropped_with_diag():
    graph = city_graph()
    graph["edges"].append(_e("900", 3, 9, oneway=True, lanes=1, lanes_dir=1,
                             width=4.0, length=0.0))
    data, diag = build_shiftplan_input(graph, scenario())
    assert "900:3>9" in diag["dropped_zero_length"]
    assert "900:3>9" not in {e["id"] for e in data["edges"]}


def test_validation_errors_list_problem_points():
    bad = scenario()
    bad["vehicles"]["plows"][0]["start_node"] = "424242"
    with pytest.raises(CityMapError) as ei:
        build_shiftplan_input(city_graph(), bad)
    assert "424242" in str(ei.value)
    # несуществующее ребро в required
    bad = scenario()
    bad["required"] = {"edges": ["no:such>edge"]}
    with pytest.raises(CityMapError) as ei:
        build_shiftplan_input(city_graph(), bad)
    assert "no:such>edge" in str(ei.value)
    # нет required вообще
    bad = scenario()
    del bad["required"]
    with pytest.raises(CityMapError):
        build_shiftplan_input(city_graph(), bad)


def test_snow_must_be_explicit():
    bad = scenario()
    del bad["meta"]["snow_cm"]
    with pytest.raises(CityMapError) as ei:
        build_shiftplan_input(city_graph(), bad)
    assert "снег" in str(ei.value)
    # CLI-параметр имеет приоритет
    data, _ = build_shiftplan_input(city_graph(), bad, snow_cm=12.0)
    assert all(e["snow_cm"] == 12.0 for e in data["edges"])


# ------------------------------------------------- компактная матрица HGS
@pytest.fixture(scope="module")
def problem(adapted):
    return Problem(adapted[0])


@pytest.fixture(scope="module")
def instance(problem):
    routers = build_routers(problem)
    tasks, unreachable = build_tasks(problem)
    inst, hgs_tasks, svc_by_tid, task_meta = build_hgs_instance(
        problem, routers, tasks)
    return {"routers": routers, "tasks": tasks, "unreachable": unreachable,
            "inst": inst, "hgs_tasks": hgs_tasks, "task_meta": task_meta}


def test_matrix_is_compact_over_task_ends_and_bases(problem, instance):
    inst = instance["inst"]
    # узлы: концы валидных задач + базы плугов; транзитный 7 и тупик 8/9 вне
    assert inst["n_nodes"] == 6
    assert inst["n_nodes"] < len(problem.nodes)
    assert len(inst["classes"]["П-01"]["matrix"]) == 6
    assert all(len(row) == 6 for row in inst["classes"]["П-01"]["matrix"])


def test_matrix_times_match_router_travel(problem, instance):
    """Время в матрице == router.travel по полному графу (тот же Dijkstra,
    задержка светофора при въезде), в т.ч. через транзитный узел 7."""
    router = instance["routers"]["П-01"]
    matrix = instance["inst"]["classes"]["П-01"]["matrix"]
    nodes = sorted({1, 2, 3, 4, 5, 6})
    idx = {n: i for i, n in enumerate(nodes)}
    for a in (1, 2, 4, 5):
        for b in (1, 2, 4, 5):
            t, _path = router.travel(a, b)
            got = matrix[idx[a]][idx[b]]
            assert got == pytest.approx(t if t is not None else -1.0), (a, b)
    # транзит через узел 7: 2->4 едет 2>7>3>4, задержка светофора в узле 2
    # на пути не встречается; сверим с прямым travel
    t24, path24 = router.travel(2, 4)
    assert 7 in path24
    # светофор в узле 2: путь 4->5->1->2 включает задержку 30 с
    t42, path42 = router.travel(4, 2)
    assert 2 in path42
    v = problem.empty_speed_ms(problem.plows[0])
    raw = (100.0 + 100.0 + 100.0) / v
    assert t42 == pytest.approx(raw + 30.0)


def test_reverse_unreachable_and_width_tolerance(problem, instance):
    """Тупик 7>8 (конец не достигает финиша) и узкая 1>9 (габарит)
    исключены из задач HGS; 1>9 -- в unreachable build_tasks."""
    served = {t.edge["id"] for t in instance["hgs_tasks"]}
    assert "700:7>8" not in served
    assert "800:1>9" not in served
    assert {"100:1>2", "100:2>1", "300:3>4", "400:4>5",
            "500:5>6"} <= served
    width_unreachable = [u for u in instance["unreachable"]
                         if u["edge_id"] == "800:1>9"]
    assert width_unreachable and "габарит" in width_unreachable[0]["reason"]


def test_shared_lane_not_double_cleaned_in_tasks(problem, instance):
    edges_in_tasks = {t.edge["id"] for t in instance["hgs_tasks"]}
    assert "500:6>5" not in edges_in_tasks  # транзитная сторона пары
    assert "500:5>6" in edges_in_tasks


def test_swgi_plan_on_city_input(problem):
    """Штатный конвейер на адаптированном входе: валы есть, недостижимые явно."""
    plan = build_plan(problem, engine="swgi")
    assert plan["metrics"]["total"]["windrows"] > 0
    un = {u["edge_id"] for u in plan["unreachable"]}
    assert "800:1>9" in un          # габарит
    assert "700:7>8" in un          # обратная недостижимость
    served = {e["edge_id"] for e in plan["road_events"]}
    assert "500:6>5" not in served  # общая полоса не убирается дважды


def test_cli_main_roundtrip(tmp_path):
    graph_path = tmp_path / "city.json"
    graph_path.write_text(json.dumps(city_graph(), ensure_ascii=False),
                          encoding="utf-8")
    scen_path = tmp_path / "scenario.json"
    scen_path.write_text(json.dumps(scenario(), ensure_ascii=False),
                         encoding="utf-8")
    out_path = tmp_path / "out" / "input.json"
    diag_path = tmp_path / "diag.json"
    rc = city_main([str(graph_path), str(scen_path), str(out_path),
                    "--diag", str(diag_path)])
    assert rc == 0
    problem = load_problem(str(out_path))
    assert len(problem.edges) == 11
    assert os.path.isfile(diag_path)
    # bbox-отбор через CLI работает
    out2 = tmp_path / "bbox.json"
    rc = city_main([str(graph_path), str(scen_path), str(out2),
                    "--bbox", "158.6,52.9,158.605,53.1"])
    assert rc == 0
    p2 = load_problem(str(out2))
    assert 0 < sum(1 for e in p2.edges if e["required"]) < len(p2.edges)


# ---------------------------------------------------- схема city-graph/1 (MAP-02)
def test_validate_city_graph_accepts_valid_fixture():
    assert validate_city_graph(city_graph()) == []


def test_validate_city_graph_reports_address_and_field():
    graph = city_graph()
    graph["edges"][0]["u"] = "424242"          # узел отсутствует
    graph["edges"][1]["length_m"] = 0.0        # нулевая длина
    graph["edges"][2]["geometry"] = [[158.6, 53.0]]  # одна точка
    graph["edges"][3]["lanes"] = 0             # недопустимые полосы
    graph["edges"][4]["id"] = graph["edges"][5]["id"]  # дубликат id
    problems = validate_city_graph(graph)
    text = "\n".join(problems)
    assert "100:1>2" in text and "u=424242" in text
    assert "100:2>1" in text and "length_m" in text
    assert "200:2>7" in text and "geometry" in text
    assert "200:7>3" in text and "lanes" in text
    assert "дубликат id" in text


def test_validate_city_graph_does_not_raise_on_garbage():
    assert validate_city_graph(None)
    assert validate_city_graph({"nodes": "oops", "edges": [None, 3]})
    assert validate_city_graph({"nodes": [{"id": "x"}], "edges": []})


def test_load_city_graph_rejects_invalid_with_list(tmp_path):
    graph = city_graph()
    graph["edges"][0]["v"] = "999999"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    with pytest.raises(CityMapError) as ei:
        load_city_graph(str(path))
    assert "100:1>2" in str(ei.value)
    assert "999999" in str(ei.value)


def test_load_city_graph_accepts_js_wrapper(tmp_path):
    path = tmp_path / "graph.js"
    path.write_text("window.GRAPH_DATA=" + json.dumps(city_graph()) + ";",
                    encoding="utf-8")
    graph = load_city_graph(str(path))
    assert len(graph["nodes"]) == 9 and len(graph["edges"]) == 11


def test_load_city_graph_drops_zero_length_with_diag(tmp_path):
    graph = city_graph()
    graph["edges"].append(_e("900", 3, 9, oneway=True, lanes=1, lanes_dir=1,
                             width=4.0, length=0.0))
    path = tmp_path / "city.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    loaded = load_city_graph(str(path))
    assert loaded["meta"]["dropped_zero_length"] == ["900:3>9"]
    data, diag = build_shiftplan_input(loaded, scenario())
    assert "900:3>9" in diag["dropped_zero_length"]
    assert "900:3>9" not in {e["id"] for e in data["edges"]}


def test_real_city_graph_passes_schema():
    """Боевой graph_city_data.js проходит валидатор (MAP-02 acceptance)."""
    path = os.path.join(DATA, "maps", "graph_city_data.js")
    if not os.path.isfile(path):
        pytest.skip("нет data/maps/graph_city_data.js")
    graph = load_city_graph(path)
    assert validate_city_graph(graph) == []
    assert len(graph["nodes"]) == 39023
    assert len(graph["edges"]) == 81508
    assert len(graph["meta"]["dropped_zero_length"]) == 2


# --------------------------------------------------- светофоры (MAP-08)
def test_load_signals_parses_both_js_wrappers(tmp_path):
    osm = tmp_path / "signals_osm.js"
    osm.write_text('window.OSM_SIGNALS_DATA = [{"id": 1, "lon": 158.602, '
                   '"lat": 53.0}];', encoding="utf-8")
    assert load_signals(str(osm))[0]["id"] == 1
    ksodd = tmp_path / "signals_ksodd.js"
    ksodd.write_text('window.KSODD_SIGNALS=[{"id": 2, "address": "ул. Ленина"}];',
                     encoding="utf-8")
    assert load_signals(str(ksodd))[0]["address"] == "ул. Ленина"
    with pytest.raises(CityMapError):
        bad = tmp_path / "bad.js"
        bad.write_text("window.OSM_SIGNALS_DATA={}", encoding="utf-8")
        load_signals(str(bad))


def test_signals_matched_to_node_and_add_delay():
    graph = city_graph()
    scen = scenario()
    scen["traffic_lights"] = []
    signals = [
        {"id": 1, "lon": 158.602, "lat": 53.0},       # узел 2 (точно)
        {"id": 2, "lon": 158.6021, "lat": 53.0},      # тот же узел -> duplicate
        {"id": 3, "lon": 170.0, "lat": 60.0},         # далеко -> unmatched
        {"id": 4, "address": "без координат"},        # КСОДД -> unmatched
    ]
    data, diag = build_shiftplan_input(graph, scen, signals=signals)
    assert diag["signals"]["matched"] == 1
    assert diag["signals"]["duplicates"] == 1
    assert len(diag["signals"]["unmatched"]) == 2
    assert data["traffic_lights"] == [{"node": 2, "cycle_s": 0.0,
                                       "avg_delay_s": 20.0}]
    # маршрут, входящий в узел 2, дольше ровно на задержку светофора
    with_tl = Router(Problem(data), 0.0, 10.0)
    no_tl_data = json.loads(json.dumps(data))
    no_tl_data["traffic_lights"] = []
    without_tl = Router(Problem(no_tl_data), 0.0, 10.0)
    t_with, path_with = with_tl.travel(4, 2)
    t_without, _ = without_tl.travel(4, 2)
    assert 2 in path_with
    assert t_with == pytest.approx(t_without + 20.0)


def test_signal_delay_uses_cycle_half():
    graph = city_graph()
    scen = scenario()
    scen["traffic_lights"] = []
    data, diag = build_shiftplan_input(
        graph, scen, signals=[{"id": 1, "lon": 158.602, "lat": 53.0,
                               "cycle_s": 60.0}])
    assert diag["signals"]["matched"] == 1
    assert data["traffic_lights"][0]["avg_delay_s"] == 30.0


def test_scenario_traffic_light_wins_over_signal():
    graph = city_graph()
    scen = scenario()  # в сценарии уже есть светофор в узле 2 с задержкой 30
    data, diag = build_shiftplan_input(
        graph, scen, signals=[{"id": 1, "lon": 158.602, "lat": 53.0}])
    assert diag["signals"]["matched"] == 1
    assert data["traffic_lights"] == [{"node": 2, "cycle_s": 60.0,
                                       "avg_delay_s": 30.0}]


def test_cli_with_signals_file(tmp_path):
    graph_path = tmp_path / "city.json"
    graph_path.write_text(json.dumps(city_graph()), encoding="utf-8")
    scen = scenario()
    scen["traffic_lights"] = []
    scen_path = tmp_path / "scenario.json"
    scen_path.write_text(json.dumps(scen), encoding="utf-8")
    sig_path = tmp_path / "signals.js"
    sig_path.write_text('window.OSM_SIGNALS_DATA=[{"id":1,"lon":158.602,'
                        '"lat":53.0}];', encoding="utf-8")
    out = tmp_path / "input.json"
    diag = tmp_path / "diag.json"
    rc = city_main([str(graph_path), str(scen_path), str(out),
                    "--signals", str(sig_path), "--diag", str(diag)])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["traffic_lights"] == [{"node": 2, "cycle_s": 0.0,
                                       "avg_delay_s": 20.0}]
    d = json.loads(diag.read_text(encoding="utf-8"))
    assert d["signals"]["matched"] == 1
