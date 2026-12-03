"""Валы, погрузка и вывоз самосвалами (событийная детерминированная симуляция).

- Вал возникает после завершения прохода: объём = длина × эффективная ширина
  прохода × высота снега; готовность = момент завершения прохода.
- Погрузка стартует не раньше готовности вала, прибытия погрузчика и прибытия
  самосвала; длительность = объём / производительность (ковш × циклы).
- Самосвал после погрузки едет на полигон и освобождается после разгрузки.
- Очередь валов -- по готовности (при равенстве сначала приоритетный коридор,
  затём id). Остатки (не успели/недостижимы) фиксируются явно.
"""

EPS = 1e-9


class _TravelCache:
    """Кэш времён/путей на время симуляции погрузки.

    Граф неизменён, а событийный цикл перебирает одни и те же пары src->dst
    сотни тысяч раз. Два уровня:

    * ``time(router, src, dst)`` — время плеча без пути. Считается одним
      ``Router.one_to_many`` на ПАРУ (класс машины, src): одна строка покрывает
      все валы сразу. Класс — (ширина, скорость): у машин одного класса
      одинаковый adjacency и одинаковые времена, поэтому строки переиспользуются
      между всеми погрузчиками/самосвалами.
    * ``travel_path(router, src, dst)`` — полное плечо (время, путь, рёбра);
      нужен только для выбранных событий (несколько штук на рейс), не для
      перебора всех кандидатов.

    ``Router.travel_path`` всегда возвращает кортеж (для недостижимого плеча —
    из трёх ``None``), поэтому ``dict.get`` без записи и означает промах.
    """

    def __init__(self, targets=None):
        self._targets = frozenset(targets) if targets is not None else None
        self._paths: dict[tuple[int, object, object], tuple] = {}
        self._rows: dict[tuple[float, float, object], dict] = {}

    def travel_path(self, router, src, dst) -> tuple:
        key = (id(router), src, dst)
        result = self._paths.get(key)
        if result is None:
            result = router.travel_path(src, dst)
            self._paths[key] = result
        return result

    def time(self, router, src, dst):
        if src == dst:
            return 0.0
        if self._targets is None:
            return self.travel_path(router, src, dst)[0]
        key = (router.width, router.speed, src)
        row = self._rows.get(key)
        if row is None:
            row = router.one_to_many(src, self._targets)
            self._rows[key] = row
        return row.get(dst)


def make_windrows(problem, plow_result):
    """Список валов из завершённых проходов плугов."""
    windrows = []
    road_events = []
    for plow in problem.plows:
        sim = plow_result[plow["id"]]["sim"]
        for task, end_s in sim["completions"]:
            edge = task.edge
            blade = float(plow["blade_width_m"])
            offset = task.pass_idx * blade + task.eff_width / 2.0
            line = problem.edge_geometry(edge)
            geom = problem.offset_right(line, offset)
            volume = float(edge["length_m"]) * task.eff_width * float(edge["snow_cm"]) / 100.0
            wid = f"В-{edge['id']}-{task.pass_idx}"
            windrows.append(
                {
                    "id": wid,
                    "edge_id": edge["id"],
                    "pass": task.pass_idx,
                    "priority": int(edge["priority"]),
                    "ready_s": end_s,
                    "volume_m3": volume,
                    "node": edge["to_node"],
                    "geometry": geom,
                }
            )
            road_events.append(
                {
                    "edge_id": edge["id"],
                    "pass": task.pass_idx,
                    "priority": int(edge["priority"]),
                    "cleared_at_s": end_s,
                    "windrow_id": wid,
                    "status": "cleared",
                }
            )
    return windrows, road_events


