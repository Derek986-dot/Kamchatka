# -*- coding: utf-8 -*-
"""Адаптер «городская карта + сценарий смены» -> входной JSON планировщика смены.

Преобразует road_graph_project (направленный граф города: узлы с lon/lat WGS84,
дуги u->v с полосами, шириной, уклоном, приоритетом, геометрией) и сценарий
смены (техника, полигон, точки, светофоры, снег, отбор обслуживаемых рёбер)
во входной JSON по контракту CONTRACT.md §1 (ключи meta/nodes/edges/
traffic_lights/load_points/dump/vehicles). Скрипт автономный: только stdlib,
ни одного внешнего пакета.

CLI:
    python city_map.py GRAPH(.json|.js) SCENARIO.json OUTPUT.json
        [--snow-cm N] [--bbox minlon,minlat,maxlon,maxlat]
        [--edges-file FILE] [--diag PATH]

Граф города (road_graph_project) — файл в двух форматах:
    - чистый JSON: {"meta": {...}, "nodes": [...], "edges": [...]};
    - JS-обёртка вида `window.GRAPH_DATA={...};` (как в graph_city_data.js):
      JSON извлекается текстово, JS не исполняется.
Формат данных:
    {"meta": {...}, "nodes": [{"id": str, "lon", "lat", ...}],
     "edges": [{"id", "u", "v", "way_id", "oneway", "lanes", "lanes_dir",
                "lanes_source", "width_m", "length_m", "slope_pct",
                "priority", "geometry": [[lon,lat],...], ...}]}
    id узлов — строки из цифр (OSM); в выходе они становятся int. u/v ->
    from_node/to_node. Транзитный граф в выходе полный: обязательными
    (required=true) становятся только выбранные дуги.

Сценарий (JSON, секции переиспользуют контракт входа CONTRACT.md §1):
    {
      "meta": {"name", "comment", "clearance_m", "priority_weights",
               "snow_cm"?},
      "vehicles": {"plows": [...], "loaders": [...], "trucks": [...]},
      "dump": {"node", "name"?, "unload_s", "polygon"?},
      "load_points": [{"node", "name"}?],
      "traffic_lights": [{"node", "cycle_s"?, "avg_delay_s"?}?],
      "required": {"edges": [edge_id, ...]} | {"bbox": [minlon,minlat,maxlon,maxlat]}
    }
Узловые ссылки сценария — id узлов графа (строки или числа). Снег задаётся
явно: --snow-cm имеет приоритет, иначе meta.snow_cm сценария; если ни того ни
другого нет — ошибка (молчаливый снег запрещён). Отбор required — только
явный (список id или bbox); весь город автоматически не обслуживается.

Ширина направления (проездная ширина дуги, м):
    - oneway=true            -> полная width_m;
    - lanes_dir > 0          -> width_m * lanes_dir / lanes (доля полос
                                направления; обе дуги пары суммарно дают ровно
                                width_m, двойного учёта уборки нет);
    - lanes_dir = 0 / null   -> общая однополосная двусторонняя дорога:
                                обеим дугам полная width_m, но required=true
                                остаётся у ровно одной дуги пары (общая полоса
                                убирается один раз). Выбор детерминирован:
                                сначала дуга, чей from_node достижим от стартов
                                плугов по дугам, проходимым для самой узкой
                                машины; при равенстве — меньший id дуги.
Снег (snow_cm) проставляется всем дугам из параметра сценария/CLI.

Диагностика: невалидные дуги (length_m <= 0) отбрасываются с записью в
диагностику; ошибки сценария (несуществующие узлы/рёбра, непокрытые весами
приоритеты, отсутствие снега/required) — CityMapError с перечнем проблем.
"""
import argparse
import csv
import json
import math
import os
import re

from .console import configure_stdio

_GRAPH_WRAPPER_PREFIX = "window.GRAPH_DATA="
_SIGNAL_WRAPPERS = ("window.OSM_SIGNALS_DATA", "window.KSODD_SIGNALS")


