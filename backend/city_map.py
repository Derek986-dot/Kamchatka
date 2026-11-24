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
import json
import math
import os

_GRAPH_WRAPPER_PREFIX = "window.GRAPH_DATA="
GRAPH_SCHEMA = "city-graph/1"


class CityMapError(ValueError):
    """Ошибка адаптации: в входе перечислены конкретные проблемные точки."""


# --------------------------------------------------------------------- загрузка
def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _node_ref(raw):
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


def validate_city_graph(graph):
    """Проверить городской граф по схеме ``city-graph/1``.

    Чистая функция без I/O: возвращает список адресных проблем (пустой список
    — граф валиден) и никогда не падает трейсбеком на битых данных. Каждая
    проблема называет конкретный ``nodes[i]``/``edges[i]`` и поле.
    """
    problems = []
    if not isinstance(graph, dict):
        return ["граф должен быть JSON-объектом"]
    nodes = graph.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        problems.append("nodes: обязательный непустой список узлов")
        nodes = []
    edges = graph.get("edges")
    if not isinstance(edges, list):
        problems.append("edges: обязательный список рёбер")
        edges = []

    known = {}
    for i, node in enumerate(nodes):
        if not isinstance(node, dict):
            problems.append(f"nodes[{i}]: узел должен быть объектом")
            continue
        raw = node.get("id")
        key = _node_ref(raw)
        if key is None:
            problems.append(f"nodes[{i}].id: нечисловой id {raw!r}")
            continue
        if key in known:
            problems.append(f"nodes[{i}].id: дубликат узла {key}")
            continue
        lon = _as_float(node.get("lon"))
        lat = _as_float(node.get("lat"))
        if lon is None or not -180.0 <= lon <= 180.0:
            problems.append(f"nodes[{i}] ({key}).lon: нужна долгота WGS84 "
                            f"в [-180, 180], получено {node.get('lon')!r}")
        if lat is None or not -90.0 <= lat <= 90.0:
            problems.append(f"nodes[{i}] ({key}).lat: нужна широта WGS84 "
                            f"в [-90, 90], получено {node.get('lat')!r}")
        known[key] = node

    seen = set()
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict):
            problems.append(f"edges[{i}]: ребро должно быть объектом")
            continue
        raw_id = edge.get("id")
        if raw_id is None or str(raw_id).strip() == "":
            eid = f"edges[{i}]"
            problems.append(f"{eid}: нет id ребра")
        else:
            eid = str(raw_id)
            if eid in seen:
                problems.append(f"ребро {eid!r}: дубликат id")
            seen.add(eid)
        for fld in ("u", "v"):
            key = _node_ref(edge.get(fld))
            if key is None:
                problems.append(f"ребро {eid!r}: {fld}={edge.get(fld)!r} "
                                f"не является id узла")
            elif key not in known:
                problems.append(f"ребро {eid!r}: {fld}={key} отсутствует "
                                f"в nodes")
        length = _as_float(edge.get("length_m"))
        if length is None or length <= 0:
            problems.append(f"ребро {eid!r}: length_m должен быть > 0, "
                            f"получено {edge.get('length_m')!r}")
        width = _as_float(edge.get("width_m"))
        if width is None or width <= 0:
            problems.append(f"ребро {eid!r}: width_m должен быть > 0, "
                            f"получено {edge.get('width_m')!r}")
        if edge.get("lanes") is not None:
            try:
                if int(edge["lanes"]) < 1:
                    raise ValueError
            except (TypeError, ValueError):
                problems.append(f"ребро {eid!r}: lanes должен быть целым >= 1, "
                                f"получено {edge.get('lanes')!r}")
        if "oneway" in edge and not isinstance(edge["oneway"], bool):
            problems.append(f"ребро {eid!r}: oneway должен быть true/false, "
                            f"получено {edge.get('oneway')!r}")
        geo = edge.get("geometry")
        if geo is not None:
            if not isinstance(geo, list) or len(geo) < 2:
                problems.append(f"ребро {eid!r}: geometry должна быть "
                                f"полилинией минимум из 2 точек")
            else:
                for j, pt in enumerate(geo):
                    if (not isinstance(pt, (list, tuple)) or len(pt) < 2
                            or _as_float(pt[0]) is None
                            or _as_float(pt[1]) is None):
                        problems.append(f"ребро {eid!r}: geometry[{j}] должна "
                                        f"быть [lon, lat]")
                        break
    return problems


def _drop_unusable_edges(graph):
    """Убрать рёбра без положительной length_m (диагностика сохраняется)."""
    dropped = []
    edges = graph.get("edges")
    if not isinstance(edges, list):
        return graph, dropped
    kept = []
    for edge in edges:
        if isinstance(edge, dict):
            length = _as_float(edge.get("length_m"))
            if length is None or length <= 0:
                dropped.append(str(edge.get("id")))
                continue
        kept.append(edge)
    if dropped:
        graph["edges"] = kept
    return graph, dropped