def _simulate_loading_single(problem, routers, windrows):
    """Карусель погрузчик--самосвал--полигон для одного погрузчика.

    Возвращает loads, таймлайн погрузчика, самосвалы и список остатков.
    Сохранено как отдельный путь, чтобы поведение с одним погрузчиком осталось
    побайтово прежним (золотые тесты на детерминизм)."""
    if not problem.loaders:
        raise ValueError("во входе нет погрузчиков: нужен хотя бы один (vehicles.loaders[0])")
    loader = problem.loaders[0]
    lrouter = routers[loader["id"]]
    cache = _TravelCache()
    bucket = float(loader.get("bucket_m3", 0))
    cycle = float(loader.get("cycle_s", 0))
    if bucket <= 0 or cycle <= 0:
        raise ValueError(
            f"погрузчик {loader.get('id')!r}: bucket_m3 и cycle_s "
            f"должны быть > 0 (получено {bucket:g}, {cycle:g})"
        )
    rate = bucket / cycle
    shift_end = float(loader["shift_end_s"])
    dump_node = problem.dump["node"]
    unload_s = float(problem.dump["unload_s"])

    queue = sorted(windrows, key=lambda w: (w["ready_s"], -w["priority"], w["edge_id"], w["pass"]))
    for w in windrows:
        w["remaining_m3"] = w["volume_m3"]
        w["loaded_m3"] = 0.0

    trucks = []
    for t in problem.trucks:
        trucks.append(
            {
                "veh": t,
                "id": t["id"],
                "avail_s": float(t["shift_start_s"]),
                "shift_end": float(t.get("shift_end_s", shift_end)),
                "node": t["start_node"],
                "timeline": [],
                "router": routers[t["id"]],
            }
        )

    def line(router, path):
        return router.path_geometry(path)

    loader_avail = float(loader["shift_start_s"])
    loader_node = loader["base_node"]
    loader_tl = []
    loads = []
    event_seq = 0

    for w in queue:
        if w["remaining_m3"] <= EPS:
            continue
        if loader_avail >= shift_end - EPS:
            break  # смена погрузчика закончилась: остальное уйдёт в остатки
        travel, path, edge_ids = cache.travel_path(lrouter, loader_node, w["node"])
        if travel is None:
            w["leftover_reason"] = "погрузчик не достигает вала"
            continue
        arrive = loader_avail + travel
        if travel > EPS:
            loader_tl.append(
                {
                    "kind": "travel",
                    "start_s": loader_avail,
                    "end_s": arrive,
                    "from_node": loader_node,
                    "to_node": w["node"],
                    "purpose": "to_windrow",
                    "edge_ids": edge_ids,
                    "path": path,
                }
            )
        loader_node = w["node"]
        loader_avail = arrive
        if loader_avail < w["ready_s"]:
            loader_tl.append(
                {
                    "kind": "wait",
                    "start_s": loader_avail,
                    "end_s": w["ready_s"],
                    "point_node": w["node"],
                    "reason": "windrow_not_ready",
                }
            )
            loader_avail = w["ready_s"]

        # отгружаем вал самосвалами подряд, пока есть объём и смена
        while w["remaining_m3"] > EPS and loader_avail < shift_end - EPS:
            best = None
            unreachable_dump = 0
            for tr in sorted(trucks, key=lambda x: x["id"]):
                truck_end = float(tr["shift_end"])
                if truck_end <= EPS or tr["avail_s"] >= truck_end - EPS:
                    continue
                tt, tpath, tedge_ids = cache.travel_path(tr["router"], tr["node"], w["node"])
                if tt is None:
                    continue
                arrive_tr = tr["avail_s"] + tt
                amount = min(w["remaining_m3"], float(tr["veh"]["capacity_m3"]))
                start = max(loader_avail, arrive_tr)
                if start >= shift_end - EPS or start >= truck_end - EPS:
                    continue
                td, dpath, dedge_ids = cache.travel_path(tr["router"], w["node"], dump_node)
                if td is None:
                    # Полигон недостижим для этой машины: нулевой перегон
                    # «вывозил» снег телепортом и освобождал самосвал раньше.
                    unreachable_dump += 1
                    continue
                # Смена самосвала: рейс должен целиком уложиться до shift_end_s
                if start + amount / rate + td + unload_s > truck_end + EPS:
                    continue
                key = (arrive_tr, tr["id"])
                if best is None or key < best[0]:
                    best = (key, tr, tt, tpath, tedge_ids, td, dpath, dedge_ids)
            if best is None:
                w["leftover_reason"] = (
                    "ни один самосвал не может доехать до полигона"
                    if unreachable_dump
                    else "ни один самосвал не успевает до конца смены"
                )
                break
            (_, tr, tt, tpath, tedge_ids, td, dpath, dedge_ids) = best
            arrive_tr = tr["avail_s"] + tt
            start = max(loader_avail, arrive_tr)
            if tt > EPS:
                tr["timeline"].append(
                    {
                        "kind": "travel",
                        "start_s": tr["avail_s"],
                        "end_s": arrive_tr,
                        "from_node": tr["node"],
                        "to_node": w["node"],
                        "purpose": "to_windrow",
                        "edge_ids": tedge_ids,
                        "path": tpath,
                    }
                )
            if arrive_tr < loader_avail:
                tr["timeline"].append(
                    {
                        "kind": "wait",
                        "start_s": arrive_tr,
                        "end_s": loader_avail,
                        "point_node": w["node"],
                        "reason": "loader_busy",
                    }
                )
            amount = min(w["remaining_m3"], float(tr["veh"]["capacity_m3"]))
            dur = amount / rate
            end = start + dur
            event_seq += 1
            eid = f"З-{event_seq:03d}"
            loads.append(
                {
                    "event_id": eid,
                    "windrow_id": w["id"],
                    "edge_id": w["edge_id"],
                    "loader_id": loader["id"],
                    "truck_id": tr["id"],
                    "start_s": start,
                    "end_s": end,
                    "volume_m3": amount,
                }
            )
            loader_tl.append(
                {
                    "kind": "load",
                    "start_s": start,
                    "end_s": end,
                    "event_id": eid,
                    "windrow_id": w["id"],
                    "volume_m3": amount,
                    "point_node": w["node"],
                }
            )
            tr["timeline"].append(
                {
                    "kind": "load",
                    "start_s": start,
                    "end_s": end,
                    "event_id": eid,
                    "windrow_id": w["id"],
                    "volume_m3": amount,
                    "point_node": w["node"],
                }
            )
            w["remaining_m3"] -= amount
            w["loaded_m3"] += amount
            loader_avail = end
            # самосвал везёт на полигон и освобождается после разгрузки
            arr_dump = end + td
            if td > EPS:
                tr["timeline"].append(
                    {
                        "kind": "travel",
                        "start_s": end,
                        "end_s": arr_dump,
                        "from_node": w["node"],
                        "to_node": dump_node,
                        "purpose": "to_dump",
                        "edge_ids": dedge_ids,
                        "path": dpath,
                    }
                )
            tr["timeline"].append(
                {
                    "kind": "dump",
                    "start_s": arr_dump,
                    "end_s": arr_dump + unload_s,
                    "volume_m3": amount,
                    "point_node": dump_node,
                }
            )
            tr["avail_s"] = arr_dump + unload_s
            tr["node"] = dump_node

    # возврат погрузчика на базу (для таймлайна)
    back, bpath, bedge_ids = cache.travel_path(lrouter, loader_node, loader["base_node"])
    if back is not None and back > EPS:
        loader_tl.append(
            {
                "kind": "travel",
                "start_s": loader_avail,
                "end_s": loader_avail + back,
                "from_node": loader_node,
                "to_node": loader["base_node"],
                "purpose": "return",
                "edge_ids": bedge_ids,
                "path": bpath,
            }
        )
        loader_avail += back

    leftovers = []
    for w in windrows:
        w["leftover_m3"] = w["remaining_m3"]
        if w["remaining_m3"] > EPS:
            leftovers.append(
                {
                    "windrow_id": w["id"],
                    "edge_id": w["edge_id"],
                    "volume_m3": w["remaining_m3"],
                    "reason": w.get("leftover_reason", "смена закончилась, вал не вывезен"),
                }
            )
        del w["remaining_m3"]

    return loads, loader_tl, trucks, leftovers