class CityMapError(ValueError):
    """Ошибка адаптации: в входе перечислены конкретные проблемные точки."""


# --------------------------------------------------------------------- загрузка
def load_city_graph(path):
    """Граф города из JSON или из JS-обёртки window.GRAPH_DATA={...};.

    Обёртка разбирается текстово (префикс отрезается, хвостовая ';' —
    отбрасывается) и парсится как JSON; исполнение JS не используется.
    """
    with open(path, encoding="utf-8") as f:
        text = f.read()
    stripped = text.lstrip()
    if stripped.startswith(_GRAPH_WRAPPER_PREFIX):
        payload = stripped[len(_GRAPH_WRAPPER_PREFIX):].rstrip()
        if payload.endswith(";"):
            payload = payload[:-1]
        try:
            graph = json.loads(payload)
        except json.JSONDecodeError as e:
            raise CityMapError(f"не удалось разобрать JSON из JS-обёртки "
                               f"{path}: {e}")
    else:
        try:
            graph = json.loads(text)
        except json.JSONDecodeError as e:
            raise CityMapError(f"граф города не является JSON: {path}: {e}")
    problems = validate_city_graph(graph)
    if problems:
        raise CityMapError("граф города невалиден:\n  - " +
                           "\n  - ".join(problems[:100]) +
                           (f"\n  ... ещё {len(problems) - 100}" if len(problems) > 100 else ""))
    return graph


def validate_city_graph(graph):
    """Return path-specific schema errors without mutating or doing I/O."""
    problems = []
    if not isinstance(graph, dict):
        return ["graph: ожидается объект"]
    nodes, edges = graph.get("nodes"), graph.get("edges")
    if not isinstance(nodes, list):
        problems.append("nodes: ожидается массив")
        nodes = []
    if not isinstance(edges, list):
        problems.append("edges: ожидается массив")
        edges = []

    known, node_ids = set(), set()
    for i, node in enumerate(nodes):
        where = f"nodes[{i}]"
        if not isinstance(node, dict):
            problems.append(f"{where}: ожидается объект")
            continue
        raw_id = node.get("id")
        if raw_id is None or not str(raw_id).strip():
            problems.append(f"{where}.id: обязательное непустое значение")
        else:
            key = str(raw_id).strip()
            if key in node_ids:
                problems.append(f"{where}.id: дубликат узла {key!r}")
            node_ids.add(key)
            known.add(key)
        for field, lo, hi in (("lon", -180.0, 180.0), ("lat", -90.0, 90.0)):
            try:
                value = float(node[field])
                if not math.isfinite(value) or not lo <= value <= hi:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                problems.append(f"{where}.{field}: ожидается координата WGS84")

    edge_ids = set()
    for i, edge in enumerate(edges):
        where = f"edges[{i}]"
        if not isinstance(edge, dict):
            problems.append(f"{where}: ожидается объект")
            continue
        edge_id = edge.get("id", f"#{i}")
        if edge.get("id") is None or not str(edge.get("id")).strip():
            problems.append(f"{where}.id: обязательное непустое значение")
        elif str(edge_id) in edge_ids:
            problems.append(f"{where} ({edge_id}).id: дубликат ребра")
        edge_ids.add(str(edge_id))
        for field in ("u", "v"):
            raw = edge.get(field)
            if raw is None or str(raw).strip() not in known:
                problems.append(f"{where} ({edge_id}).{field}: узел {raw!r} не найден")
        try:
            length = float(edge["length_m"])
            if not math.isfinite(length) or length <= 0:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            problems.append(f"{where} ({edge_id}).length_m: должно быть число > 0")
        if edge.get("width_m") is not None:
            try:
                width = float(edge["width_m"])
                if not math.isfinite(width) or width <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                problems.append(f"{where} ({edge_id}).width_m: должно быть число > 0")
        if edge.get("lanes") is not None:
            try:
                lanes = float(edge["lanes"])
                if not math.isfinite(lanes) or lanes <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                problems.append(f"{where} ({edge_id}).lanes: должно быть число > 0")
        oneway = edge.get("oneway")
        if oneway is not None and not (isinstance(oneway, bool) or
                str(oneway).lower() in {"yes", "no", "true", "false", "1", "0"}):
            problems.append(f"{where} ({edge_id}).oneway: ожидается bool/yes/no")
        geometry = edge.get("geometry")
        if geometry is not None:
            valid = isinstance(geometry, list) and len(geometry) >= 2
            if valid:
                for point in geometry:
                    if not isinstance(point, (list, tuple)) or len(point) < 2:
                        valid = False
                        break
                    try:
                        lon, lat = float(point[0]), float(point[1])
                        if not (math.isfinite(lon) and math.isfinite(lat) and
                                -180 <= lon <= 180 and -90 <= lat <= 90):
                            valid = False
                            break
                    except (TypeError, ValueError):
                        valid = False
                        break
            if not valid:
                problems.append(f"{where} ({edge_id}).geometry: нужно не менее 2 координат WGS84")
    return problems