def load_city_graph(path):
    """Граф города из JSON или из JS-обёртки window.GRAPH_DATA={...};.

    Обёртка разбирается текстово (префикс отрезается, хвостовая ';' —
    отбрасывается) и парсится как JSON; исполнение JS не используется.
    Перед возвратом граф проходит ``validate_city_graph``; рёбра без
    положительной длины отбрасываются в ``meta.dropped_zero_length``.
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
    if not isinstance(graph, dict):
        raise CityMapError(f"граф города должен быть JSON-объектом: {path}")
    graph, dropped = _drop_unusable_edges(graph)
    problems = validate_city_graph(graph)
    if problems:
        raise CityMapError("граф города невалиден:\n  - "
                           + "\n  - ".join(problems))
    if dropped:
        graph.setdefault("meta", {})["dropped_zero_length"] = dropped
    return graph


def load_scenario(path):
    with open(path, encoding="utf-8") as f:
        scenario = json.load(f)
    if not isinstance(scenario, dict):
        raise CityMapError(f"сценарий должен быть JSON-объектом: {path}")
    return scenario


# ------------------------------------------------------------------ светофоры
SIGNAL_PREFIXES = ("window.OSM_SIGNALS_DATA", "window.KSODD_SIGNALS")
DEFAULT_SIGNAL_DELAY_S = 20.0
SIGNAL_MATCH_RADIUS_M = 25.0


def load_signals(path):
    """Светофоры из JS-массива window.OSM_SIGNALS_DATA / window.KSODD_SIGNALS.

    Префикс срезается текстово, JS не исполняется. У КСОДД координат может не
    быть — такие точки остаются в диагностике unmatched, а не теряются молча.
    """
    with open(path, encoding="utf-8") as f:
        text = f.read()
    stripped = text.lstrip()
    payload = stripped
    for prefix in SIGNAL_PREFIXES:
        if stripped.startswith(prefix):
            rest = stripped[len(prefix):].lstrip()
            if rest.startswith("="):
                rest = rest[1:]
            payload = rest
            break
    payload = payload.rstrip()
    if payload.endswith(";"):
        payload = payload[:-1]
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as e:
        raise CityMapError(f"не удалось разобрать светофоры {path}: {e}")
    if not isinstance(data, list):
        raise CityMapError(f"светофоры должны быть JSON-массивом: {path}")
    return data


def _signal_delay(entry):
    """Средняя задержка: avg_delay_s, иначе cycle_s/2, иначе 20 с."""
    for key in ("avg_delay_s", "cycle_s"):
        value = _as_float(entry.get(key))
        if value is not None and value > 0:
            return value / 2.0 if key == "cycle_s" else value
    return DEFAULT_SIGNAL_DELAY_S


def match_signals(node_lonlat, signals, radius_m=SIGNAL_MATCH_RADIUS_M):
    """Привязать точки светофоров к ближайшим узлам графа.

    Возвращает (traffic_lights, diagnostics): светофоры с node/cycle_s/
    avg_delay_s; диагностика — matched, duplicates (несколько сигналов на одном
    узле) и unmatched с причиной.
    """
    diag = {"matched": 0, "duplicates": 0, "unmatched": []}
    if not signals:
        return [], diag
    lat0 = 53.0
    if node_lonlat:
        lat0 = sum(lat for _lon, lat in node_lonlat.values()) / len(node_lonlat)
    m_lon = 111320.0 * math.cos(math.radians(lat0))
    m_lat = 111320.0
    step = max(float(radius_m), 20.0)
    grid = {}
    for nid, (lon, lat) in node_lonlat.items():
        key = (int(math.floor(lon * m_lon / step)),
               int(math.floor(lat * m_lat / step)))
        grid.setdefault(key, []).append(nid)
    span = int(math.ceil(float(radius_m) / step)) + 1
    lights = {}
    for entry in signals:
        if not isinstance(entry, dict):
            diag["unmatched"].append({"id": None,
                                      "reason": "элемент не объект"})
            continue
        sid = entry.get("id")
        lon = _as_float(entry.get("lon"))
        lat = _as_float(entry.get("lat"))
        if lon is None or lat is None:
            diag["unmatched"].append({
                "id": sid,
                "reason": "нет координат (КСОДД — только адрес)"})
            continue
        cx = int(math.floor(lon * m_lon / step))
        cy = int(math.floor(lat * m_lat / step))
        best = None
        for gx in range(cx - span, cx + span + 1):
            for gy in range(cy - span, cy + span + 1):
                for nid in grid.get((gx, gy), ()):
                    nlon, nlat = node_lonlat[nid]
                    dist = math.hypot((nlon - lon) * m_lon,
                                      (nlat - lat) * m_lat)
                    if dist <= radius_m and (best is None or dist < best[0]):
                        best = (dist, nid)
        if best is None:
            diag["unmatched"].append({
                "id": sid,
                "reason": f"нет узла в радиусе {radius_m:g} м"})
            continue
        nid = best[1]
        if nid in lights:
            diag["duplicates"] += 1
            continue
        cycle = _as_float(entry.get("cycle_s")) or 0.0
        lights[nid] = {"node": nid, "cycle_s": float(cycle),
                       "avg_delay_s": _signal_delay(entry)}
        diag["matched"] += 1
    return [lights[n] for n in sorted(lights)], diag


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
    width = float(edge["width_m"])
    if edge.get("oneway"):
        return width, "oneway"
    lanes_dir = edge.get("lanes_dir") or 0
    lanes = edge.get("lanes") or 0
    if lanes_dir > 0 and lanes > 0:
        return width * lanes_dir / lanes, "share"
    return width, "shared"


# ------------------------------------------------------------------ сборка
def build_shiftplan_input(graph, scenario, snow_cm=None, signals=None):
    """(data, diagnostics): городской граф + сценарий -> вход CONTRACT.md §1.

    ``signals`` — необязательный список точек светофоров (см. ``load_signals``);
    они привязываются к узлам и добавляются в ``traffic_lights``, не перекрывая
    явные светофоры сценария.
    """
    problems = []
    diag = {"dropped_zero_length": list(
        (graph.get("meta") or {}).get("dropped_zero_length") or []),
        "width": {"oneway": 0, "share": 0,
                  "shared": 0}, "shared_pairs": {"kept_by_reach": 0,
                  "kept_by_id": 0, "transit_only": 0},
            "required_selected": 0,
            "signals": {"matched": 0, "duplicates": 0, "unmatched": []}}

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

    # --- светофоры только из сценария (без выдуманных циклов)
    traffic_lights = []
    for i, tl in enumerate(scenario.get("traffic_lights") or []):
        key = _node_key(tl.get("node"), problems, f"traffic_lights[{i}]")
        if key is None or key not in known:
            problems.append(
                f"traffic_lights[{i}]: узел {tl.get('node')!r} отсутствует в графе")
            continue
        traffic_lights.append({
            "node": key,
            "cycle_s": float(tl.get("cycle_s") or 0.0),
            "avg_delay_s": float(tl.get("avg_delay_s") or 0.0),
        })

    # --- светофоры из файла сигналов (MAP-08): привязка к узлам, без дублей
    if signals:
        matched, sig_diag = match_signals(node_lonlat, signals)
        diag["signals"] = sig_diag
        have = {tl["node"] for tl in traffic_lights}
        for tl in matched:
            if tl["node"] in have:
                continue
            traffic_lights.append(tl)
            have.add(tl["node"])
        traffic_lights.sort(key=lambda tl: tl["node"])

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
    data = {
        "meta": {
            "name": meta.get("name", "city-map scenario"),
            "comment": (comment + " | " if comment else "") + source_note,
            "priority_weights": {str(k): v for k, v in weights.items()},
            "clearance_m": clearance,
        },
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
    if raw.get("oneway"):
        return False
    lanes_dir = raw.get("lanes_dir") or 0
    lanes = raw.get("lanes") or 0
    return not (lanes_dir > 0 and lanes > 0)


# ------------------------------------------------------------------------ CLI
def _parse_bbox(text):
    parts = [float(x) for x in str(text).split(",")]
    if len(parts) != 4:
        raise CityMapError(
            f"--bbox ожидает minlon,minlat,maxlon,maxlat, получено {text!r}")
    return parts


def main(argv=None):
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
    ap.add_argument("--signals", default=None,
                    help="файл светофоров: JS-массив window.OSM_SIGNALS_DATA "
                         "или window.KSODD_SIGNALS (привязка к узлам графа)")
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
        signals = load_signals(args.signals) if args.signals else None
        data, diag = build_shiftplan_input(graph, scenario,
                                           snow_cm=args.snow_cm,
                                           signals=signals)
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
    sig = diag.get("signals") or {}
    if sig.get("matched") or sig.get("unmatched"):
        print(f"signals: matched={sig.get('matched', 0)} "
              f"duplicates={sig.get('duplicates', 0)} "
              f"unmatched={len(sig.get('unmatched') or [])}")
    if args.diag:
        diag_out = dict(diag,
                        dropped_zero_length=diag["dropped_zero_length"])
        with open(args.diag, "w", encoding="utf-8") as f:
            json.dump(diag_out, f, ensure_ascii=False, indent=2)
        print(f"diag written: {args.diag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
