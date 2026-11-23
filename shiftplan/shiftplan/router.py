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
            t = float(e["length_m"]) / speed_ms
            self.adj.setdefault(e["from_node"], []).append(
                (e["to_node"], t, e["id"]))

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
            for v, t, eid in self.adj.get(u, []):
                nd = d + t + self.delay_at(v)
                if nd < dist.get(v, float("inf")) - 1e-12:
                    dist[v] = nd
                    prev[v] = (u, t + self.delay_at(v), eid)
                    heapq.heappush(pq, (nd, v))
        if dst not in dist:
            return None, None, None
        path = [dst]
        edges = []
        while path[-1] != src:
            u, _t, eid = prev[path[-1]]
            path.append(u)
            edges.append(eid)
        path.reverse()
        edges.reverse()
        return dist[dst], path, edges

    def travel(self, src, dst):
        """(время_с, путь_узлов). Недостижимо -> (None, None)."""
        t, path, _edges = self.travel_path(src, dst)
        return t, path

    def path_geometry(self, path):
        return [self.problem.node_lonlat(n) for n in path]

    def legs(self, path):
        """Разбивка пути на рёбра: [(to_node, time_s, edge_id)] по порядку."""
        out = []
        for u, v in zip(path, path[1:]):
            for w, t, eid in self.adj.get(u, []):
                if w == v:
                    out.append((v, t + self.delay_at(v), eid))
                    break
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