def load_signal_points(path):
    """Read OSM/KSODD JS wrappers, GeoJSON, JSON arrays, or coordinate CSV."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    stripped = text.lstrip()
    for wrapper in _SIGNAL_WRAPPERS:
        match = re.match(r"(?:window\.)?" + re.escape(wrapper.removeprefix("window.")) + r"\s*=\s*", stripped)
        if match:
            stripped = stripped[match.end():].strip()
            if stripped.endswith(";"):
                stripped = stripped[:-1]
            break
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        try:
            rows = list(csv.DictReader(stripped.splitlines()))
        except csv.Error as e:
            raise CityMapError(f"не удалось разобрать файл светофоров {path}: {e}")
        if not rows:
            raise CityMapError(f"файл светофоров не является JSON/GeoJSON/CSV: {path}")
        payload = rows
    if isinstance(payload, dict) and payload.get("type") == "FeatureCollection":
        rows = []
        for feature in payload.get("features") or []:
            geom = feature.get("geometry") or {}
            if geom.get("type") == "Point":
                lon, lat = geom.get("coordinates", [None, None])[:2]
                props = feature.get("properties") or {}
                rows.append(dict(props, lon=lon, lat=lat))
        payload = rows
    if isinstance(payload, dict):
        payload = payload.get("signals", payload.get("items", [payload]))
    if not isinstance(payload, list):
        raise CityMapError(f"список светофоров должен быть массивом: {path}")
    return payload


def load_scenario(path):
    with open(path, encoding="utf-8") as f:
        scenario = json.load(f)
    if not isinstance(scenario, dict):
        raise CityMapError(f"сценарий должен быть JSON-объектом: {path}")
    return scenario


# ------------------------------------------------------------------ валидация
def _node_key(raw, problems, where):
    """Нормализация ссылки на узел: допустимы '458918393' и 458918393 -> int."""
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        problems.append(f"{where}: нечисловой id узла {raw!r}")
        return None


def _check_nodes(refs, known, problems, where):
    """refs: [(where_label, raw_id), ...] -> {node_key: node_key} для валидных."""
    out = {}
    for label, raw in refs:
        key = _node_key(raw, problems, f"{where} ({label})")
        if key is None:
            continue
        if key not in known:
            problems.append(f"{where} ({label}): узел {key} отсутствует в графе")
            continue
        out[key] = key
    return out


# ------------------------------------------------------------------ ширины
def direction_width(edge):
    """(ширина проезда дуги, метода): 'oneway' | 'share' | 'shared'."""
    if edge.get("width_m") is None:
        # validate_city_graph пропускает рёбра без width_m; здесь нужен
        # понятный CityMapError, а не KeyError из середины сборки.
        raise CityMapError(
            f"ребро {edge.get('id')!r}: нет width_m (ширина проезда обязательна "
            f"для расчёта проходов)")
    width = float(edge["width_m"])
    if _is_oneway(edge.get("oneway")):
        return width, "oneway"
    lanes_dir = edge.get("lanes_dir") or 0
    lanes = edge.get("lanes") or 0
    if lanes_dir > 0 and lanes > 0:
        return width * lanes_dir / lanes, "share"
    return width, "shared"


# ------------------------------------------------------------------ сборка
def build_shiftplan_input(graph, scenario, snow_cm=None, *, signal_points=None,
                          signal_match_radius_m=30.0, meta_overrides=None):
    """(data, diagnostics): городской граф + сценарий -> вход CONTRACT.md §1."""
    schema_problems = validate_city_graph(graph)
    if schema_problems:
        raise CityMapError("граф города невалиден:\n  - " +
                           "\n  - ".join(schema_problems[:100]) +
                           (f"\n  ... ещё {len(schema_problems) - 100}"
                            if len(schema_problems) > 100 else ""))
    problems = []
    diag = {"dropped_zero_length": [], "width": {"oneway": 0, "share": 0,
            "shared": 0}, "shared_pairs": {"kept_by_reach": 0,
            "kept_by_id": 0, "transit_only": 0},
            "required_selected": 0,
            "signals": {"matched": 0, "unmatched": 0, "duplicates": 0,
                        "unmatched_samples": []}}

    # --- узлы: id -> int, проверка уникальности
    nodes = []
    known = set()
    for n in graph["nodes"]:
        key = _node_key(n.get("id"), problems, "nodes графа")
        if key is None:
            continue
        if key in known:
            problems.append(f"nodes графа: дубликат узла {key}")
            continue
        known.add(key)
        nodes.append({"id": key, "lon": float(n["lon"]),
                      "lat": float(n["lat"])})
    if problems:
        raise CityMapError("граф города невалиден:\n  - " + "\n  - ".join(problems))

    node_lonlat = {n["id"]: (n["lon"], n["lat"]) for n in nodes}

    # --- снег: только явный параметр
    if snow_cm is None:
        snow_cm = (scenario.get("meta") or {}).get("snow_cm")
    if snow_cm is None:
        raise CityMapError(
            "высота снега не задана: укажите --snow-cm N или meta.snow_cm "
            "в сценарии")
    snow_cm = float(snow_cm)
    if snow_cm <= 0:
        raise CityMapError(f"высота снега должна быть > 0, получено {snow_cm}")

    # --- отбор required: явный список id или bbox (не весь город)
    required_spec = scenario.get("required")
    if not isinstance(required_spec, dict) or not (
            required_spec.get("edges") or required_spec.get("bbox")):
        raise CityMapError(
            "required не задан: укажите required.edges (список id рёбер) или "
            "required.bbox [minlon,minlat,maxlon,maxlat]; автоматически весь "
            "город не обслуживается")
    selected = None
    if required_spec.get("edges") is not None:
        wanted = [str(e) for e in required_spec["edges"]]
        edge_ids = None  # проверим после индексации рёбер
        selected = ("edges", wanted)
    else:
        bbox = required_spec["bbox"]
        if (not isinstance(bbox, (list, tuple)) or len(bbox) != 4
                or not all(isinstance(x, (int, float)) for x in bbox)):
            raise CityMapError(
                f"required.bbox должен быть [minlon,minlat,maxlon,maxlat], "
                f"получено {bbox!r}")
        selected = ("bbox", [float(x) for x in bbox])

    # --- сценарий: техника, полигон, точки, светофоры
    meta = scenario.get("meta") or {}
    vehicles = scenario.get("vehicles") or {}
    for cls in ("plows", "loaders", "trucks"):
        if not vehicles.get(cls):
            problems.append(f"vehicles.{cls}: пусто или отсутствует")
    dump = scenario.get("dump") or {}
    if "node" not in dump:
        problems.append("dump: нет поля node")
    if "unload_s" not in dump:
        problems.append("dump: нет поля unload_s")
    if not isinstance(meta.get("priority_weights"), dict) or not \
            meta["priority_weights"]:
        problems.append("meta.priority_weights: обязательный непустой объект")

    node_refs = []
    for plow in vehicles.get("plows") or []:
        for fld in ("start_node", "end_node"):
            node_refs.append((f"плуг {plow.get('id')} {fld}", plow.get(fld)))
    for loader in vehicles.get("loaders") or []:
        node_refs.append((f"погрузчик {loader.get('id')} base_node",
                          loader.get("base_node")))
    for truck in vehicles.get("trucks") or []:
        node_refs.append((f"самосвал {truck.get('id')} start_node",
                          truck.get("start_node")))
    if "node" in dump:
        node_refs.append(("dump.node", dump["node"]))
    for i, lp in enumerate(scenario.get("load_points") or []):
        node_refs.append((f"load_points[{i}]", lp.get("node")))
    for i, tl in enumerate(scenario.get("traffic_lights") or []):
        node_refs.append((f"traffic_lights[{i}]", tl.get("node")))
    _check_nodes(node_refs, known, problems, "сценарий")

    # --- рёбра: конвертация, ширины, отброс невалидных
    edges = []
    by_id = {}
    raw_by_id = {}
    for e in graph["edges"]:
        try:
            length = float(e["length_m"])
        except (TypeError, ValueError):
            length = 0.0
        if length <= 0:
            diag["dropped_zero_length"].append(str(e.get("id")))
            continue
        u = _node_key(e.get("u"), problems, f"ребро {e.get('id')}")
        v = _node_key(e.get("v"), problems, f"ребро {e.get('id')}")
        if u is None or v is None or u not in known or v not in known:
            problems.append(
                f"ребро {e.get('id')}: узел u/v отсутствует в графе")
            continue
        width, method = direction_width(e)
        diag["width"][method] += 1
        edge = {
            "id": str(e["id"]),
            "from_node": u,
            "to_node": v,
            "length_m": length,
            "lanes": int(e.get("lanes") or 1),
            "width_m": round(width, 4),
            "snow_cm": snow_cm,
            "slope_pct": float(e.get("slope_pct") or 0.0),
            "priority": int(e.get("priority") or 3),
            "required": False,
        }
        if e.get("geometry"):
            edge["geometry"] = e["geometry"]
        edges.append(edge)
        by_id[edge["id"]] = edge
        raw_by_id[edge["id"]] = e
    if problems:
        raise CityMapError(
            "граф города/сценарий невалидны:\n  - " + "\n  - ".join(problems))

    # --- required: выбор дуг
    if selected[0] == "edges":
        wanted = selected[1]
        missing = [eid for eid in wanted if eid not in by_id]
        if missing:
            raise CityMapError(
                f"required.edges: рёбра отсутствуют в графе: {missing}")
        for eid in wanted:
            by_id[eid]["required"] = True
    else:
        minlon, minlat, maxlon, maxlat = selected[1]
        for edge in edges:
            lon1, lat1 = node_lonlat[edge["from_node"]]
            lon2, lat2 = node_lonlat[edge["to_node"]]
            if (minlon <= lon1 <= maxlon and minlat <= lat1 <= maxlat
                    and minlon <= lon2 <= maxlon and minlat <= lat2 <= maxlat):
                edge["required"] = True
    diag["required_selected"] = None  # считаем после разрешения общих полос
    if not any(e["required"] for e in edges):
        raise CityMapError(
            "required не выбрал ни одной дуги: проверьте список id или bbox")

    # --- общая полоса (lanes_dir=0): уборка ровно одной стороны пары
    # достижимость от стартов плугов по дугам, проходимым для самой узкой
    # машины (габарит + зазор <= ширины дуги)
    clearance = float(meta.get("clearance_m", 0.5))
    plows = vehicles.get("plows") or []
    need = min(float(p["width_m"]) for p in plows) + clearance
    adj = {}
    for edge in edges:
        if need <= edge["width_m"] + 1e-9:
            adj.setdefault(edge["from_node"], []).append(edge["to_node"])
    reachable = set()
    stack = [int(p["start_node"]) for p in plows]
    while stack:
        u = stack.pop()
        if u in reachable:
            continue
        reachable.add(u)
        stack.extend(adj.get(u, ()))

    # группы выбранных дуг по неориентированной паре (way_id + узлы);
    # в группе с общей полосой уборка остаётся ровно у одной дуги
    def pair_key(raw):
        a, b = sorted((str(raw["u"]), str(raw["v"])))
        return (str(raw.get("way_id", "")), a, b)

    pairs = {}
    for edge in edges:
        if edge["required"]:
            pairs.setdefault(pair_key(raw_by_id[edge["id"]]), []).append(edge)
    for group in pairs.values():
        if len(group) < 2:
            continue
        if not any(_is_shared_lane(raw_by_id[g["id"]]) for g in group):
            continue  # у каждого направления свои полосы -> убирают обе

        def sort_key(edge):
            raw = raw_by_id[edge["id"]]
            return (0 if edge["from_node"] in reachable else 1,
                    0 if (raw.get("lanes_dir") or 0) > 0 else 1,
                    edge["id"])

        keep = sorted(group, key=sort_key)[0]
        if keep["from_node"] in reachable:
            diag["shared_pairs"]["kept_by_reach"] += 1
        else:
            diag["shared_pairs"]["kept_by_id"] += 1
        for edge in group:
            edge["required"] = edge is keep
            if edge is not keep:
                diag["shared_pairs"]["transit_only"] += 1

    # --- веса приоритетов покрывают приоритеты выбранных дуг
    diag["required_selected"] = sum(1 for e in edges if e["required"])
    weights = {int(k): float(v) for k, v in meta["priority_weights"].items()}
    present = {e["priority"] for e in edges if e["required"]}
    missing_w = sorted(present - set(weights))
    if missing_w:
        raise CityMapError(
            f"meta.priority_weights не покрывает приоритеты выбранных дуг: "
            f"{missing_w} (заданы {sorted(weights)})")

    # --- светофоры из сценария и геокодированных источников
    traffic_by_node = {}
    for i, tl in enumerate(scenario.get("traffic_lights") or []):
        key = _node_key(tl.get("node"), problems, f"traffic_lights[{i}]")
        if key is None or key not in known:
            problems.append(
                f"traffic_lights[{i}]: узел {tl.get('node')!r} отсутствует в графе")
            continue
        traffic_by_node[key] = {
            "node": key,
            "cycle_s": float(tl.get("cycle_s") or 0.0),
            "avg_delay_s": float(tl.get("avg_delay_s") or 0.0),
        }
    signal_nodes = [(int(n["id"]), float(n["lon"]), float(n["lat"]))
                    for n in nodes]
    signal_node_ids = [item[0] for item in signal_nodes]
    signal_node_lonlat = [(item[1], item[2]) for item in signal_nodes]
    for i, signal in enumerate(signal_points or []):
        try:
            lon, lat = float(signal.get("lon")), float(signal.get("lat"))
            if not (math.isfinite(lon) and math.isfinite(lat) and
                    -180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            diag["signals"]["unmatched"] += 1
            if len(diag["signals"]["unmatched_samples"]) < 20:
                diag["signals"]["unmatched_samples"].append({
                    "index": i, "id": signal.get("id") if isinstance(signal, dict) else None,
                    "reason": "coordinates_missing_or_invalid"})
            continue
        lat_scale, lon_scale = 111320.0, 111320.0 * math.cos(math.radians(lat))
        nearest, best_m = None, float("inf")
        for node_id, (nlon, nlat) in zip(signal_node_ids, signal_node_lonlat):
            dist = math.hypot((lon - nlon) * lon_scale, (lat - nlat) * lat_scale)
            if dist < best_m:
                nearest, best_m = node_id, dist
        if nearest is None or best_m > signal_match_radius_m:
            diag["signals"]["unmatched"] += 1
            if len(diag["signals"]["unmatched_samples"]) < 20:
                diag["signals"]["unmatched_samples"].append({
                    "index": i, "id": signal.get("id"),
                    "reason": "no_node_within_radius", "distance_m": round(best_m, 2)})
            continue
        diag["signals"]["matched"] += 1
        if nearest in traffic_by_node:
            diag["signals"]["duplicates"] += 1
            continue
        try:
            cycle_s = float(signal.get("cycle_s") or 0.0)
        except (TypeError, ValueError):
            cycle_s = 0.0
        try:
            avg_delay_s = float(signal.get("avg_delay_s") or 0.0)
        except (TypeError, ValueError):
            avg_delay_s = 0.0
        if avg_delay_s <= 0:
            avg_delay_s = cycle_s / 2.0 if cycle_s > 0 else 20.0
        traffic_by_node[nearest] = {"node": nearest, "cycle_s": cycle_s,
                                    "avg_delay_s": avg_delay_s}
    traffic_lights = list(traffic_by_node.values())
    if problems:
        raise CityMapError("сценарий невалиден:\n  - " + "\n  - ".join(problems))

    # --- узлы сценария: нормализуем ссылки на int
    def norm_node(raw):
        return int(str(raw).strip())

    vehicles_out = {"plows": [], "loaders": [], "trucks": []}
    for p in plows:
        q = dict(p)
        q["start_node"] = norm_node(p["start_node"])
        q["end_node"] = norm_node(p["end_node"])
        vehicles_out["plows"].append(q)
    for l in vehicles.get("loaders") or []:
        q = dict(l)
        q["base_node"] = norm_node(l["base_node"])
        vehicles_out["loaders"].append(q)
    for t in vehicles.get("trucks") or []:
        q = dict(t)
        q["start_node"] = norm_node(t["start_node"])
        vehicles_out["trucks"].append(q)
    dump_out = dict(dump)
    dump_out["node"] = norm_node(dump["node"])
    dump_out.setdefault("name", "")
    dump_out.setdefault("polygon", [])
    load_points = []
    for lp in scenario.get("load_points") or []:
        q = dict(lp)
        q["node"] = norm_node(lp["node"])
        load_points.append(q)

    gmeta = graph.get("meta") or {}
    comment = meta.get("comment", "")
    source_note = (f"city_map: граф '{gmeta.get('name', '?')}' "
                   f"(источник {gmeta.get('source', '?')}); ширина направления: "
                   f"oneway=полная, lanes_dir>0=доля lanes_dir/lanes, "
                   f"lanes_dir=0=общая полоса (уборка одной стороны); "
                   f"required: {'edges' if selected[0] == 'edges' else 'bbox'}; "
                   f"снег {snow_cm} см")
    output_meta = {
        "name": meta.get("name", "city-map scenario"),
        "comment": (comment + " | " if comment else "") + source_note,
        "priority_weights": {str(k): v for k, v in weights.items()},
        "clearance_m": clearance,
    }
    for key in ("zone", "tz", "scale_start_utc"):
        if meta.get(key) is not None:
            output_meta[key] = meta[key]
    for key, value in (meta_overrides or {}).items():
        if value is not None:
            output_meta[key] = value
    data = {
        "meta": output_meta,
        "nodes": nodes,
        "edges": edges,
        "traffic_lights": traffic_lights,
        "load_points": load_points,
        "dump": dump_out,
        "vehicles": vehicles_out,
    }
    return data, diag


def _is_shared_lane(raw):
    """Дуга образует общую полосу: lanes_dir=0/null на двусторонней дороге
    (нет собственных полос направления; ширина направления взята полной)."""
    if _is_oneway(raw.get("oneway")):
        return False
    lanes_dir = raw.get("lanes_dir") or 0
    lanes = raw.get("lanes") or 0
    return not (lanes_dir > 0 and lanes > 0)


def _is_oneway(value):
    return value is True or (isinstance(value, str) and
                             value.strip().lower() in {"yes", "true", "1"})


# ------------------------------------------------------------------------ CLI
def _parse_bbox(text):
    parts = [float(x) for x in str(text).split(",")]
    if len(parts) != 4:
        raise CityMapError(
            f"--bbox ожидает minlon,minlat,maxlon,maxlat, получено {text!r}")
    return parts


def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(
        description="Городская карта (road_graph_project, JSON или "
                    "window.GRAPH_DATA=.js) + сценарий смены -> входной JSON "
                    "планировщика смены по контракту CONTRACT.md §1")
    ap.add_argument("graph", help="граф города: JSON или JS с "
                                  "window.GRAPH_DATA={...}; (JS не исполняется)")
    ap.add_argument("scenario", help="JSON сценария смены (техника/полигон/"
                                     "светофоры/required/снег)")
    ap.add_argument("output", help="куда записать входной JSON")
    ap.add_argument("--snow-cm", type=float, default=None,
                    help="высота снега, см (перекрывает meta.snow_cm сценария)")
    ap.add_argument("--bbox", default=None,
                    help="отбор required по bbox minlon,minlat,maxlon,maxlat "
                         "(перекрывает required сценария)")
    ap.add_argument("--edges-file", default=None,
                    help="файл со списком id рёбер required, по одному на "
                         "строку (перекрывает required сценария)")
    ap.add_argument("--diag", default=None,
                    help="куда записать JSON-диагностику адаптации")
    ap.add_argument("--signals", action="append", default=[], metavar="FILE",
                    help="JS/JSON/GeoJSON/CSV сигналы; можно указать несколько файлов")
    ap.add_argument("--signal-radius-m", type=float, default=30.0,
                    help="максимум до узла графа для привязки сигнала (по умолчанию 30 м)")
    ap.add_argument("--zone", default=None, help="зона snapshot (перекрывает meta сценария)")
    ap.add_argument("--tz", default=None, help="часовой пояс сценария/snapshot")
    ap.add_argument("--scale-start-utc", default=None,
                    help="начало шкалы смены ISO 8601 с часовым поясом")
    args = ap.parse_args(argv)

    try:
        graph = load_city_graph(args.graph)
        scenario = load_scenario(args.scenario)
        if args.bbox:
            scenario["required"] = {"bbox": _parse_bbox(args.bbox)}
        elif args.edges_file:
            with open(args.edges_file, encoding="utf-8") as f:
                edges = [ln.strip() for ln in f
                         if ln.strip() and not ln.startswith("#")]
            scenario["required"] = {"edges": edges}
        signal_points = []
        for signal_path in args.signals:
            signal_points.extend(load_signal_points(signal_path))
        meta_overrides = {"zone": args.zone, "tz": args.tz,
                          "scale_start_utc": args.scale_start_utc}
        data, diag = build_shiftplan_input(graph, scenario,
                                           snow_cm=args.snow_cm,
                                           signal_points=signal_points,
                                           signal_match_radius_m=args.signal_radius_m,
                                           meta_overrides=meta_overrides)
    except (CityMapError, OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"city_map: ошибка: {e}")

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        f.write("\n")

    n_req = diag["required_selected"]
    print(f"input written: {args.output}")
    print(f"nodes={len(data['nodes'])} edges={len(data['edges'])} "
          f"required={n_req} snow_cm={data['edges'][0]['snow_cm']}")
    print(f"width: oneway={diag['width']['oneway']} share={diag['width']['share']} "
          f"shared={diag['width']['shared']}")
    print(f"shared pairs: kept_reach={diag['shared_pairs']['kept_by_reach']} "
          f"kept_id={diag['shared_pairs']['kept_by_id']} "
          f"transit={diag['shared_pairs']['transit_only']}")
    if diag["dropped_zero_length"]:
        print(f"dropped zero-length: {len(diag['dropped_zero_length'])} "
              f"{diag['dropped_zero_length'][:5]}")
    print("signals: matched={matched} unmatched={unmatched} duplicates={duplicates}".format(**diag["signals"]))
    if args.diag:
        diag_out = dict(diag,
                        dropped_zero_length=diag["dropped_zero_length"])
        with open(args.diag, "w", encoding="utf-8") as f:
            json.dump(diag_out, f, ensure_ascii=False, indent=2)
        print(f"diag written: {args.diag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
