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


def simulate_loading(problem, routers, windrows):
    """Карусель погрузчик--самосвал--полигон. Возвращает loads, timelines,
    обновлённые валы (loaded/leftover) и список остатков."""
    if not problem.loaders:
        raise ValueError("во входе нет погрузчиков: нужен хотя бы один (vehicles.loaders[0])")
    loader = problem.loaders[0]
    lrouter = routers[loader["id"]]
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
        travel, path, edge_ids = lrouter.travel_path(loader_node, w["node"])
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
                tt, tpath, tedge_ids = tr["router"].travel_path(tr["node"], w["node"])
                if tt is None:
                    continue
                arrive_tr = tr["avail_s"] + tt
                amount = min(w["remaining_m3"], float(tr["veh"]["capacity_m3"]))
                start = max(loader_avail, arrive_tr)
                if start >= shift_end - EPS or start >= truck_end - EPS:
                    continue
                td, dpath, dedge_ids = tr["router"].travel_path(w["node"], dump_node)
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
    back, bpath, bedge_ids = lrouter.travel_path(loader_node, loader["base_node"])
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