def _simulate_loading_multi(problem, routers, windrows):
    """Event-driven pool of N loaders sharing the truck fleet.

    At each step the earliest feasible (loader, windrow, truck) load is
    scheduled; ties break deterministically by ``(start, loader_id, windrow_id,
    truck_id)``. A loader's ``free_at`` only advances, so its load events never
    overlap; windrow volume is decremented per load, so nothing is loaded twice.
    Returns ``loads, {loader_id: timeline}, trucks, leftovers``.
    """
    dump_node = problem.dump["node"]
    unload_s = float(problem.dump["unload_s"])
    fallback_shift_end = max(float(l["shift_end_s"]) for l in problem.loaders)
    # Узлы, которые встречаются как src/dst плеч погрузки: все валы, полигон,
    # базы погрузчиков и старты самосвалов. По ним заранее кэшируются строки
    # one_to_many (по классу машины), а не Dijkstra на каждую пару.
    targets = {w["node"] for w in windrows}
    targets.add(dump_node)
    targets.update(ld["base_node"] for ld in problem.loaders)
    targets.update(tr["start_node"] for tr in problem.trucks)
    cache = _TravelCache(targets)

    for w in windrows:
        w["remaining_m3"] = w["volume_m3"]
        w["loaded_m3"] = 0.0
        w.pop("leftover_reason", None)

    loaders = []
    for loader in problem.loaders:
        bucket = float(loader.get("bucket_m3", 0))
        cycle = float(loader.get("cycle_s", 0))
        if bucket <= 0 or cycle <= 0:
            raise ValueError(
                f"погрузчик {loader.get('id')!r}: bucket_m3 и cycle_s "
                f"должны быть > 0 (получено {bucket:g}, {cycle:g})"
            )
        loaders.append(
            {
                "id": loader["id"],
                "veh": loader,
                "router": routers[loader["id"]],
                "rate": bucket / cycle,
                "free_at": float(loader["shift_start_s"]),
                "shift_end": float(loader["shift_end_s"]),
                "node": loader["base_node"],
                "timeline": [],
                "loaded_m3": 0.0,
                "busy_s": 0.0,
                "loads": 0,
            }
        )

    trucks = []
    for truck in problem.trucks:
        capacity = float(truck.get("capacity_m3", 0))
        if capacity <= 0:
            continue
        trucks.append(
            {
                "id": truck["id"],
                "veh": truck,
                "router": routers[truck["id"]],
                "capacity": capacity,
                "avail_s": float(truck["shift_start_s"]),
                "shift_end": float(truck.get("shift_end_s", fallback_shift_end)),
                "node": truck["start_node"],
                "timeline": [],
            }
        )

    loads = []
    event_seq = 0

    def best_event():
        best = None
        for w in windrows:
            if w["remaining_m3"] <= EPS:
                continue
            w_node = w["node"]
            w_ready = w["ready_s"]
            remaining = w["remaining_m3"]
            # Времена плеч самосвалов зависят только от (класс, узел->вал),
            # не от погрузчика: строки one_to_many переиспользуются на все
            # погрузчики. Пути берём только для выбранного события.
            truck_legs = []
            for tr in trucks:
                if tr["avail_s"] >= tr["shift_end"] - EPS:
                    continue
                ttravel = cache.time(tr["router"], tr["node"], w_node)
                if ttravel is None:
                    continue
                dtravel = cache.time(tr["router"], w_node, dump_node)
                if dtravel is None:
                    continue
                truck_legs.append((tr, ttravel, dtravel))
            if not truck_legs:
                continue
            for ld in loaders:
                if ld["free_at"] >= ld["shift_end"] - EPS:
                    continue
                ltravel = cache.time(ld["router"], ld["node"], w_node)
                if ltravel is None:
                    continue
                arrive_l = ld["free_at"] + ltravel
                ready = arrive_l if arrive_l > w_ready else w_ready
                if ready >= ld["shift_end"] - EPS:
                    continue
                for tr, ttravel, dtravel in truck_legs:
                    arrive_t = tr["avail_s"] + ttravel
                    start = ready if ready > arrive_t else arrive_t
                    if start >= ld["shift_end"] - EPS or start >= tr["shift_end"] - EPS:
                        continue
                    amount = remaining if remaining < tr["capacity"] else tr["capacity"]
                    duration = amount / ld["rate"]
                    if start + duration + dtravel + unload_s > tr["shift_end"] + EPS:
                        continue
                    key = (start, ld["id"], w["id"], tr["id"])
                    if best is None or key < best[0]:
                        best = (
                            key,
                            ld,
                            w,
                            tr,
                            ltravel,
                            arrive_l,
                            ttravel,
                            arrive_t,
                            dtravel,
                            amount,
                            duration,
                            start,
                        )
        return best

    while True:
        best = best_event()
        if best is None:
            break
        (
            _key,
            ld,
            w,
            tr,
            ltravel,
            arrive_l,
            ttravel,
            arrive_t,
            dtravel,
            amount,
            duration,
            start,
        ) = best
        end = start + duration
        # Пути (и edge_ids) нужны только для выбранного события: по одной
        # Dijkstra на плечо, а не на каждого кандидата перебора.
        _, lpath, ledge_ids = cache.travel_path(ld["router"], ld["node"], w["node"])
        _, tpath, tedge_ids = cache.travel_path(tr["router"], tr["node"], w["node"])
        _, dpath, dedge_ids = cache.travel_path(tr["router"], w["node"], dump_node)

        if ltravel > EPS:
            ld["timeline"].append(
                {
                    "kind": "travel",
                    "start_s": ld["free_at"],
                    "end_s": arrive_l,
                    "from_node": ld["node"],
                    "to_node": w["node"],
                    "purpose": "to_windrow",
                    "edge_ids": ledge_ids,
                    "path": lpath,
                }
            )
        if arrive_l < w["ready_s"]:
            ld["timeline"].append(
                {
                    "kind": "wait",
                    "start_s": arrive_l,
                    "end_s": w["ready_s"],
                    "point_node": w["node"],
                    "reason": "windrow_not_ready",
                }
            )
        if ttravel > EPS:
            tr["timeline"].append(
                {
                    "kind": "travel",
                    "start_s": tr["avail_s"],
                    "end_s": arrive_t,
                    "from_node": tr["node"],
                    "to_node": w["node"],
                    "purpose": "to_windrow",
                    "edge_ids": tedge_ids,
                    "path": tpath,
                }
            )
        if arrive_t < start - EPS:
            tr["timeline"].append(
                {
                    "kind": "wait",
                    "start_s": arrive_t,
                    "end_s": start,
                    "point_node": w["node"],
                    "reason": "loader_busy",
                }
            )

        event_seq += 1
        eid = f"З-{event_seq:03d}"
        loads.append(
            {
                "event_id": eid,
                "windrow_id": w["id"],
                "edge_id": w["edge_id"],
                "loader_id": ld["id"],
                "truck_id": tr["id"],
                "start_s": start,
                "end_s": end,
                "volume_m3": amount,
            }
        )
        load_leg = {
            "kind": "load",
            "start_s": start,
            "end_s": end,
            "event_id": eid,
            "windrow_id": w["id"],
            "volume_m3": amount,
            "point_node": w["node"],
        }
        ld["timeline"].append(dict(load_leg))
        tr["timeline"].append(dict(load_leg))
        w["remaining_m3"] -= amount
        w["loaded_m3"] += amount
        ld["loaded_m3"] += amount
        ld["busy_s"] += duration
        ld["loads"] += 1
        ld["free_at"] = end
        ld["node"] = w["node"]

        arr_dump = end + dtravel
        if dtravel > EPS:
            tr["timeline"].append(
                {
                    "kind": "travel",
                    "start_s": end,
                    "end_s": arr_dump,
                    "from_node": w["node"],
                    "to_node": dump_node,
                    "purpose": "to_dump",
                    "edge_ids": dedge_ids,
                    "path": dpath,
                }
            )
        tr["timeline"].append(
            {
                "kind": "dump",
                "start_s": arr_dump,
                "end_s": arr_dump + unload_s,
                "volume_m3": amount,
                "point_node": dump_node,
            }
        )
        tr["avail_s"] = arr_dump + unload_s
        tr["node"] = dump_node

    for ld in loaders:
        back, bpath, bedge_ids = cache.travel_path(ld["router"], ld["node"], ld["veh"]["base_node"])
        if back is not None and back > EPS:
            ld["timeline"].append(
                {
                    "kind": "travel",
                    "start_s": ld["free_at"],
                    "end_s": ld["free_at"] + back,
                    "from_node": ld["node"],
                    "to_node": ld["veh"]["base_node"],
                    "purpose": "return",
                    "edge_ids": bedge_ids,
                    "path": bpath,
                }
            )
            ld["free_at"] += back

    leftovers = []
    for w in windrows:
        w["leftover_m3"] = w["remaining_m3"]
        if w["remaining_m3"] > EPS:
            leftovers.append(
                {
                    "windrow_id": w["id"],
                    "edge_id": w["edge_id"],
                    "volume_m3": w["remaining_m3"],
                    "reason": w.get("leftover_reason", "смена закончилась, вал не вывезен"),
                }
            )
        del w["remaining_m3"]

    return loads, {ld["id"]: ld["timeline"] for ld in loaders}, trucks, leftovers


def simulate_loading(problem, routers, windrows):
    """Погрузка/вывоз. Один погрузчик -- прежний детерминированный путь,
    несколько -- пул погрузчиков с общим парком самосвалов (T3.1).

    Возвращает ``(loads, {loader_id: timeline}, trucks, leftovers)``."""
    if not problem.loaders:
        raise ValueError("во входе нет погрузчиков: нужен хотя бы один")
    if len(problem.loaders) == 1:
        loads, timeline, trucks, leftovers = _simulate_loading_single(problem, routers, windrows)
        return loads, {problem.loaders[0]["id"]: timeline}, trucks, leftovers
    return _simulate_loading_multi(problem, routers, windrows)
