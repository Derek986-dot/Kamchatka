#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает out/check_map.html (один файл, без сети) из out/graph_v2.json и out/zones.json."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
g = json.load(open(os.path.join(ROOT, "out", "graph_v2.json"), encoding="utf-8"))
zj = json.load(open(os.path.join(ROOT, "out", "zones.json"), encoding="utf-8"))
WS = ["osm_width", "lanes", "default"]; LS = ["osm", "default"]
edges = []
for e in g["edges"]:
    edges.append([e["name"] or "", e["highway"], e["lanes"], e["width_m"], WS.index(e["width_source"]),
                  LS.index(e["lanes_source"]), e["zone"], e["priority"], 1 if e["reverse_edge_id"] else 0,
                  e["length_m"], [round(c, 5) for p in e["geometry"] for c in p]])
data = dict(edges=edges, ws=WS, hulls=[z["hull_geojson"]["geometry"]["coordinates"][0] for z in zj["zones"]],
            nodes=[[round(n["lon"], 5), round(n["lat"], 5), n["zone"]] for n in g["nodes"]],
            depot=g["meta"].get("depot_node"), dump=g["meta"].get("dump_node"))
html = open(os.path.join(ROOT, "prep", "check_map.template.html"), encoding="utf-8").read()
html = html.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
open(os.path.join(ROOT, "out", "check_map.html"), "w", encoding="utf-8").write(html)
print("check_map.html: %.2f МБ" % (len(html.encode()) / 1e6))
