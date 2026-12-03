"""WP-HGS: выбор рёбер для HGS-плана сбалансирован по улицам, а не по одной.

Регрессия на жалобу «HGS планирует одну улицу»: старая логика брала
priority-1 рёбра по длине без дедупликации по имени, поэтому самые длинные
рёбра одной улицы вытесняли остальные. Здесь проверяем, что выбор тянет
несколько разных улиц и радиус-диск растёт, пока не наберёт их достаточно.
"""

from shiftplan.services.hgs_district import (
    HgsDistrictConfig,
    _norm_name,
    _radius_subgraph,
    _required_by_street,
    _street_names,
)


def _edge(edge_id, name, priority=1, length=100.0, u=None, v=None, way_id=None, geometry=None):
    return {
        "id": edge_id,
        "u": u if u is not None else f"{edge_id}-u",
        "v": v if v is not None else f"{edge_id}-v",
        "name": name,
        "priority": priority,
        "length_m": length,
        "way_id": way_id if way_id is not None else f"w-{name}",
        "geometry": geometry or [[0.0, 0.0], [0.0, 0.0]],
    }


def test_norm_name_collapses_case_and_spaces():
    assert _norm_name("  Ленинградская   улица ") == "ленинградская улица"
    assert _norm_name("УЛ.  ЛЕНИНА") == "ул. ленина"


def test_street_names_dedupes_by_normalized_name():
    edges = [
        _edge(1, "Ленинская"),
        _edge(2, "ленинская"),
        _edge(3, "Партизанская"),
        _edge(4, "Служебная", priority=3),
    ]
    assert _street_names(edges) == {"ленинская", "партизанская"}


def test_required_edges_spread_across_many_streets():
    # Одна очень длинная улица (много рёбер) не должна вытеснить остальные.
    edges = []
    eid = 1
    for _ in range(20):
        edges.append(_edge(eid, "Одна-длинная", length=1000.0))
        eid += 1
    for name in ("Вторая", "Третья", "Четвёртая", "Пятая", "Шестая"):
        for _ in range(3):
            edges.append(_edge(eid, name, length=50.0))
            eid += 1

    config = HgsDistrictConfig(plows=4)  # pyright: ignore[reportCallIssue]
    required = _required_by_street(edges, config)
    required_names = {_norm_name(edge["name"]) for edge in edges if edge["id"] in set(required)}
    assert len(required_names) >= 5, required_names
    assert len(required) <= min(config.max_priority_edges, max(config.plows * 15, 120))


def test_required_edges_respects_budget_per_street():
    edges = []
    eid = 1
    for name in ("А", "Б", "В", "Г", "Д", "Е"):
        for _ in range(50):
            edges.append(_edge(eid, name, length=10.0))
            eid += 1
    config = HgsDistrictConfig(plows=2)  # pyright: ignore[reportCallIssue]
    required = _required_by_street(edges, config)
    budget = min(config.max_priority_edges, max(config.plows * 15, 120))
    assert 0 < len(required) <= budget


def test_radius_subgraph_grows_until_enough_streets():
    # В радиусе 1.5 км -- 2 улицы, в радиусе 2.0 км -- уже 14 улиц.
    # 1 градус широты = 111 км, поэтому 0.017 градуса ~ 1.9 км.
    edges = []
    eid = 1
    center = (0.0, 0.0)
    far = 0.012
    for name in ("У1", "У2"):
        edges.append(_edge(eid, name, geometry=[center, (0.001, 0.001)]))
        eid += 1
    for index in range(12):
        # Геометрия целиком снаружи радиуса 1.5 км, но внутри 2.0 км.
        edges.append(
            _edge(eid, f"Дальняя-{index}", geometry=[(far, far), (far + 0.001, far + 0.001)])
        )
        eid += 1
    graph = {"meta": {}, "nodes": [], "edges": edges}

    config = HgsDistrictConfig(plows=5, min_core_edges=1)  # pyright: ignore[reportCallIssue]
    anchor = {"id": "n0", "lon": 0.0, "lat": 0.0}
    sub, radius_km = _radius_subgraph(graph, anchor, config)

    assert radius_km == 2.0, radius_km
    assert len(_street_names(sub["edges"])) >= 12
