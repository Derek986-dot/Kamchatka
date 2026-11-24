# -*- coding: utf-8 -*-
"""Маршрутизация по времени для класса техники.

Dijkstra по направленному графу; ребро доступно, если соблюдён габарит
(ширина машины + зазор <= ширины дороги). Светофор: средняя задержка
добавляется при въезде в узел со светофором. Все величины детерминированы.
"""
import heapq


class Router:
    def __init__(self, problem, vehicle_width_m, speed_ms):
        self.problem = problem
        self.speed = speed_ms
        self.adj = {}
        for e in problem.passable_edges(vehicle_width_m):
            duration = float(e["length_m"]) / speed_ms
            cost = duration * problem.travel_multiplier(e)
            self.adj.setdefault(e["from_node"], []).append(
                (e["to_node"], cost, duration, e["id"]))

    def delay_at(self, node):
        return self.problem.traffic_lights.get(node, 0.0)

    def travel_path(self, src, dst):
        """(время_с, путь_узлов, путь_рёбер [edge_id по порядку]).

        ID рёбер запоминаются в prev ещё в Dijkstra, поэтому при
        параллельных рёбрах между парой узлов восстанавливается ровно то
        ребро, по которому шёл кратчайший путь. Недостижимо -> (None, None, None).
        """
        if src == dst:
            return 0.0, [src], []
        dist = {src: 0.0}
        prev = {}
        pq = [(0.0, src)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, float("inf")) + 1e-12:
                continue
            if u == dst:
                break
            for v, cost, duration, eid in self.adj.get(u, []):
                delay = self.delay_at(v)
                nd = d + cost + delay
                if nd < dist.get(v, float("inf")) - 1e-12:
                    dist[v] = nd
                    prev[v] = (u, duration + delay, eid)
                    heapq.heappush(pq, (nd, v))
        if dst not in dist:
            return None, None, None
        path = [dst]
        edges = []
        actual = 0.0
        while path[-1] != src:
            u, step_time, eid = prev[path[-1]]
            path.append(u)
            edges.append(eid)
            actual += step_time
        path.reverse()
        edges.reverse()
        return actual, path, edges

    def travel(self, src, dst):
        """(время_с, путь_узлов). Недостижимо -> (None, None)."""
        t, path, _edges = self.travel_path(src, dst)
        return t, path

    def reachable_from(self, src):
        """Множество узлов, достижимых из src (по дугам, доступным машине)."""
        dist = {src: 0.0}
        pq = [(0.0, src)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, float("inf")) + 1e-12:
                continue
            for v, cost, _duration, _eid in self.adj.get(u, []):
                nd = d + cost + self.delay_at(v)
                if nd < dist.get(v, float("inf")) - 1e-12:
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        return set(dist)

    def reachable_to(self, dst):
        """Множество узлов, из которых достижим dst (обход по обращённым дугам).

        Задержка светофора относится к въезду в узел головы дуги, поэтому в
        обращённом графе она добавляется к весу дуги заранее (при релаксации
        из головы). Для чистой достижимости это эквивалентно.
        """
        radj = {}
        for u, arcs in self.adj.items():
            for v, cost, _duration, _eid in arcs:
                radj.setdefault(v, []).append((u, cost + self.delay_at(v)))
        dist = {dst: 0.0}
        pq = [(0.0, dst)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, float("inf")) + 1e-12:
                continue
            for v, t in radj.get(u, []):
                nd = d + t
                if nd < dist.get(v, float("inf")) - 1e-12:
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        return set(dist)

    def one_to_many(self, src, targets):
        """Времена от src до каждого из targets одним Dijkstra.

        Та же логика времени, что в travel (задержка при въезде в узел),
        с остановкой после достижения всех целей. Возвращает
        {target: время_с} только для достижимых целей (src -> 0.0).
        """
        targets = set(targets)
        res = {}
        if src in targets:
            res[src] = 0.0
            targets.discard(src)
        if not targets:
            return res
        dist = {src: 0.0}
        actual = {src: 0.0}
        pq = [(0.0, src)]
        while pq and targets:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, float("inf")) + 1e-12:
                continue
            if u in targets:
                res[u] = actual[u]
                targets.discard(u)
                if not targets:
                    break
            for v, cost, duration, _eid in self.adj.get(u, []):
                delay = self.delay_at(v)
                nd = d + cost + delay
                if nd < dist.get(v, float("inf")) - 1e-12:
                    dist[v] = nd
                    actual[v] = actual[u] + duration + delay
                    heapq.heappush(pq, (nd, v))
        return res

    def path_geometry(self, path, edge_ids=None):
        """Полилиния пути: по геометрии рёбер, если известны их id.

        Без ``edge_ids`` — прежнее поведение (ломаная по узлам).
        """
        if edge_ids:
            coords = self.problem.path_geometry(edge_ids)
            if len(coords) >= 2:
                return coords
        return [self.problem.node_lonlat(n) for n in path]

    def legs(self, path):
        """Разбивка пути на рёбра: [(to_node, time_s, edge_id)] по порядку.

        Параллельные дуги (несколько рёбер u -> v): выбирается дуга с
        минимальным временем — та же, что попадает в путь в travel (Dijkstra
        релаксирует дугу только при улучшении, поэтому в путь попадает
        минимальная по времени дуга пары; при равном времени — первая по
        порядку adjacency). До исправления бралось ребро по порядку списка,
        и при параллельной более медленной дуге legs расходился с travel.
        """
        out = []
        for u, v in zip(path, path[1:]):
            best = None
            for w, cost, duration, eid in self.adj.get(u, []):
                if w != v:
                    continue
                if best is None or cost < best[1] - 1e-12:
                    best = (w, cost, duration, eid)
            if best is not None:
                out.append((v, best[2] + self.delay_at(v), best[3]))
        return out


def build_routers(problem):
    """Роутеры для каждой машины: плуги (холостой ход), погрузчик, самосвалы."""
    routers = {}
    for p in problem.plows:
        routers[p["id"]] = Router(problem, p["width_m"],
                                  problem.empty_speed_ms(p))
    for l in problem.loaders:
        routers[l["id"]] = Router(problem, l["width_m"],
                                  problem.empty_speed_ms(l))
    for t in problem.trucks:
        routers[t["id"]] = Router(problem, t["width_m"],
                                  problem.empty_speed_ms(t))
    return routers
