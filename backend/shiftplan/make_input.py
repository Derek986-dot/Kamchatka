# -*- coding: utf-8 -*-
"""Генератор детерминированного синтетического входа для расчёта смены.

Запуск:  python make_input.py            -> перезапишет data/examples/input.json
Вход полностью синтетический: координаты условные (окрестности Петропавловска),
длины рёбер заданы явно, никаких случайных величин и обращений к сети.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

NODES = {
    # id: [lon, lat]
    0:  [158.6000, 53.0000],   # база (точка загрузки / старт машин)
    1:  [158.6050, 53.0000],
    2:  [158.6100, 53.0000],   # узел со светофором
    3:  [158.6150, 53.0000],
    4:  [158.6050, 53.0050],
    5:  [158.6100, 53.0050],
    6:  [158.6150, 53.0050],
    7:  [158.6000, 53.0050],
    8:  [158.6050, 53.0100],
    9:  [158.6100, 53.0100],
    10: [158.6150, 53.0100],
    11: [158.6200, 53.0000],   # подъезд к полигону
    12: [158.6150, 53.0025],   # тупиковый узел узкой дороги
}

# (name, from, to, length_m, lanes, width_m, snow_cm, slope_pct, priority) -- ось,
# генератор добавляет обратное направление с теми же параметрами.
AXES = [
    ("A", 0, 1, 380, 2, 9.0, 3, 0, 1),   # коридор (автобусный, приоритет 1)
    ("B", 1, 2, 310, 2, 9.0, 3, 0, 1),   # коридор через светофор
    ("C", 2, 3, 310, 2, 9.0, 3, 0, 1),   # коридор
    ("D", 2, 5, 560, 2, 9.0, 3, 0, 1),   # коридор, чуть больше снег
    ("G", 1, 4, 560, 1, 6.0, 3, 0, 2),
    ("E", 4, 5, 560, 1, 6.0, 5, 4, 2),   # уклон 4%
    ("F", 5, 6, 560, 1, 6.0, 3, 0, 2),
    ("H", 4, 7, 560, 1, 3.0, 7, 0, 3),  # узкая, доступна узкому плугу
    ("I", 7, 8, 560, 1, 5.0, 12, 8, 2),  # сильный снег + уклон 8%
    ("J", 8, 9, 310, 1, 7.0, 3, 0, 3),
    ("K", 9, 10, 310, 1, 7.0, 3, 0, 3),
    ("L", 6, 10, 560, 1, 6.0, 6, 3, 3),
    ("M", 3, 11, 310, 1, 6.0, 3, 0, 3),  # подъезд к полигону
]

# Направленные узкие рёбра в тупик: недостижимы ни для одной машины (2.4 м < 2.5 м).
NARROW = [
    ("N1", 3, 12, 300, 1, 2.4, 4, 2, 3),
    ("N2", 12, 3, 300, 1, 2.4, 4, 2, 3),
]


def build_edges():
    edges = []
    for name, u, v, ln, lanes, width, snow, slope, prio in AXES:
        edges.append(dict(id=f"{name}1", from_node=u, to_node=v, length_m=ln,
                          lanes=lanes, width_m=width, snow_cm=snow,
                          slope_pct=slope, priority=prio, required=True))
        edges.append(dict(id=f"{name}2", from_node=v, to_node=u, length_m=ln,
                          lanes=lanes, width_m=width, snow_cm=snow,
                          slope_pct=slope, priority=prio, required=True))
    for name, u, v, ln, lanes, width, snow, slope, prio in NARROW:
        edges.append(dict(id=name, from_node=u, to_node=v, length_m=ln,
                          lanes=lanes, width_m=width, snow_cm=snow,
                          slope_pct=slope, priority=prio, required=True))
    return edges


def build_input():
    return {
        "meta": {
            "name": "synthetic-shiftplan-demo",
            "comment": "Детерминированный синтетический вход; координаты условные.",
            "zone": "kamchatka-demo",
            "tz": "Asia/Kamchatka",
            "scale_start_utc": "2026-11-23T00:00:00+12:00",
            "priority_weights": {"1": 10.0, "2": 3.0, "3": 1.0},
            "clearance_m": 0.5,
        },
        "nodes": [{"id": i, "lon": c[0], "lat": c[1]} for i, c in sorted(NODES.items())],
        "edges": build_edges(),
        "traffic_lights": [
            {"node": 2, "cycle_s": 90.0, "avg_delay_s": 30.0}
        ],
        "load_points": [{"node": 0, "name": "База"}],
        "dump": {
            "node": 11,
            "name": "Снежный полигон",
            "unload_s": 120.0,
            "polygon": [
                [158.6190, 53.0005], [158.6210, 53.0005],
                [158.6210, 53.0000], [158.6190, 53.0000],
            ],
        },
        "vehicles": {
            "plows": [
                {"id": "П-01", "blade_width_m": 3.0, "width_m": 2.6,
                 "v_work_kmh": 15.0,                  "v_empty_kmh": 60.0,
                 "snow_ref_cm": 4.0,
                 "start_node": 0, "end_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
                {"id": "П-02", "blade_width_m": 1.7, "width_m": 2.0,
                 "v_work_kmh": 12.0, "v_empty_kmh": 60.0,
                 "snow_ref_cm": 4.0,
                 "start_node": 0, "end_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
            ],
            "loaders": [
                {"id": "Погрузчик-01", "width_m": 2.5,
                 "v_empty_kmh": 30.0,
                 "bucket_m3": 4.0, "cycle_s": 16.0,
                 "base_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
            ],
            "trucks": [
                {"id": "Самосвал-01", "capacity_m3": 12.0, "width_m": 2.5,
                 "v_empty_kmh": 60.0,
                 "start_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
                {"id": "Самосвал-02", "capacity_m3": 20.0, "width_m": 2.6,
                 "v_empty_kmh": 60.0,
                 "start_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0},
            ],
        },
    }


def main():
    data = build_input()
    out = os.path.normpath(os.path.join(HERE, "..", "..", "data", "examples",
                                       "input.json"))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=False)
        f.write("\n")
    print(f"written: {out}")
    print(f"nodes={len(data['nodes'])} edges={len(data['edges'])} "
          f"vehicles={sum(len(v) for v in data['vehicles'].values())}")


if __name__ == "__main__":
    main()
