// ����-������: ������� ��������� ��������� shiftplan (������������� �������� � ������������ ����).
// ��������: shiftplan/input.json � work/shiftplan/out/plan.json. �� ������������� �������.
window.SP = window.SP || {};
SP.DEMO_INPUT = {
  "meta": {
    "name": "synthetic-shiftplan-demo",
    "comment": "Детерминированный синтетический вход; координаты условные.",
    "priority_weights": {
      "1": 10.0,
      "2": 3.0,
      "3": 1.0
    },
    "clearance_m": 0.5
  },
  "nodes": [
    {
      "id": 0,
      "lon": 158.6,
      "lat": 53.0
    },
    {
      "id": 1,
      "lon": 158.605,
      "lat": 53.0
    },
    {
      "id": 2,
      "lon": 158.61,
      "lat": 53.0
    },
    {
      "id": 3,
      "lon": 158.615,
      "lat": 53.0
    },
    {
      "id": 4,
      "lon": 158.605,
      "lat": 53.005
    },
    {
      "id": 5,
      "lon": 158.61,
      "lat": 53.005
    },
    {
      "id": 6,
      "lon": 158.615,
      "lat": 53.005
    },
    {
      "id": 7,
      "lon": 158.6,
      "lat": 53.005
    },
    {
      "id": 8,
      "lon": 158.605,
      "lat": 53.01
    },
    {
      "id": 9,
      "lon": 158.61,
      "lat": 53.01
    },
    {
      "id": 10,
      "lon": 158.615,
      "lat": 53.01
    },
    {
      "id": 11,
      "lon": 158.62,
      "lat": 53.0
    },
    {
      "id": 12,
      "lon": 158.615,
      "lat": 53.0025
    }
  ],
  "edges": [
    {
      "id": "A1",
      "from_node": 0,
      "to_node": 1,
      "length_m": 380,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "A2",
      "from_node": 1,
      "to_node": 0,
      "length_m": 380,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "B1",
      "from_node": 1,
      "to_node": 2,
      "length_m": 310,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "B2",
      "from_node": 2,
      "to_node": 1,
      "length_m": 310,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "C1",
      "from_node": 2,
      "to_node": 3,
      "length_m": 310,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "C2",
      "from_node": 3,
      "to_node": 2,
      "length_m": 310,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "D1",
      "from_node": 2,
      "to_node": 5,
      "length_m": 560,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "D2",
      "from_node": 5,
      "to_node": 2,
      "length_m": 560,
      "lanes": 2,
      "width_m": 9.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 1,
      "required": true
    },
    {
      "id": "G1",
      "from_node": 1,
      "to_node": 4,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 2,
      "required": true
    },
    {
      "id": "G2",
      "from_node": 4,
      "to_node": 1,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 2,
      "required": true
    },
    {
      "id": "E1",
      "from_node": 4,
      "to_node": 5,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 5,
      "slope_pct": 4,
      "priority": 2,
      "required": true
    },
    {
      "id": "E2",
      "from_node": 5,
      "to_node": 4,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 5,
      "slope_pct": 4,
      "priority": 2,
      "required": true
    },
    {
      "id": "F1",
      "from_node": 5,
      "to_node": 6,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 2,
      "required": true
    },
    {
      "id": "F2",
      "from_node": 6,
      "to_node": 5,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 2,
      "required": true
    },
    {
      "id": "H1",
      "from_node": 4,
      "to_node": 7,
      "length_m": 560,
      "lanes": 1,
      "width_m": 3.0,
      "snow_cm": 7,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "H2",
      "from_node": 7,
      "to_node": 4,
      "length_m": 560,
      "lanes": 1,
      "width_m": 3.0,
      "snow_cm": 7,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "I1",
      "from_node": 7,
      "to_node": 8,
      "length_m": 560,
      "lanes": 1,
      "width_m": 5.0,
      "snow_cm": 12,
      "slope_pct": 8,
      "priority": 2,
      "required": true
    },
    {
      "id": "I2",
      "from_node": 8,
      "to_node": 7,
      "length_m": 560,
      "lanes": 1,
      "width_m": 5.0,
      "snow_cm": 12,
      "slope_pct": 8,
      "priority": 2,
      "required": true
    },
    {
      "id": "J1",
      "from_node": 8,
      "to_node": 9,
      "length_m": 310,
      "lanes": 1,
      "width_m": 7.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "J2",
      "from_node": 9,
      "to_node": 8,
      "length_m": 310,
      "lanes": 1,
      "width_m": 7.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "K1",
      "from_node": 9,
      "to_node": 10,
      "length_m": 310,
      "lanes": 1,
      "width_m": 7.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "K2",
      "from_node": 10,
      "to_node": 9,
      "length_m": 310,
      "lanes": 1,
      "width_m": 7.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "L1",
      "from_node": 6,
      "to_node": 10,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 6,
      "slope_pct": 3,
      "priority": 3,
      "required": true
    },
    {
      "id": "L2",
      "from_node": 10,
      "to_node": 6,
      "length_m": 560,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 6,
      "slope_pct": 3,
      "priority": 3,
      "required": true
    },
    {
      "id": "M1",
      "from_node": 3,
      "to_node": 11,
      "length_m": 310,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "M2",
      "from_node": 11,
      "to_node": 3,
      "length_m": 310,
      "lanes": 1,
      "width_m": 6.0,
      "snow_cm": 3,
      "slope_pct": 0,
      "priority": 3,
      "required": true
    },
    {
      "id": "N1",
      "from_node": 3,
      "to_node": 12,
      "length_m": 300,
      "lanes": 1,
      "width_m": 2.4,
      "snow_cm": 4,
      "slope_pct": 2,
      "priority": 3,
      "required": true
    },
    {
      "id": "N2",
      "from_node": 12,
      "to_node": 3,
      "length_m": 300,
      "lanes": 1,
      "width_m": 2.4,
      "snow_cm": 4,
      "slope_pct": 2,
      "priority": 3,
      "required": true
    }
  ],
  "traffic_lights": [
    {
      "node": 2,
      "cycle_s": 90.0,
      "avg_delay_s": 30.0
    }
  ],
  "load_points": [
    {
      "node": 0,
      "name": "База"
    }
  ],
  "dump": {
    "node": 11,
    "name": "Снежный полигон",
    "unload_s": 120.0,
    "polygon": [
      [
        158.619,
        53.0005
      ],
      [
        158.621,
        53.0005
      ],
      [
        158.621,
        53.0
      ],
      [
        158.619,
        53.0
      ]
    ]
  },
  "vehicles": {
    "plows": [
      {
        "id": "П-01",
        "blade_width_m": 3.0,
        "width_m": 2.6,
        "v_work_kmh": 15.0,
        "v_empty_kmh": 60.0,
        "snow_ref_cm": 4.0,
        "start_node": 0,
        "end_node": 0,
        "shift_start_s": 0.0,
        "shift_end_s": 28800.0
      },
      {
        "id": "П-02",
        "blade_width_m": 1.7,
        "width_m": 2.0,
        "v_work_kmh": 12.0,
        "v_empty_kmh": 60.0,
        "snow_ref_cm": 4.0,
        "start_node": 0,
        "end_node": 0,
        "shift_start_s": 0.0,
        "shift_end_s": 28800.0
      }
    ],
    "loaders": [
      {
        "id": "Погрузчик-01",
        "width_m": 2.5,
        "v_empty_kmh": 30.0,
        "bucket_m3": 4.0,
        "cycle_s": 16.0,
        "base_node": 0,
        "shift_start_s": 0.0,
        "shift_end_s": 28800.0
      }
    ],
    "trucks": [
      {
        "id": "Самосвал-01",
        "capacity_m3": 12.0,
        "width_m": 2.5,
        "v_empty_kmh": 60.0,
        "start_node": 0,
        "shift_start_s": 0.0,
        "shift_end_s": 28800.0
      },
      {
        "id": "Самосвал-02",
        "capacity_m3": 20.0,
        "width_m": 2.6,
        "v_empty_kmh": 60.0,
        "start_node": 0,
        "shift_start_s": 0.0,
        "shift_end_s": 28800.0
      }
    ]
  }
}
;
SP.DEMO_PLAN = {
  "meta": {
    "name": "shiftplan",
    "input": "synthetic-shiftplan-demo",
    "shift_s": [
      0,
      28800
    ],
    "algorithm": "Плуги: SWGI (static weighted greedy insertion) -- детерминированная эвристика: задачи (ребро, проход) в статическом порядке убывания веса priority*length, вставка в позицию с минимальным приращением целевой Σ w·completion + холостой + ожидание + переработка; tie-break лексикографический. HGS не использован: реальный hgs.exe отсутствует (сборка только через WSL/GitHub Actions), tests/stub_solver.py -- диагностический; модель HGS не покрывает напрямую многопроходность по ширине и зависимость 'вал после прохода'. Погрузка/вывоз: событийная симуляция, очередь валов по готовности (при равенстве -- приоритет коридора, затем id), самосвалы выбираются по времени прибытия.",
    "dump": {
      "node": 11,
      "name": "Снежный полигон",
      "polygon": [
        [
          158.619,
          53.0005
        ],
        [
          158.621,
          53.0005
        ],
        [
          158.621,
          53.0
        ],
        [
          158.619,
          53.0
        ]
      ]
    },
    "load_points": [
      {
        "node": 0,
        "name": "База"
      }
    ]
  },
  "unreachable": [
    {
      "edge_id": "N1",
      "reason": "ни один плуг не проходит по габариту: ширина 2.4 м < 2.50 м (машина + зазор)"
    },
    {
      "edge_id": "N2",
      "reason": "ни один плуг не проходит по габариту: ширина 2.4 м < 2.50 м (машина + зазор)"
    }
  ],
  "road_events": [
    {
      "edge_id": "A1",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 91.19999999999999,
      "windrow_id": "В-A1-1",
      "status": "cleared"
    },
    {
      "edge_id": "A1",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 114.00000000000001,
      "windrow_id": "В-A1-2",
      "status": "cleared"
    },
    {
      "edge_id": "B1",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 165.59999999999997,
      "windrow_id": "В-B1-0",
      "status": "cleared"
    },
    {
      "edge_id": "A2",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 228.00000000000003,
      "windrow_id": "В-A2-0",
      "status": "cleared"
    },
    {
      "edge_id": "D1",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 299.99999999999994,
      "windrow_id": "В-D1-2",
      "status": "cleared"
    },
    {
      "edge_id": "A1",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 342.00000000000006,
      "windrow_id": "В-A1-0",
      "status": "cleared"
    },
    {
      "edge_id": "D2",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 434.3999999999999,
      "windrow_id": "В-D2-1",
      "status": "cleared"
    },
    {
      "edge_id": "B1",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 435.00000000000006,
      "windrow_id": "В-B1-1",
      "status": "cleared"
    },
    {
      "edge_id": "D1",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 568.8,
      "windrow_id": "В-D1-0",
      "status": "cleared"
    },
    {
      "edge_id": "D1",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 603.0000000000001,
      "windrow_id": "В-D1-1",
      "status": "cleared"
    },
    {
      "edge_id": "D2",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 703.1999999999999,
      "windrow_id": "В-D2-2",
      "status": "cleared"
    },
    {
      "edge_id": "D2",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 771.0000000000001,
      "windrow_id": "В-D2-0",
      "status": "cleared"
    },
    {
      "edge_id": "B2",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 777.5999999999999,
      "windrow_id": "В-B2-0",
      "status": "cleared"
    },
    {
      "edge_id": "B1",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 851.9999999999999,
      "windrow_id": "В-B1-2",
      "status": "cleared"
    },
    {
      "edge_id": "B2",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 864.0000000000001,
      "windrow_id": "В-B2-1",
      "status": "cleared"
    },
    {
      "edge_id": "B2",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 926.3999999999999,
      "windrow_id": "В-B2-2",
      "status": "cleared"
    },
    {
      "edge_id": "A2",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 978.0000000000001,
      "windrow_id": "В-A2-2",
      "status": "cleared"
    },
    {
      "edge_id": "A2",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 1017.5999999999999,
      "windrow_id": "В-A2-1",
      "status": "cleared"
    },
    {
      "edge_id": "C1",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 1142.4,
      "windrow_id": "В-C1-2",
      "status": "cleared"
    },
    {
      "edge_id": "C1",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 1163.4,
      "windrow_id": "В-C1-1",
      "status": "cleared"
    },
    {
      "edge_id": "C2",
      "pass": 1,
      "priority": 1,
      "cleared_at_s": 1235.4,
      "windrow_id": "В-C2-1",
      "status": "cleared"
    },
    {
      "edge_id": "C2",
      "pass": 2,
      "priority": 1,
      "cleared_at_s": 1237.8000000000002,
      "windrow_id": "В-C2-2",
      "status": "cleared"
    },
    {
      "edge_id": "C1",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 1328.4,
      "windrow_id": "В-C1-0",
      "status": "cleared"
    },
    {
      "edge_id": "C2",
      "pass": 0,
      "priority": 1,
      "cleared_at_s": 1330.8000000000002,
      "windrow_id": "В-C2-0",
      "status": "cleared"
    },
    {
      "edge_id": "G1",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 1483.8000000000002,
      "windrow_id": "В-G1-0",
      "status": "cleared"
    },
    {
      "edge_id": "G1",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 1563.6000000000001,
      "windrow_id": "В-G1-1",
      "status": "cleared"
    },
    {
      "edge_id": "F1",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 1651.8000000000002,
      "windrow_id": "В-F1-0",
      "status": "cleared"
    },
    {
      "edge_id": "F1",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 1765.2,
      "windrow_id": "В-F1-1",
      "status": "cleared"
    },
    {
      "edge_id": "F2",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 1786.2000000000003,
      "windrow_id": "В-F2-0",
      "status": "cleared"
    },
    {
      "edge_id": "F2",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 1933.2,
      "windrow_id": "В-F2-1",
      "status": "cleared"
    },
    {
      "edge_id": "E2",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 1974.3600000000001,
      "windrow_id": "В-E2-0",
      "status": "cleared"
    },
    {
      "edge_id": "G2",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 2108.76,
      "windrow_id": "В-G2-1",
      "status": "cleared"
    },
    {
      "edge_id": "E2",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 2168.4,
      "windrow_id": "В-E2-1",
      "status": "cleared"
    },
    {
      "edge_id": "G2",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 2276.76,
      "windrow_id": "В-G2-0",
      "status": "cleared"
    },
    {
      "edge_id": "E1",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 2403.6000000000004,
      "windrow_id": "В-E1-1",
      "status": "cleared"
    },
    {
      "edge_id": "E1",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 2498.52,
      "windrow_id": "В-E1-0",
      "status": "cleared"
    },
    {
      "edge_id": "L1",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 2751.864,
      "windrow_id": "В-L1-0",
      "status": "cleared"
    },
    {
      "edge_id": "K2",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 2826.264,
      "windrow_id": "В-K2-0",
      "status": "cleared"
    },
    {
      "edge_id": "J2",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 2900.664,
      "windrow_id": "В-J2-0",
      "status": "cleared"
    },
    {
      "edge_id": "I1",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 3095.76,
      "windrow_id": "В-I1-0",
      "status": "cleared"
    },
    {
      "edge_id": "I2",
      "pass": 0,
      "priority": 2,
      "cleared_at_s": 3400.632,
      "windrow_id": "В-I2-0",
      "status": "cleared"
    },
    {
      "edge_id": "I2",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 3720.7200000000003,
      "windrow_id": "В-I2-1",
      "status": "cleared"
    },
    {
      "edge_id": "I1",
      "pass": 1,
      "priority": 2,
      "cleared_at_s": 3900.6,
      "windrow_id": "В-I1-1",
      "status": "cleared"
    },
    {
      "edge_id": "J1",
      "pass": 2,
      "priority": 3,
      "cleared_at_s": 3975.0,
      "windrow_id": "В-J1-2",
      "status": "cleared"
    },
    {
      "edge_id": "H2",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 4014.7200000000003,
      "windrow_id": "В-H2-0",
      "status": "cleared"
    },
    {
      "edge_id": "J2",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 4049.4,
      "windrow_id": "В-J2-1",
      "status": "cleared"
    },
    {
      "edge_id": "J1",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 4123.8,
      "windrow_id": "В-J1-1",
      "status": "cleared"
    },
    {
      "edge_id": "J2",
      "pass": 2,
      "priority": 3,
      "cleared_at_s": 4198.2,
      "windrow_id": "В-J2-2",
      "status": "cleared"
    },
    {
      "edge_id": "J1",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 4272.599999999999,
      "windrow_id": "В-J1-0",
      "status": "cleared"
    },
    {
      "edge_id": "H1",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 4308.72,
      "windrow_id": "В-H1-1",
      "status": "cleared"
    },
    {
      "edge_id": "K1",
      "pass": 2,
      "priority": 3,
      "cleared_at_s": 4346.999999999999,
      "windrow_id": "В-K1-2",
      "status": "cleared"
    },
    {
      "edge_id": "K2",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 4421.399999999999,
      "windrow_id": "В-K2-1",
      "status": "cleared"
    },
    {
      "edge_id": "K1",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 4495.799999999998,
      "windrow_id": "В-K1-1",
      "status": "cleared"
    },
    {
      "edge_id": "K2",
      "pass": 2,
      "priority": 3,
      "cleared_at_s": 4570.199999999998,
      "windrow_id": "В-K2-2",
      "status": "cleared"
    },
    {
      "edge_id": "H2",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 4602.72,
      "windrow_id": "В-H2-1",
      "status": "cleared"
    },
    {
      "edge_id": "K1",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 4644.599999999998,
      "windrow_id": "В-K1-0",
      "status": "cleared"
    },
    {
      "edge_id": "L2",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 4864.343999999997,
      "windrow_id": "В-L2-0",
      "status": "cleared"
    },
    {
      "edge_id": "H1",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 4896.72,
      "windrow_id": "В-H1-0",
      "status": "cleared"
    },
    {
      "edge_id": "L1",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 5084.087999999997,
      "windrow_id": "В-L1-1",
      "status": "cleared"
    },
    {
      "edge_id": "M1",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 5124.12,
      "windrow_id": "В-M1-1",
      "status": "cleared"
    },
    {
      "edge_id": "M2",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 5217.12,
      "windrow_id": "В-M2-0",
      "status": "cleared"
    },
    {
      "edge_id": "L2",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 5303.831999999997,
      "windrow_id": "В-L2-1",
      "status": "cleared"
    },
    {
      "edge_id": "M1",
      "pass": 0,
      "priority": 3,
      "cleared_at_s": 5310.12,
      "windrow_id": "В-M1-0",
      "status": "cleared"
    },
    {
      "edge_id": "M2",
      "pass": 1,
      "priority": 3,
      "cleared_at_s": 5403.12,
      "windrow_id": "В-M2-1",
      "status": "cleared"
    }
  ],
  "windrows": [
    {
      "id": "В-A1-0",
      "edge_id": "A1",
      "pass": 0,
      "priority": 1,
      "ready_s": 342.0,
      "volume_m3": 34.2,
      "loaded_m3": 34.2,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.6,
            52.999986525332375
          ],
          [
            158.605,
            52.999986525332375
          ]
        ]
      }
    },
    {
      "id": "В-A1-1",
      "edge_id": "A1",
      "pass": 1,
      "priority": 1,
      "ready_s": 91.2,
      "volume_m3": 34.2,
      "loaded_m3": 34.2,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.6,
            52.999959575997124
          ],
          [
            158.605,
            52.999959575997124
          ]
        ]
      }
    },
    {
      "id": "В-A1-2",
      "edge_id": "A1",
      "pass": 2,
      "priority": 1,
      "ready_s": 114.0,
      "volume_m3": 34.2,
      "loaded_m3": 34.2,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.6,
            52.999955982752425
          ],
          [
            158.605,
            52.999955982752425
          ]
        ]
      }
    },
    {
      "id": "В-A2-0",
      "edge_id": "A2",
      "pass": 0,
      "priority": 1,
      "ready_s": 228.0,
      "volume_m3": 34.2,
      "loaded_m3": 34.2,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.000013474667625
          ],
          [
            158.6,
            53.000013474667625
          ]
        ]
      }
    },
    {
      "id": "В-A2-1",
      "edge_id": "A2",
      "pass": 1,
      "priority": 1,
      "ready_s": 1017.6,
      "volume_m3": 34.2,
      "loaded_m3": 34.2,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.000040424002876
          ],
          [
            158.6,
            53.000040424002876
          ]
        ]
      }
    },
    {
      "id": "В-A2-2",
      "edge_id": "A2",
      "pass": 2,
      "priority": 1,
      "ready_s": 978.0,
      "volume_m3": 34.2,
      "loaded_m3": 34.2,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.000044017247575
          ],
          [
            158.6,
            53.000044017247575
          ]
        ]
      }
    },
    {
      "id": "В-B1-0",
      "edge_id": "B1",
      "pass": 0,
      "priority": 1,
      "ready_s": 165.6,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            52.999986525332375
          ],
          [
            158.61,
            52.999986525332375
          ]
        ]
      }
    },
    {
      "id": "В-B1-1",
      "edge_id": "B1",
      "pass": 1,
      "priority": 1,
      "ready_s": 435.0,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            52.9999712540424
          ],
          [
            158.61,
            52.9999712540424
          ]
        ]
      }
    },
    {
      "id": "В-B1-2",
      "edge_id": "B1",
      "pass": 2,
      "priority": 1,
      "ready_s": 852.0,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            52.999932626661874
          ],
          [
            158.61,
            52.999932626661874
          ]
        ]
      }
    },
    {
      "id": "В-B2-0",
      "edge_id": "B2",
      "pass": 0,
      "priority": 1,
      "ready_s": 777.6,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.000013474667625
          ],
          [
            158.605,
            53.000013474667625
          ]
        ]
      }
    },
    {
      "id": "В-B2-1",
      "edge_id": "B2",
      "pass": 1,
      "priority": 1,
      "ready_s": 864.0,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.0000287459576
          ],
          [
            158.605,
            53.0000287459576
          ]
        ]
      }
    },
    {
      "id": "В-B2-2",
      "edge_id": "B2",
      "pass": 2,
      "priority": 1,
      "ready_s": 926.4,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.000067373338126
          ],
          [
            158.605,
            53.000067373338126
          ]
        ]
      }
    },
    {
      "id": "В-C1-0",
      "edge_id": "C1",
      "pass": 0,
      "priority": 1,
      "ready_s": 1328.4,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            52.999986525332375
          ],
          [
            158.615,
            52.999986525332375
          ]
        ]
      }
    },
    {
      "id": "В-C1-1",
      "edge_id": "C1",
      "pass": 1,
      "priority": 1,
      "ready_s": 1163.4,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            52.999959575997124
          ],
          [
            158.615,
            52.999959575997124
          ]
        ]
      }
    },
    {
      "id": "В-C1-2",
      "edge_id": "C1",
      "pass": 2,
      "priority": 1,
      "ready_s": 1142.4,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            52.999955982752425
          ],
          [
            158.615,
            52.999955982752425
          ]
        ]
      }
    },
    {
      "id": "В-C2-0",
      "edge_id": "C2",
      "pass": 0,
      "priority": 1,
      "ready_s": 1330.8,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.000013474667625
          ],
          [
            158.61,
            53.000013474667625
          ]
        ]
      }
    },
    {
      "id": "В-C2-1",
      "edge_id": "C2",
      "pass": 1,
      "priority": 1,
      "ready_s": 1235.4,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.0000287459576
          ],
          [
            158.61,
            53.0000287459576
          ]
        ]
      }
    },
    {
      "id": "В-C2-2",
      "edge_id": "C2",
      "pass": 2,
      "priority": 1,
      "ready_s": 1237.8,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.000067373338126
          ],
          [
            158.61,
            53.000067373338126
          ]
        ]
      }
    },
    {
      "id": "В-D1-0",
      "edge_id": "D1",
      "pass": 0,
      "priority": 1,
      "ready_s": 568.8,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61002239134518,
            53.0
          ],
          [
            158.61002239134518,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-D1-1",
      "edge_id": "D1",
      "pass": 1,
      "priority": 1,
      "ready_s": 603.0,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61004776820303,
            53.0
          ],
          [
            158.61004776820303,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-D1-2",
      "edge_id": "D1",
      "pass": 2,
      "priority": 1,
      "ready_s": 300.0,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61011195672586,
            53.0
          ],
          [
            158.61011195672586,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-D2-0",
      "edge_id": "D2",
      "pass": 0,
      "priority": 1,
      "ready_s": 771.0,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60997760865484,
            53.005
          ],
          [
            158.60997760865484,
            53.0
          ]
        ]
      }
    },
    {
      "id": "В-D2-1",
      "edge_id": "D2",
      "pass": 1,
      "priority": 1,
      "ready_s": 434.4,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.6099328259645,
            53.005
          ],
          [
            158.6099328259645,
            53.0
          ]
        ]
      }
    },
    {
      "id": "В-D2-2",
      "edge_id": "D2",
      "pass": 2,
      "priority": 1,
      "ready_s": 703.2,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60988804327417,
            53.005
          ],
          [
            158.60988804327417,
            53.0
          ]
        ]
      }
    },
    {
      "id": "В-E1-0",
      "edge_id": "E1",
      "pass": 0,
      "priority": 2,
      "ready_s": 2498.52,
      "volume_m3": 84.0,
      "loaded_m3": 84.0,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.00498652533238
          ],
          [
            158.61,
            53.00498652533238
          ]
        ]
      }
    },
    {
      "id": "В-E1-1",
      "edge_id": "E1",
      "pass": 1,
      "priority": 2,
      "ready_s": 2403.6,
      "volume_m3": 84.0,
      "loaded_m3": 84.0,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.0049712540424
          ],
          [
            158.61,
            53.0049712540424
          ]
        ]
      }
    },
    {
      "id": "В-E2-0",
      "edge_id": "E2",
      "pass": 0,
      "priority": 2,
      "ready_s": 1974.36,
      "volume_m3": 84.0,
      "loaded_m3": 84.0,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.00501347466763
          ],
          [
            158.605,
            53.00501347466763
          ]
        ]
      }
    },
    {
      "id": "В-E2-1",
      "edge_id": "E2",
      "pass": 1,
      "priority": 2,
      "ready_s": 2168.4,
      "volume_m3": 84.0,
      "loaded_m3": 84.0,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.0050287459576
          ],
          [
            158.605,
            53.0050287459576
          ]
        ]
      }
    },
    {
      "id": "В-F1-0",
      "edge_id": "F1",
      "pass": 0,
      "priority": 2,
      "ready_s": 1651.8,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.00498652533238
          ],
          [
            158.615,
            53.00498652533238
          ]
        ]
      }
    },
    {
      "id": "В-F1-1",
      "edge_id": "F1",
      "pass": 1,
      "priority": 2,
      "ready_s": 1765.2,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.0049712540424
          ],
          [
            158.615,
            53.0049712540424
          ]
        ]
      }
    },
    {
      "id": "В-F2-0",
      "edge_id": "F2",
      "pass": 0,
      "priority": 2,
      "ready_s": 1786.2,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.00501347466763
          ],
          [
            158.61,
            53.00501347466763
          ]
        ]
      }
    },
    {
      "id": "В-F2-1",
      "edge_id": "F2",
      "pass": 1,
      "priority": 2,
      "ready_s": 1933.2,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.0050287459576
          ],
          [
            158.61,
            53.0050287459576
          ]
        ]
      }
    },
    {
      "id": "В-G1-0",
      "edge_id": "G1",
      "pass": 0,
      "priority": 2,
      "ready_s": 1483.8,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60502239134516,
            53.0
          ],
          [
            158.60502239134516,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-G1-1",
      "edge_id": "G1",
      "pass": 1,
      "priority": 2,
      "ready_s": 1563.6,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605047768203,
            53.0
          ],
          [
            158.605047768203,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-G2-0",
      "edge_id": "G2",
      "pass": 0,
      "priority": 2,
      "ready_s": 2276.76,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60497760865482,
            53.005
          ],
          [
            158.60497760865482,
            53.0
          ]
        ]
      }
    },
    {
      "id": "В-G2-1",
      "edge_id": "G2",
      "pass": 1,
      "priority": 2,
      "ready_s": 2108.76,
      "volume_m3": 50.4,
      "loaded_m3": 50.4,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60493282596448,
            53.005
          ],
          [
            158.60493282596448,
            53.0
          ]
        ]
      }
    },
    {
      "id": "В-H1-0",
      "edge_id": "H1",
      "pass": 0,
      "priority": 3,
      "ready_s": 4896.72,
      "volume_m3": 66.64,
      "loaded_m3": 0.0,
      "leftover_m3": 66.64,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.00500763564499
          ],
          [
            158.6,
            53.00500763564499
          ]
        ]
      }
    },
    {
      "id": "В-H1-1",
      "edge_id": "H1",
      "pass": 1,
      "priority": 3,
      "ready_s": 4308.72,
      "volume_m3": 50.96,
      "loaded_m3": 0.0,
      "leftover_m3": 50.96,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.00502111031261
          ],
          [
            158.6,
            53.00502111031261
          ]
        ]
      }
    },
    {
      "id": "В-H2-0",
      "edge_id": "H2",
      "pass": 0,
      "priority": 3,
      "ready_s": 4014.72,
      "volume_m3": 66.64,
      "loaded_m3": 0.0,
      "leftover_m3": 66.64,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.6,
            53.00499236435501
          ],
          [
            158.605,
            53.00499236435501
          ]
        ]
      }
    },
    {
      "id": "В-H2-1",
      "edge_id": "H2",
      "pass": 1,
      "priority": 3,
      "ready_s": 4602.72,
      "volume_m3": 50.96,
      "loaded_m3": 0.0,
      "leftover_m3": 50.96,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.6,
            53.00497888968739
          ],
          [
            158.605,
            53.00497888968739
          ]
        ]
      }
    },
    {
      "id": "В-I1-0",
      "edge_id": "I1",
      "pass": 0,
      "priority": 2,
      "ready_s": 3095.76,
      "volume_m3": 201.6,
      "loaded_m3": 201.6,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.600015834906,
            53.00499047197115
          ],
          [
            158.605015834906,
            53.00999047197114
          ]
        ]
      }
    },
    {
      "id": "В-I1-1",
      "edge_id": "I1",
      "pass": 1,
      "priority": 2,
      "ready_s": 3900.6,
      "volume_m3": 134.4,
      "loaded_m3": 0.0,
      "leftover_m3": 134.4,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60004222641604,
            53.004974591923066
          ],
          [
            158.60504222641603,
            53.00997459192306
          ]
        ]
      }
    },
    {
      "id": "В-I2-0",
      "edge_id": "I2",
      "pass": 0,
      "priority": 2,
      "ready_s": 3400.632,
      "volume_m3": 201.6,
      "loaded_m3": 32.0,
      "leftover_m3": 169.6,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60498416509398,
            53.01000952802885
          ],
          [
            158.59998416509399,
            53.00500952802886
          ]
        ]
      }
    },
    {
      "id": "В-I2-1",
      "edge_id": "I2",
      "pass": 1,
      "priority": 2,
      "ready_s": 3720.72,
      "volume_m3": 134.4,
      "loaded_m3": 0.0,
      "leftover_m3": 134.4,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.60497149716915,
            53.01001715045193
          ],
          [
            158.59997149716915,
            53.005017150451934
          ]
        ]
      }
    },
    {
      "id": "В-J1-0",
      "edge_id": "J1",
      "pass": 0,
      "priority": 3,
      "ready_s": 4272.6,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.00998652533237
          ],
          [
            158.61,
            53.00998652533237
          ]
        ]
      }
    },
    {
      "id": "В-J1-1",
      "edge_id": "J1",
      "pass": 1,
      "priority": 3,
      "ready_s": 4123.8,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.00995957599712
          ],
          [
            158.61,
            53.00995957599712
          ]
        ]
      }
    },
    {
      "id": "В-J1-2",
      "edge_id": "J1",
      "pass": 2,
      "priority": 3,
      "ready_s": 3975.0,
      "volume_m3": 9.3,
      "loaded_m3": 0.0,
      "leftover_m3": 9.3,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.605,
            53.00994160977363
          ],
          [
            158.61,
            53.00994160977363
          ]
        ]
      }
    },
    {
      "id": "В-J2-0",
      "edge_id": "J2",
      "pass": 0,
      "priority": 3,
      "ready_s": 2900.664,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.01001347466762
          ],
          [
            158.605,
            53.01001347466762
          ]
        ]
      }
    },
    {
      "id": "В-J2-1",
      "edge_id": "J2",
      "pass": 1,
      "priority": 3,
      "ready_s": 4049.4,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.010040424002874
          ],
          [
            158.605,
            53.010040424002874
          ]
        ]
      }
    },
    {
      "id": "В-J2-2",
      "edge_id": "J2",
      "pass": 2,
      "priority": 3,
      "ready_s": 4198.2,
      "volume_m3": 9.3,
      "loaded_m3": 0.0,
      "leftover_m3": 9.3,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.01005839022637
          ],
          [
            158.605,
            53.01005839022637
          ]
        ]
      }
    },
    {
      "id": "В-K1-0",
      "edge_id": "K1",
      "pass": 0,
      "priority": 3,
      "ready_s": 4644.6,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.00998652533237
          ],
          [
            158.615,
            53.00998652533237
          ]
        ]
      }
    },
    {
      "id": "В-K1-1",
      "edge_id": "K1",
      "pass": 1,
      "priority": 3,
      "ready_s": 4495.8,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.00995957599712
          ],
          [
            158.615,
            53.00995957599712
          ]
        ]
      }
    },
    {
      "id": "В-K1-2",
      "edge_id": "K1",
      "pass": 2,
      "priority": 3,
      "ready_s": 4347.0,
      "volume_m3": 9.3,
      "loaded_m3": 0.0,
      "leftover_m3": 9.3,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61,
            53.00994160977363
          ],
          [
            158.615,
            53.00994160977363
          ]
        ]
      }
    },
    {
      "id": "В-K2-0",
      "edge_id": "K2",
      "pass": 0,
      "priority": 3,
      "ready_s": 2826.264,
      "volume_m3": 27.9,
      "loaded_m3": 27.9,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.01001347466762
          ],
          [
            158.61,
            53.01001347466762
          ]
        ]
      }
    },
    {
      "id": "В-K2-1",
      "edge_id": "K2",
      "pass": 1,
      "priority": 3,
      "ready_s": 4421.4,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.010040424002874
          ],
          [
            158.61,
            53.010040424002874
          ]
        ]
      }
    },
    {
      "id": "В-K2-2",
      "edge_id": "K2",
      "pass": 2,
      "priority": 3,
      "ready_s": 4570.2,
      "volume_m3": 9.3,
      "loaded_m3": 0.0,
      "leftover_m3": 9.3,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            53.01005839022637
          ],
          [
            158.61,
            53.01005839022637
          ]
        ]
      }
    },
    {
      "id": "В-L1-0",
      "edge_id": "L1",
      "pass": 0,
      "priority": 3,
      "ready_s": 2751.864,
      "volume_m3": 100.8,
      "loaded_m3": 100.8,
      "leftover_m3": 0.0,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61502239393886,
            53.005
          ],
          [
            158.61502239393886,
            53.01
          ]
        ]
      }
    },
    {
      "id": "В-L1-1",
      "edge_id": "L1",
      "pass": 1,
      "priority": 3,
      "ready_s": 5084.088,
      "volume_m3": 100.8,
      "loaded_m3": 0.0,
      "leftover_m3": 100.8,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61506718181656,
            53.005
          ],
          [
            158.61506718181656,
            53.01
          ]
        ]
      }
    },
    {
      "id": "В-L2-0",
      "edge_id": "L2",
      "pass": 0,
      "priority": 3,
      "ready_s": 4864.344,
      "volume_m3": 100.8,
      "loaded_m3": 0.0,
      "leftover_m3": 100.8,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61497760606116,
            53.01
          ],
          [
            158.61497760606116,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-L2-1",
      "edge_id": "L2",
      "pass": 1,
      "priority": 3,
      "ready_s": 5303.832,
      "volume_m3": 100.8,
      "loaded_m3": 0.0,
      "leftover_m3": 100.8,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.61493281818346,
            53.01
          ],
          [
            158.61493281818346,
            53.005
          ]
        ]
      }
    },
    {
      "id": "В-M1-0",
      "edge_id": "M1",
      "pass": 0,
      "priority": 3,
      "ready_s": 5310.12,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            52.999986525332375
          ],
          [
            158.62,
            52.999986525332375
          ]
        ]
      }
    },
    {
      "id": "В-M1-1",
      "edge_id": "M1",
      "pass": 1,
      "priority": 3,
      "ready_s": 5124.12,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.615,
            52.9999712540424
          ],
          [
            158.62,
            52.9999712540424
          ]
        ]
      }
    },
    {
      "id": "В-M2-0",
      "edge_id": "M2",
      "pass": 0,
      "priority": 3,
      "ready_s": 5217.12,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.62,
            53.000013474667625
          ],
          [
            158.615,
            53.000013474667625
          ]
        ]
      }
    },
    {
      "id": "В-M2-1",
      "edge_id": "M2",
      "pass": 1,
      "priority": 3,
      "ready_s": 5403.12,
      "volume_m3": 27.9,
      "loaded_m3": 0.0,
      "leftover_m3": 27.9,
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [
            158.62,
            53.0000287459576
          ],
          [
            158.615,
            53.0000287459576
          ]
        ]
      }
    }
  ],
  "leftovers": [
    {
      "windrow_id": "В-I2-0",
      "edge_id": "I2",
      "volume_m3": 169.6,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-I1-1",
      "edge_id": "I1",
      "volume_m3": 134.4,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-J1-2",
      "edge_id": "J1",
      "volume_m3": 9.3,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-J2-1",
      "edge_id": "J2",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-J1-1",
      "edge_id": "J1",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-J2-2",
      "edge_id": "J2",
      "volume_m3": 9.3,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-J1-0",
      "edge_id": "J1",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-K1-2",
      "edge_id": "K1",
      "volume_m3": 9.3,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-K2-1",
      "edge_id": "K2",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-K1-1",
      "edge_id": "K1",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-K2-2",
      "edge_id": "K2",
      "volume_m3": 9.3,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-K1-0",
      "edge_id": "K1",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-L2-0",
      "edge_id": "L2",
      "volume_m3": 100.8,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-L1-1",
      "edge_id": "L1",
      "volume_m3": 100.8,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-L2-1",
      "edge_id": "L2",
      "volume_m3": 100.8,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-I2-1",
      "edge_id": "I2",
      "volume_m3": 134.4,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-H2-0",
      "edge_id": "H2",
      "volume_m3": 66.64,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-H1-1",
      "edge_id": "H1",
      "volume_m3": 50.96,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-H2-1",
      "edge_id": "H2",
      "volume_m3": 50.96,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-H1-0",
      "edge_id": "H1",
      "volume_m3": 66.64,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-M1-1",
      "edge_id": "M1",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-M2-0",
      "edge_id": "M2",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-M1-0",
      "edge_id": "M1",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    },
    {
      "windrow_id": "В-M2-1",
      "edge_id": "M2",
      "volume_m3": 27.9,
      "reason": "смена закончилась, вал не вывезен"
    }
  ],
  "loads": [
    {
      "event_id": "З-001",
      "windrow_id": "В-A1-1",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 91.2,
      "end_s": 139.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-002",
      "windrow_id": "В-A1-1",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 139.2,
      "end_s": 219.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-003",
      "windrow_id": "В-A1-1",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 430.8,
      "end_s": 439.6,
      "volume_m3": 2.2
    },
    {
      "event_id": "З-004",
      "windrow_id": "В-A1-2",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 510.8,
      "end_s": 590.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-005",
      "windrow_id": "В-A1-2",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 731.2,
      "end_s": 779.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-006",
      "windrow_id": "В-A1-2",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 882.4,
      "end_s": 891.2,
      "volume_m3": 2.2
    },
    {
      "event_id": "З-007",
      "windrow_id": "В-B1-0",
      "edge_id": "B1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 1052.2,
      "end_s": 1100.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-008",
      "windrow_id": "В-B1-0",
      "edge_id": "B1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 1164.2,
      "end_s": 1227.8,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-009",
      "windrow_id": "В-A2-0",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 1366.0,
      "end_s": 1414.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-010",
      "windrow_id": "В-A2-0",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 1493.6,
      "end_s": 1573.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-011",
      "windrow_id": "В-A2-0",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 1751.2,
      "end_s": 1760.0,
      "volume_m3": 2.2
    },
    {
      "event_id": "З-012",
      "windrow_id": "В-D1-2",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 1940.0,
      "end_s": 2020.0,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-013",
      "windrow_id": "В-D1-2",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 2089.4,
      "end_s": 2137.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-014",
      "windrow_id": "В-D1-2",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 2341.6,
      "end_s": 2415.2,
      "volume_m3": 18.4
    },
    {
      "event_id": "З-015",
      "windrow_id": "В-A1-0",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 2549.6,
      "end_s": 2597.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-016",
      "windrow_id": "В-A1-0",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 2721.8,
      "end_s": 2801.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-017",
      "windrow_id": "В-A1-0",
      "edge_id": "A1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 2889.2,
      "end_s": 2898.0,
      "volume_m3": 2.2
    },
    {
      "event_id": "З-018",
      "windrow_id": "В-D2-1",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 3074.8,
      "end_s": 3154.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-019",
      "windrow_id": "В-D2-1",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 3171.0,
      "end_s": 3219.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-020",
      "windrow_id": "В-D2-1",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 3379.2,
      "end_s": 3452.8,
      "volume_m3": 18.4
    },
    {
      "event_id": "З-021",
      "windrow_id": "В-B1-1",
      "edge_id": "B1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 3452.8,
      "end_s": 3500.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-022",
      "windrow_id": "В-B1-1",
      "edge_id": "B1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 3677.2,
      "end_s": 3740.8,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-023",
      "windrow_id": "В-D1-0",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 3808.0,
      "end_s": 3856.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-024",
      "windrow_id": "В-D1-0",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 3998.8,
      "end_s": 4078.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-025",
      "windrow_id": "В-D1-0",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 4177.6,
      "end_s": 4225.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-026",
      "windrow_id": "В-D1-0",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 4400.4,
      "end_s": 4426.0,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-027",
      "windrow_id": "В-D1-1",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 4547.2,
      "end_s": 4595.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-028",
      "windrow_id": "В-D1-1",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 4747.6,
      "end_s": 4827.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-029",
      "windrow_id": "В-D1-1",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 4916.8,
      "end_s": 4964.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-030",
      "windrow_id": "В-D1-1",
      "edge_id": "D1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 5149.2,
      "end_s": 5174.8,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-031",
      "windrow_id": "В-D2-2",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 5272.0,
      "end_s": 5320.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-032",
      "windrow_id": "В-D2-2",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 5462.8,
      "end_s": 5542.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-033",
      "windrow_id": "В-D2-2",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 5544.4,
      "end_s": 5592.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-034",
      "windrow_id": "В-D2-2",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 5767.2,
      "end_s": 5792.8,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-035",
      "windrow_id": "В-D2-0",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 5816.8,
      "end_s": 5864.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-036",
      "windrow_id": "В-D2-0",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 6017.2,
      "end_s": 6097.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-037",
      "windrow_id": "В-D2-0",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 6097.2,
      "end_s": 6145.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-038",
      "windrow_id": "В-D2-0",
      "edge_id": "D2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 6321.6,
      "end_s": 6347.2,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-039",
      "windrow_id": "В-B2-0",
      "edge_id": "B2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 6388.2,
      "end_s": 6436.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-040",
      "windrow_id": "В-B2-0",
      "edge_id": "B2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 6590.2,
      "end_s": 6653.8,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-041",
      "windrow_id": "В-B1-2",
      "edge_id": "B1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 6721.0,
      "end_s": 6769.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-042",
      "windrow_id": "В-B1-2",
      "edge_id": "B1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 6926.8,
      "end_s": 6990.4,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-043",
      "windrow_id": "В-B2-1",
      "edge_id": "B2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 7027.6,
      "end_s": 7075.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-044",
      "windrow_id": "В-B2-1",
      "edge_id": "B2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 7233.4,
      "end_s": 7297.0,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-045",
      "windrow_id": "В-B2-2",
      "edge_id": "B2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 7367.2,
      "end_s": 7415.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-046",
      "windrow_id": "В-B2-2",
      "edge_id": "B2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 7588.6,
      "end_s": 7652.2,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-047",
      "windrow_id": "В-A2-2",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 7729.6,
      "end_s": 7777.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-048",
      "windrow_id": "В-A2-2",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 7966.6,
      "end_s": 8046.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-049",
      "windrow_id": "В-A2-2",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 8114.8,
      "end_s": 8123.6,
      "volume_m3": 2.2
    },
    {
      "event_id": "З-050",
      "windrow_id": "В-A2-1",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 8383.8,
      "end_s": 8463.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-051",
      "windrow_id": "В-A2-1",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 8463.8,
      "end_s": 8511.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-052",
      "windrow_id": "В-A2-1",
      "edge_id": "A2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 8801.0,
      "end_s": 8809.8,
      "volume_m3": 2.2
    },
    {
      "event_id": "З-053",
      "windrow_id": "В-C1-2",
      "edge_id": "C1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 8959.8,
      "end_s": 9007.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-054",
      "windrow_id": "В-C1-2",
      "edge_id": "C1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 9057.0,
      "end_s": 9120.6,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-055",
      "windrow_id": "В-C1-1",
      "edge_id": "C1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 9165.0,
      "end_s": 9213.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-056",
      "windrow_id": "В-C1-1",
      "edge_id": "C1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 9277.8,
      "end_s": 9341.4,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-057",
      "windrow_id": "В-C2-1",
      "edge_id": "C2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 9418.8,
      "end_s": 9466.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-058",
      "windrow_id": "В-C2-1",
      "edge_id": "C2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 9547.2,
      "end_s": 9610.8,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-059",
      "windrow_id": "В-C2-2",
      "edge_id": "C2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 9691.2,
      "end_s": 9739.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-060",
      "windrow_id": "В-C2-2",
      "edge_id": "C2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 9835.2,
      "end_s": 9898.8,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-061",
      "windrow_id": "В-C1-0",
      "edge_id": "C1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 9936.0,
      "end_s": 9984.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-062",
      "windrow_id": "В-C1-0",
      "edge_id": "C1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 10074.6,
      "end_s": 10138.2,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-063",
      "windrow_id": "В-C2-0",
      "edge_id": "C2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 10205.4,
      "end_s": 10253.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-064",
      "windrow_id": "В-C2-0",
      "edge_id": "C2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 10344.0,
      "end_s": 10407.6,
      "volume_m3": 15.9
    },
    {
      "event_id": "З-065",
      "windrow_id": "В-G1-0",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 10530.0,
      "end_s": 10578.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-066",
      "windrow_id": "В-G1-0",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 10684.2,
      "end_s": 10764.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-067",
      "windrow_id": "В-G1-0",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 10936.8,
      "end_s": 10984.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-068",
      "windrow_id": "В-G1-0",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 11123.0,
      "end_s": 11148.6,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-069",
      "windrow_id": "В-G1-1",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 11343.6,
      "end_s": 11391.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-070",
      "windrow_id": "В-G1-1",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 11507.4,
      "end_s": 11587.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-071",
      "windrow_id": "В-G1-1",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 11750.4,
      "end_s": 11798.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-072",
      "windrow_id": "В-G1-1",
      "edge_id": "G1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 11946.2,
      "end_s": 11971.8,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-073",
      "windrow_id": "В-F1-0",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 12172.2,
      "end_s": 12220.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-074",
      "windrow_id": "В-F1-0",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 12345.6,
      "end_s": 12425.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-075",
      "windrow_id": "В-F1-0",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 12609.0,
      "end_s": 12657.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-076",
      "windrow_id": "В-F1-0",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 12814.4,
      "end_s": 12840.0,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-077",
      "windrow_id": "В-F1-1",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 13045.8,
      "end_s": 13093.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-078",
      "windrow_id": "В-F1-1",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 13228.8,
      "end_s": 13308.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-079",
      "windrow_id": "В-F1-1",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 13482.6,
      "end_s": 13530.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-080",
      "windrow_id": "В-F1-1",
      "edge_id": "F1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 13697.6,
      "end_s": 13723.2,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-081",
      "windrow_id": "В-F2-0",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 13885.8,
      "end_s": 13933.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-082",
      "windrow_id": "В-F2-0",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 14078.4,
      "end_s": 14158.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-083",
      "windrow_id": "В-F2-0",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 14255.4,
      "end_s": 14303.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-084",
      "windrow_id": "В-F2-0",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 14480.0,
      "end_s": 14505.6,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-085",
      "windrow_id": "В-F2-1",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 14625.0,
      "end_s": 14673.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-086",
      "windrow_id": "В-F2-1",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 14827.2,
      "end_s": 14907.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-087",
      "windrow_id": "В-F2-1",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 14994.6,
      "end_s": 15042.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-088",
      "windrow_id": "В-F2-1",
      "edge_id": "F2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 15228.8,
      "end_s": 15254.4,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-089",
      "windrow_id": "В-E2-0",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 15382.8,
      "end_s": 15430.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-090",
      "windrow_id": "В-E2-0",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 15594.6,
      "end_s": 15674.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-091",
      "windrow_id": "В-E2-0",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 15789.6,
      "end_s": 15837.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-092",
      "windrow_id": "В-E2-0",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 16033.4,
      "end_s": 16113.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-093",
      "windrow_id": "В-E2-0",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 16196.4,
      "end_s": 16244.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-094",
      "windrow_id": "В-E2-0",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 16472.2,
      "end_s": 16504.2,
      "volume_m3": 8.0
    },
    {
      "event_id": "З-095",
      "windrow_id": "В-G2-1",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 16571.4,
      "end_s": 16619.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-096",
      "windrow_id": "В-G2-1",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 16829.4,
      "end_s": 16909.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-097",
      "windrow_id": "В-G2-1",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 16911.0,
      "end_s": 16959.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-098",
      "windrow_id": "В-G2-1",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 17201.0,
      "end_s": 17226.6,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-099",
      "windrow_id": "В-E2-1",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 17293.8,
      "end_s": 17341.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-100",
      "windrow_id": "В-E2-1",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 17551.8,
      "end_s": 17631.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-101",
      "windrow_id": "В-E2-1",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 17700.6,
      "end_s": 17748.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-102",
      "windrow_id": "В-E2-1",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 17990.6,
      "end_s": 18070.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-103",
      "windrow_id": "В-E2-1",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 18107.4,
      "end_s": 18155.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-104",
      "windrow_id": "В-E2-1",
      "edge_id": "E2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 18429.4,
      "end_s": 18461.4,
      "volume_m3": 8.0
    },
    {
      "event_id": "З-105",
      "windrow_id": "В-G2-0",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 18528.6,
      "end_s": 18576.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-106",
      "windrow_id": "В-G2-0",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 18786.6,
      "end_s": 18866.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-107",
      "windrow_id": "В-G2-0",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 18868.2,
      "end_s": 18916.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-108",
      "windrow_id": "В-G2-0",
      "edge_id": "G2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 19158.2,
      "end_s": 19183.8,
      "volume_m3": 6.4
    },
    {
      "event_id": "З-109",
      "windrow_id": "В-E1-1",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 19318.2,
      "end_s": 19366.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-110",
      "windrow_id": "В-E1-1",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 19490.4,
      "end_s": 19570.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-111",
      "windrow_id": "В-E1-1",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 19687.8,
      "end_s": 19735.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-112",
      "windrow_id": "В-E1-1",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 19892.0,
      "end_s": 19972.0,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-113",
      "windrow_id": "В-E1-1",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 20057.4,
      "end_s": 20105.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-114",
      "windrow_id": "В-E1-1",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 20293.6,
      "end_s": 20325.6,
      "volume_m3": 8.0
    },
    {
      "event_id": "З-115",
      "windrow_id": "В-E1-0",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 20427.0,
      "end_s": 20475.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-116",
      "windrow_id": "В-E1-0",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 20647.2,
      "end_s": 20727.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-117",
      "windrow_id": "В-E1-0",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 20796.6,
      "end_s": 20844.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-118",
      "windrow_id": "В-E1-0",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 21048.8,
      "end_s": 21128.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-119",
      "windrow_id": "В-E1-0",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 21166.2,
      "end_s": 21214.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-120",
      "windrow_id": "В-E1-0",
      "edge_id": "E1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 21450.4,
      "end_s": 21482.4,
      "volume_m3": 8.0
    },
    {
      "event_id": "З-121",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 21616.8,
      "end_s": 21664.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-122",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 21871.2,
      "end_s": 21951.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-123",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 22120.8,
      "end_s": 22168.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-124",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 22407.2,
      "end_s": 22487.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-125",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 22624.8,
      "end_s": 22672.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-126",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 22943.2,
      "end_s": 23023.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-127",
      "windrow_id": "В-L1-0",
      "edge_id": "L1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 23128.8,
      "end_s": 23148.0,
      "volume_m3": 4.8
    },
    {
      "event_id": "З-128",
      "windrow_id": "В-K2-0",
      "edge_id": "K2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 23497.8,
      "end_s": 23577.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-129",
      "windrow_id": "В-K2-0",
      "edge_id": "K2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 23622.6,
      "end_s": 23654.2,
      "volume_m3": 7.9
    },
    {
      "event_id": "З-130",
      "windrow_id": "В-J2-0",
      "edge_id": "J2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 24089.6,
      "end_s": 24169.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-131",
      "windrow_id": "В-J2-0",
      "edge_id": "J2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 24169.6,
      "end_s": 24201.2,
      "volume_m3": 7.9
    },
    {
      "event_id": "З-132",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 24694.4,
      "end_s": 24742.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-133",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 24742.4,
      "end_s": 24822.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-134",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 25235.6,
      "end_s": 25283.6,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-135",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 25352.8,
      "end_s": 25432.8,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-136",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 25776.8,
      "end_s": 25824.8,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-137",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 25963.2,
      "end_s": 26043.2,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-138",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 26318.0,
      "end_s": 26366.0,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-139",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 26573.6,
      "end_s": 26653.6,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-140",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 26859.2,
      "end_s": 26907.2,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-141",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 27184.0,
      "end_s": 27264.0,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-142",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 27400.4,
      "end_s": 27448.4,
      "volume_m3": 12.0
    },
    {
      "event_id": "З-143",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 27794.4,
      "end_s": 27874.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-144",
      "windrow_id": "В-I1-0",
      "edge_id": "I1",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 27941.6,
      "end_s": 27980.0,
      "volume_m3": 9.6
    },
    {
      "event_id": "З-145",
      "windrow_id": "В-I2-0",
      "edge_id": "I2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-02",
      "start_s": 28438.4,
      "end_s": 28518.4,
      "volume_m3": 20.0
    },
    {
      "event_id": "З-146",
      "windrow_id": "В-I2-0",
      "edge_id": "I2",
      "loader_id": "Погрузчик-01",
      "truck_id": "Самосвал-01",
      "start_s": 28518.4,
      "end_s": 28566.4,
      "volume_m3": 12.0
    }
  ],
  "vehicles": [
    {
      "id": "П-01",
      "class": "plow",
      "timeline": [
        {
          "kind": "work",
          "start_s": 0.0,
          "end_s": 91.19999999999999,
          "edge_id": "A1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 91.19999999999999,
          "end_s": 165.59999999999997,
          "edge_id": "B1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 165.59999999999997,
          "end_s": 299.99999999999994,
          "edge_id": "D1",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 299.99999999999994,
          "end_s": 434.3999999999999,
          "edge_id": "D2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 434.3999999999999,
          "end_s": 568.8,
          "edge_id": "D1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 568.8,
          "end_s": 703.1999999999999,
          "edge_id": "D2",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 703.1999999999999,
          "end_s": 777.5999999999999,
          "edge_id": "B2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 777.5999999999999,
          "end_s": 851.9999999999999,
          "edge_id": "B1",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 851.9999999999999,
          "end_s": 926.3999999999999,
          "edge_id": "B2",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 926.3999999999999,
          "end_s": 1017.5999999999999,
          "edge_id": "A2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1017.5999999999999,
          "end_s": 1089.0,
          "from_node": 0,
          "to_node": 2,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1089.0,
          "end_s": 1163.4,
          "edge_id": "C1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1163.4,
          "end_s": 1237.8000000000002,
          "edge_id": "C2",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1237.8000000000002,
          "end_s": 1256.4,
          "from_node": 2,
          "to_node": 3,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1256.4,
          "end_s": 1330.8000000000002,
          "edge_id": "C2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1330.8000000000002,
          "end_s": 1349.4,
          "from_node": 2,
          "to_node": 1,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1349.4,
          "end_s": 1483.8000000000002,
          "edge_id": "G1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1483.8000000000002,
          "end_s": 1517.4,
          "from_node": 4,
          "to_node": 5,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1517.4,
          "end_s": 1651.8000000000002,
          "edge_id": "F1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1651.8000000000002,
          "end_s": 1786.2000000000003,
          "edge_id": "F2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1786.2000000000003,
          "end_s": 1974.3600000000001,
          "edge_id": "E2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1974.3600000000001,
          "end_s": 2108.76,
          "edge_id": "G2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2108.76,
          "end_s": 2142.36,
          "from_node": 1,
          "to_node": 4,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2142.36,
          "end_s": 2276.76,
          "edge_id": "G2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2276.76,
          "end_s": 2310.36,
          "from_node": 1,
          "to_node": 4,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2310.36,
          "end_s": 2498.52,
          "edge_id": "E1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2498.52,
          "end_s": 2532.12,
          "from_node": 5,
          "to_node": 6,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2532.12,
          "end_s": 2751.864,
          "edge_id": "L1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2751.864,
          "end_s": 2826.264,
          "edge_id": "K2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2826.264,
          "end_s": 2900.664,
          "edge_id": "J2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2900.664,
          "end_s": 3400.632,
          "edge_id": "I2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 3400.632,
          "end_s": 3900.6,
          "edge_id": "I1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 3900.6,
          "end_s": 3975.0,
          "edge_id": "J1",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 3975.0,
          "end_s": 4049.4,
          "edge_id": "J2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4049.4,
          "end_s": 4123.8,
          "edge_id": "J1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4123.8,
          "end_s": 4198.2,
          "edge_id": "J2",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4198.2,
          "end_s": 4272.599999999999,
          "edge_id": "J1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4272.599999999999,
          "end_s": 4346.999999999999,
          "edge_id": "K1",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4346.999999999999,
          "end_s": 4421.399999999999,
          "edge_id": "K2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4421.399999999999,
          "end_s": 4495.799999999998,
          "edge_id": "K1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4495.799999999998,
          "end_s": 4570.199999999998,
          "edge_id": "K2",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4570.199999999998,
          "end_s": 4644.599999999998,
          "edge_id": "K1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4644.599999999998,
          "end_s": 4864.343999999997,
          "edge_id": "L2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4864.343999999997,
          "end_s": 5084.087999999997,
          "edge_id": "L1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 5084.087999999997,
          "end_s": 5303.831999999997,
          "edge_id": "L2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5303.831999999997,
          "end_s": 5427.431999999997,
          "from_node": 6,
          "to_node": 0,
          "purpose": "return",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        }
      ]
    },
    {
      "id": "П-02",
      "class": "plow",
      "timeline": [
        {
          "kind": "work",
          "start_s": 0.0,
          "end_s": 114.00000000000001,
          "edge_id": "A1",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 114.00000000000001,
          "end_s": 228.00000000000003,
          "edge_id": "A2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 228.00000000000003,
          "end_s": 342.00000000000006,
          "edge_id": "A1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 342.00000000000006,
          "end_s": 435.00000000000006,
          "edge_id": "B1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 435.00000000000006,
          "end_s": 603.0000000000001,
          "edge_id": "D1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 603.0000000000001,
          "end_s": 771.0000000000001,
          "edge_id": "D2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 771.0000000000001,
          "end_s": 864.0000000000001,
          "edge_id": "B2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 864.0000000000001,
          "end_s": 978.0000000000001,
          "edge_id": "A2",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 978.0000000000001,
          "end_s": 1049.4,
          "from_node": 0,
          "to_node": 2,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1049.4,
          "end_s": 1142.4,
          "edge_id": "C1",
          "pass": 2,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1142.4,
          "end_s": 1235.4,
          "edge_id": "C2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1235.4,
          "end_s": 1328.4,
          "edge_id": "C1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1328.4,
          "end_s": 1395.6000000000001,
          "from_node": 3,
          "to_node": 1,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1395.6000000000001,
          "end_s": 1563.6000000000001,
          "edge_id": "G1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1563.6000000000001,
          "end_s": 1597.2,
          "from_node": 4,
          "to_node": 5,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1597.2,
          "end_s": 1765.2,
          "edge_id": "F1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1765.2,
          "end_s": 1933.2,
          "edge_id": "F2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 1933.2,
          "end_s": 2168.4,
          "edge_id": "E2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2168.4,
          "end_s": 2403.6000000000004,
          "edge_id": "E1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2403.6000000000004,
          "end_s": 2470.8,
          "from_node": 5,
          "to_node": 7,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 2470.8,
          "end_s": 3095.76,
          "edge_id": "I1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 3095.76,
          "end_s": 3720.7200000000003,
          "edge_id": "I2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 3720.7200000000003,
          "end_s": 4014.7200000000003,
          "edge_id": "H2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4014.7200000000003,
          "end_s": 4308.72,
          "edge_id": "H1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4308.72,
          "end_s": 4602.72,
          "edge_id": "H2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 4602.72,
          "end_s": 4896.72,
          "edge_id": "H1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4896.72,
          "end_s": 5031.12,
          "from_node": 7,
          "to_node": 3,
          "purpose": "deadhead",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 5031.12,
          "end_s": 5124.12,
          "edge_id": "M1",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 5124.12,
          "end_s": 5217.12,
          "edge_id": "M2",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 5217.12,
          "end_s": 5310.12,
          "edge_id": "M1",
          "pass": 0,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "work",
          "start_s": 5310.12,
          "end_s": 5403.12,
          "edge_id": "M2",
          "pass": 1,
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5403.12,
          "end_s": 5493.12,
          "from_node": 3,
          "to_node": 0,
          "purpose": "return",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        }
      ]
    },
    {
      "id": "Погрузчик-01",
      "class": "loader",
      "timeline": [
        {
          "kind": "travel",
          "start_s": 0.0,
          "end_s": 45.599999999999994,
          "from_node": 0,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 45.599999999999994,
          "end_s": 91.19999999999999,
          "reason": "windrow_not_ready",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 91.19999999999999,
          "end_s": 139.2,
          "event_id": "З-001",
          "windrow_id": "В-A1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 139.2,
          "end_s": 219.2,
          "event_id": "З-002",
          "windrow_id": "В-A1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 430.79999999999995,
          "end_s": 439.59999999999997,
          "event_id": "З-003",
          "windrow_id": "В-A1-1",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 510.79999999999995,
          "end_s": 590.8,
          "event_id": "З-004",
          "windrow_id": "В-A1-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 731.1999999999999,
          "end_s": 779.1999999999999,
          "event_id": "З-005",
          "windrow_id": "В-A1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 882.3999999999999,
          "end_s": 891.1999999999998,
          "event_id": "З-006",
          "windrow_id": "В-A1-2",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 891.1999999999998,
          "end_s": 958.3999999999999,
          "from_node": 1,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1052.1999999999998,
          "end_s": 1100.1999999999998,
          "event_id": "З-007",
          "windrow_id": "В-B1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1164.1999999999998,
          "end_s": 1227.7999999999997,
          "event_id": "З-008",
          "windrow_id": "В-B1-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1227.7999999999997,
          "end_s": 1310.5999999999997,
          "from_node": 2,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1365.9999999999998,
          "end_s": 1413.9999999999998,
          "event_id": "З-009",
          "windrow_id": "В-A2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1493.5999999999997,
          "end_s": 1573.5999999999997,
          "event_id": "З-010",
          "windrow_id": "В-A2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1751.1999999999996,
          "end_s": 1759.9999999999995,
          "event_id": "З-011",
          "windrow_id": "В-A2-0",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1759.9999999999995,
          "end_s": 1939.9999999999995,
          "from_node": 0,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1939.9999999999995,
          "end_s": 2019.9999999999995,
          "event_id": "З-012",
          "windrow_id": "В-D1-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2089.3999999999996,
          "end_s": 2137.3999999999996,
          "event_id": "З-013",
          "windrow_id": "В-D1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2341.6,
          "end_s": 2415.2,
          "event_id": "З-014",
          "windrow_id": "В-D1-2",
          "volume_m3": 18.4,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2415.2,
          "end_s": 2549.6,
          "from_node": 5,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2549.6,
          "end_s": 2597.6,
          "event_id": "З-015",
          "windrow_id": "В-A1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2721.8,
          "end_s": 2801.8,
          "event_id": "З-016",
          "windrow_id": "В-A1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2889.2000000000003,
          "end_s": 2898.0000000000005,
          "event_id": "З-017",
          "windrow_id": "В-A1-0",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2898.0000000000005,
          "end_s": 2965.2000000000003,
          "from_node": 1,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3074.8,
          "end_s": 3154.8,
          "event_id": "З-018",
          "windrow_id": "В-D2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3171.0000000000005,
          "end_s": 3219.0000000000005,
          "event_id": "З-019",
          "windrow_id": "В-D2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3379.2,
          "end_s": 3452.7999999999997,
          "event_id": "З-020",
          "windrow_id": "В-D2-1",
          "volume_m3": 18.4,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3452.7999999999997,
          "end_s": 3500.7999999999997,
          "event_id": "З-021",
          "windrow_id": "В-B1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3677.1999999999994,
          "end_s": 3740.7999999999993,
          "event_id": "З-022",
          "windrow_id": "В-B1-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3740.7999999999993,
          "end_s": 3807.999999999999,
          "from_node": 2,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3807.999999999999,
          "end_s": 3855.999999999999,
          "event_id": "З-023",
          "windrow_id": "В-D1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3998.7999999999993,
          "end_s": 4078.7999999999993,
          "event_id": "З-024",
          "windrow_id": "В-D1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4177.599999999999,
          "end_s": 4225.599999999999,
          "event_id": "З-025",
          "windrow_id": "В-D1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4400.4,
          "end_s": 4426.0,
          "event_id": "З-026",
          "windrow_id": "В-D1-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4547.2,
          "end_s": 4595.2,
          "event_id": "З-027",
          "windrow_id": "В-D1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4747.6,
          "end_s": 4827.6,
          "event_id": "З-028",
          "windrow_id": "В-D1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4916.8,
          "end_s": 4964.8,
          "event_id": "З-029",
          "windrow_id": "В-D1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5149.200000000001,
          "end_s": 5174.800000000001,
          "event_id": "З-030",
          "windrow_id": "В-D1-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5174.800000000001,
          "end_s": 5272.000000000001,
          "from_node": 5,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5272.000000000001,
          "end_s": 5320.000000000001,
          "event_id": "З-031",
          "windrow_id": "В-D2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5462.800000000001,
          "end_s": 5542.800000000001,
          "event_id": "З-032",
          "windrow_id": "В-D2-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5544.400000000001,
          "end_s": 5592.400000000001,
          "event_id": "З-033",
          "windrow_id": "В-D2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5767.200000000001,
          "end_s": 5792.800000000001,
          "event_id": "З-034",
          "windrow_id": "В-D2-2",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5816.8,
          "end_s": 5864.8,
          "event_id": "З-035",
          "windrow_id": "В-D2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6017.200000000001,
          "end_s": 6097.200000000001,
          "event_id": "З-036",
          "windrow_id": "В-D2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6097.200000000001,
          "end_s": 6145.200000000001,
          "event_id": "З-037",
          "windrow_id": "В-D2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6321.6,
          "end_s": 6347.200000000001,
          "event_id": "З-038",
          "windrow_id": "В-D2-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6347.200000000001,
          "end_s": 6384.400000000001,
          "from_node": 2,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6388.200000000001,
          "end_s": 6436.200000000001,
          "event_id": "З-039",
          "windrow_id": "В-B2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6590.200000000001,
          "end_s": 6653.800000000001,
          "event_id": "З-040",
          "windrow_id": "В-B2-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6653.800000000001,
          "end_s": 6721.000000000001,
          "from_node": 1,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6721.000000000001,
          "end_s": 6769.000000000001,
          "event_id": "З-041",
          "windrow_id": "В-B1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6926.800000000001,
          "end_s": 6990.4000000000015,
          "event_id": "З-042",
          "windrow_id": "В-B1-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6990.4000000000015,
          "end_s": 7027.600000000001,
          "from_node": 2,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7027.600000000001,
          "end_s": 7075.600000000001,
          "event_id": "З-043",
          "windrow_id": "В-B2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7233.4000000000015,
          "end_s": 7297.000000000002,
          "event_id": "З-044",
          "windrow_id": "В-B2-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7367.200000000002,
          "end_s": 7415.200000000002,
          "event_id": "З-045",
          "windrow_id": "В-B2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7588.600000000002,
          "end_s": 7652.200000000003,
          "event_id": "З-046",
          "windrow_id": "В-B2-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7652.200000000003,
          "end_s": 7697.800000000003,
          "from_node": 1,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7729.600000000002,
          "end_s": 7777.600000000002,
          "event_id": "З-047",
          "windrow_id": "В-A2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7966.600000000003,
          "end_s": 8046.600000000003,
          "event_id": "З-048",
          "windrow_id": "В-A2-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8114.800000000003,
          "end_s": 8123.600000000003,
          "event_id": "З-049",
          "windrow_id": "В-A2-2",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8383.800000000005,
          "end_s": 8463.800000000005,
          "event_id": "З-050",
          "windrow_id": "В-A2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8463.800000000005,
          "end_s": 8511.800000000005,
          "event_id": "З-051",
          "windrow_id": "В-A2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8801.000000000005,
          "end_s": 8809.800000000005,
          "event_id": "З-052",
          "windrow_id": "В-A2-1",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8809.800000000005,
          "end_s": 8959.800000000005,
          "from_node": 0,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8959.800000000005,
          "end_s": 9007.800000000005,
          "event_id": "З-053",
          "windrow_id": "В-C1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9057.000000000005,
          "end_s": 9120.600000000006,
          "event_id": "З-054",
          "windrow_id": "В-C1-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9165.000000000005,
          "end_s": 9213.000000000005,
          "event_id": "З-055",
          "windrow_id": "В-C1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9277.800000000007,
          "end_s": 9341.400000000007,
          "event_id": "З-056",
          "windrow_id": "В-C1-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9341.400000000007,
          "end_s": 9408.600000000008,
          "from_node": 3,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9418.800000000007,
          "end_s": 9466.800000000007,
          "event_id": "З-057",
          "windrow_id": "В-C2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9547.200000000008,
          "end_s": 9610.800000000008,
          "event_id": "З-058",
          "windrow_id": "В-C2-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9691.200000000008,
          "end_s": 9739.200000000008,
          "event_id": "З-059",
          "windrow_id": "В-C2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9835.20000000001,
          "end_s": 9898.80000000001,
          "event_id": "З-060",
          "windrow_id": "В-C2-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9898.80000000001,
          "end_s": 9936.000000000011,
          "from_node": 2,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9936.000000000011,
          "end_s": 9984.000000000011,
          "event_id": "З-061",
          "windrow_id": "В-C1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10074.600000000011,
          "end_s": 10138.200000000012,
          "event_id": "З-062",
          "windrow_id": "В-C1-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10138.200000000012,
          "end_s": 10205.400000000012,
          "from_node": 3,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10205.400000000012,
          "end_s": 10253.400000000012,
          "event_id": "З-063",
          "windrow_id": "В-C2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10344.000000000013,
          "end_s": 10407.600000000013,
          "event_id": "З-064",
          "windrow_id": "В-C2-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10407.600000000013,
          "end_s": 10512.000000000013,
          "from_node": 2,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10530.000000000013,
          "end_s": 10578.000000000013,
          "event_id": "З-065",
          "windrow_id": "В-G1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10684.200000000013,
          "end_s": 10764.200000000013,
          "event_id": "З-066",
          "windrow_id": "В-G1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10936.800000000012,
          "end_s": 10984.800000000012,
          "event_id": "З-067",
          "windrow_id": "В-G1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11123.000000000013,
          "end_s": 11148.600000000013,
          "event_id": "З-068",
          "windrow_id": "В-G1-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11343.600000000011,
          "end_s": 11391.600000000011,
          "event_id": "З-069",
          "windrow_id": "В-G1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11507.400000000012,
          "end_s": 11587.400000000012,
          "event_id": "З-070",
          "windrow_id": "В-G1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11750.40000000001,
          "end_s": 11798.40000000001,
          "event_id": "З-071",
          "windrow_id": "В-G1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11946.200000000012,
          "end_s": 11971.800000000012,
          "event_id": "З-072",
          "windrow_id": "В-G1-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11971.800000000012,
          "end_s": 12106.200000000012,
          "from_node": 4,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12172.20000000001,
          "end_s": 12220.20000000001,
          "event_id": "З-073",
          "windrow_id": "В-F1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12345.600000000011,
          "end_s": 12425.600000000011,
          "event_id": "З-074",
          "windrow_id": "В-F1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12609.00000000001,
          "end_s": 12657.00000000001,
          "event_id": "З-075",
          "windrow_id": "В-F1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12814.40000000001,
          "end_s": 12840.000000000011,
          "event_id": "З-076",
          "windrow_id": "В-F1-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13045.800000000008,
          "end_s": 13093.800000000008,
          "event_id": "З-077",
          "windrow_id": "В-F1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13228.80000000001,
          "end_s": 13308.80000000001,
          "event_id": "З-078",
          "windrow_id": "В-F1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13482.600000000008,
          "end_s": 13530.600000000008,
          "event_id": "З-079",
          "windrow_id": "В-F1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13697.60000000001,
          "end_s": 13723.20000000001,
          "event_id": "З-080",
          "windrow_id": "В-F1-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13723.20000000001,
          "end_s": 13790.40000000001,
          "from_node": 6,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13885.800000000007,
          "end_s": 13933.800000000007,
          "event_id": "З-081",
          "windrow_id": "В-F2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14078.400000000009,
          "end_s": 14158.400000000009,
          "event_id": "З-082",
          "windrow_id": "В-F2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14255.400000000005,
          "end_s": 14303.400000000005,
          "event_id": "З-083",
          "windrow_id": "В-F2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14480.000000000007,
          "end_s": 14505.600000000008,
          "event_id": "З-084",
          "windrow_id": "В-F2-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14625.000000000004,
          "end_s": 14673.000000000004,
          "event_id": "З-085",
          "windrow_id": "В-F2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14827.200000000006,
          "end_s": 14907.200000000006,
          "event_id": "З-086",
          "windrow_id": "В-F2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14994.600000000002,
          "end_s": 15042.600000000002,
          "event_id": "З-087",
          "windrow_id": "В-F2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15228.800000000005,
          "end_s": 15254.400000000005,
          "event_id": "З-088",
          "windrow_id": "В-F2-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15254.400000000005,
          "end_s": 15321.600000000006,
          "from_node": 5,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15382.800000000001,
          "end_s": 15430.800000000001,
          "event_id": "З-089",
          "windrow_id": "В-E2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15594.600000000004,
          "end_s": 15674.600000000004,
          "event_id": "З-090",
          "windrow_id": "В-E2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15789.6,
          "end_s": 15837.6,
          "event_id": "З-091",
          "windrow_id": "В-E2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16033.400000000003,
          "end_s": 16113.400000000003,
          "event_id": "З-092",
          "windrow_id": "В-E2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16196.4,
          "end_s": 16244.4,
          "event_id": "З-093",
          "windrow_id": "В-E2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16472.200000000004,
          "end_s": 16504.200000000004,
          "event_id": "З-094",
          "windrow_id": "В-E2-0",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16504.200000000004,
          "end_s": 16571.400000000005,
          "from_node": 4,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16571.400000000005,
          "end_s": 16619.400000000005,
          "event_id": "З-095",
          "windrow_id": "В-G2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16829.400000000005,
          "end_s": 16909.400000000005,
          "event_id": "З-096",
          "windrow_id": "В-G2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16911.000000000004,
          "end_s": 16959.000000000004,
          "event_id": "З-097",
          "windrow_id": "В-G2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17201.000000000004,
          "end_s": 17226.600000000002,
          "event_id": "З-098",
          "windrow_id": "В-G2-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17226.600000000002,
          "end_s": 17293.800000000003,
          "from_node": 1,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17293.800000000003,
          "end_s": 17341.800000000003,
          "event_id": "З-099",
          "windrow_id": "В-E2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17551.800000000003,
          "end_s": 17631.800000000003,
          "event_id": "З-100",
          "windrow_id": "В-E2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17700.600000000006,
          "end_s": 17748.600000000006,
          "event_id": "З-101",
          "windrow_id": "В-E2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17990.600000000006,
          "end_s": 18070.600000000006,
          "event_id": "З-102",
          "windrow_id": "В-E2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18107.40000000001,
          "end_s": 18155.40000000001,
          "event_id": "З-103",
          "windrow_id": "В-E2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18429.40000000001,
          "end_s": 18461.40000000001,
          "event_id": "З-104",
          "windrow_id": "В-E2-1",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18461.40000000001,
          "end_s": 18528.60000000001,
          "from_node": 4,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18528.60000000001,
          "end_s": 18576.60000000001,
          "event_id": "З-105",
          "windrow_id": "В-G2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18786.60000000001,
          "end_s": 18866.60000000001,
          "event_id": "З-106",
          "windrow_id": "В-G2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18868.200000000008,
          "end_s": 18916.200000000008,
          "event_id": "З-107",
          "windrow_id": "В-G2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19158.200000000008,
          "end_s": 19183.800000000007,
          "event_id": "З-108",
          "windrow_id": "В-G2-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19183.800000000007,
          "end_s": 19318.200000000008,
          "from_node": 1,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19318.200000000008,
          "end_s": 19366.200000000008,
          "event_id": "З-109",
          "windrow_id": "В-E1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19490.400000000005,
          "end_s": 19570.400000000005,
          "event_id": "З-110",
          "windrow_id": "В-E1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19687.800000000007,
          "end_s": 19735.800000000007,
          "event_id": "З-111",
          "windrow_id": "В-E1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19892.000000000004,
          "end_s": 19972.000000000004,
          "event_id": "З-112",
          "windrow_id": "В-E1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20057.400000000005,
          "end_s": 20105.400000000005,
          "event_id": "З-113",
          "windrow_id": "В-E1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20293.600000000002,
          "end_s": 20325.600000000002,
          "event_id": "З-114",
          "windrow_id": "В-E1-1",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20427.000000000004,
          "end_s": 20475.000000000004,
          "event_id": "З-115",
          "windrow_id": "В-E1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20647.2,
          "end_s": 20727.2,
          "event_id": "З-116",
          "windrow_id": "В-E1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20796.600000000002,
          "end_s": 20844.600000000002,
          "event_id": "З-117",
          "windrow_id": "В-E1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21048.8,
          "end_s": 21128.8,
          "event_id": "З-118",
          "windrow_id": "В-E1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21166.2,
          "end_s": 21214.2,
          "event_id": "З-119",
          "windrow_id": "В-E1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21450.399999999998,
          "end_s": 21482.399999999998,
          "event_id": "З-120",
          "windrow_id": "В-E1-0",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21482.399999999998,
          "end_s": 21616.8,
          "from_node": 5,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21616.8,
          "end_s": 21664.8,
          "event_id": "З-121",
          "windrow_id": "В-L1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21871.199999999997,
          "end_s": 21951.199999999997,
          "event_id": "З-122",
          "windrow_id": "В-L1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22120.8,
          "end_s": 22168.8,
          "event_id": "З-123",
          "windrow_id": "В-L1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22407.199999999997,
          "end_s": 22487.199999999997,
          "event_id": "З-124",
          "windrow_id": "В-L1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22624.8,
          "end_s": 22672.8,
          "event_id": "З-125",
          "windrow_id": "В-L1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22943.199999999997,
          "end_s": 23023.199999999997,
          "event_id": "З-126",
          "windrow_id": "В-L1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 23128.8,
          "end_s": 23148.0,
          "event_id": "З-127",
          "windrow_id": "В-L1-0",
          "volume_m3": 4.799999999999997,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23148.0,
          "end_s": 23185.2,
          "from_node": 10,
          "to_node": 9,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 23497.799999999996,
          "end_s": 23577.799999999996,
          "event_id": "З-128",
          "windrow_id": "В-K2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 23622.6,
          "end_s": 23654.199999999997,
          "event_id": "З-129",
          "windrow_id": "В-K2-0",
          "volume_m3": 7.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23654.199999999997,
          "end_s": 23691.399999999998,
          "from_node": 9,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24089.599999999995,
          "end_s": 24169.599999999995,
          "event_id": "З-130",
          "windrow_id": "В-J2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24169.599999999995,
          "end_s": 24201.199999999993,
          "event_id": "З-131",
          "windrow_id": "В-J2-0",
          "volume_m3": 7.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24694.39999999999,
          "end_s": 24742.39999999999,
          "event_id": "З-132",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24742.39999999999,
          "end_s": 24822.39999999999,
          "event_id": "З-133",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25235.599999999988,
          "end_s": 25283.599999999988,
          "event_id": "З-134",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25352.799999999992,
          "end_s": 25432.799999999992,
          "event_id": "З-135",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25776.799999999985,
          "end_s": 25824.799999999985,
          "event_id": "З-136",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25963.199999999993,
          "end_s": 26043.199999999993,
          "event_id": "З-137",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 26317.99999999998,
          "end_s": 26365.99999999998,
          "event_id": "З-138",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 26573.599999999995,
          "end_s": 26653.599999999995,
          "event_id": "З-139",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 26859.19999999998,
          "end_s": 26907.19999999998,
          "event_id": "З-140",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27183.999999999996,
          "end_s": 27263.999999999996,
          "event_id": "З-141",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27400.399999999976,
          "end_s": 27448.399999999976,
          "event_id": "З-142",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27794.399999999998,
          "end_s": 27874.399999999998,
          "event_id": "З-143",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27941.599999999973,
          "end_s": 27979.999999999975,
          "event_id": "З-144",
          "windrow_id": "В-I1-0",
          "volume_m3": 9.599999999999994,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27979.999999999975,
          "end_s": 28047.199999999975,
          "from_node": 8,
          "to_node": 7,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 28438.399999999998,
          "end_s": 28518.399999999998,
          "event_id": "З-145",
          "windrow_id": "В-I2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 28518.399999999998,
          "end_s": 28566.399999999998,
          "event_id": "З-146",
          "windrow_id": "В-I2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28566.399999999998,
          "end_s": 28633.6,
          "from_node": 7,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28633.6,
          "end_s": 28670.8,
          "from_node": 8,
          "to_node": 9,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28670.8,
          "end_s": 28842.399999999998,
          "from_node": 9,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28842.399999999998,
          "end_s": 28955.199999999997,
          "from_node": 4,
          "to_node": 0,
          "purpose": "return",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        }
      ]
    },
    {
      "id": "Самосвал-01",
      "class": "truck",
      "timeline": [
        {
          "kind": "travel",
          "start_s": 0.0,
          "end_s": 22.799999999999997,
          "from_node": 0,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 22.799999999999997,
          "end_s": 91.19999999999999,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 91.19999999999999,
          "end_s": 139.2,
          "event_id": "З-001",
          "windrow_id": "В-A1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 139.2,
          "end_s": 224.99999999999997,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 224.99999999999997,
          "end_s": 345.0,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 345.0,
          "end_s": 430.79999999999995,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 430.79999999999995,
          "end_s": 439.59999999999997,
          "event_id": "З-003",
          "windrow_id": "В-A1-1",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 439.59999999999997,
          "end_s": 525.4,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 525.4,
          "end_s": 645.4,
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 645.4,
          "end_s": 731.1999999999999,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 731.1999999999999,
          "end_s": 779.1999999999999,
          "event_id": "З-005",
          "windrow_id": "В-A1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 779.1999999999999,
          "end_s": 864.9999999999999,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 864.9999999999999,
          "end_s": 984.9999999999999,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 984.9999999999999,
          "end_s": 1052.1999999999998,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1052.1999999999998,
          "end_s": 1100.1999999999998,
          "event_id": "З-007",
          "windrow_id": "В-B1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1100.1999999999998,
          "end_s": 1137.3999999999999,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 1137.3999999999999,
          "end_s": 1257.3999999999999,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1257.3999999999999,
          "end_s": 1365.9999999999998,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1365.9999999999998,
          "end_s": 1413.9999999999998,
          "event_id": "З-009",
          "windrow_id": "В-A2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1413.9999999999998,
          "end_s": 1522.5999999999997,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 1522.5999999999997,
          "end_s": 1642.5999999999997,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1642.5999999999997,
          "end_s": 1751.1999999999996,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1751.1999999999996,
          "end_s": 1759.9999999999995,
          "event_id": "З-011",
          "windrow_id": "В-A2-0",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1759.9999999999995,
          "end_s": 1868.5999999999995,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 1868.5999999999995,
          "end_s": 1988.5999999999995,
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1988.5999999999995,
          "end_s": 2089.3999999999996,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2089.3999999999996,
          "end_s": 2137.3999999999996,
          "event_id": "З-013",
          "windrow_id": "В-D1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2137.3999999999996,
          "end_s": 2238.2,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 2238.2,
          "end_s": 2358.2,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2358.2,
          "end_s": 2444.0,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 2444.0,
          "end_s": 2549.6,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2549.6,
          "end_s": 2597.6,
          "event_id": "З-015",
          "windrow_id": "В-A1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2597.6,
          "end_s": 2683.4,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 2683.4,
          "end_s": 2803.4,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2803.4,
          "end_s": 2889.2000000000003,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2889.2000000000003,
          "end_s": 2898.0000000000005,
          "event_id": "З-017",
          "windrow_id": "В-A1-0",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2898.0000000000005,
          "end_s": 2983.8000000000006,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 2983.8000000000006,
          "end_s": 3103.8000000000006,
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3103.8000000000006,
          "end_s": 3171.0000000000005,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3171.0000000000005,
          "end_s": 3219.0000000000005,
          "event_id": "З-019",
          "windrow_id": "В-D2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3219.0000000000005,
          "end_s": 3256.2000000000003,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 3256.2000000000003,
          "end_s": 3376.2000000000003,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3376.2000000000003,
          "end_s": 3443.4,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 3443.4,
          "end_s": 3452.7999999999997,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3452.7999999999997,
          "end_s": 3500.7999999999997,
          "event_id": "З-021",
          "windrow_id": "В-B1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3500.7999999999997,
          "end_s": 3537.9999999999995,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 3537.9999999999995,
          "end_s": 3657.9999999999995,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3657.9999999999995,
          "end_s": 3758.7999999999997,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 3758.7999999999997,
          "end_s": 3807.999999999999,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3807.999999999999,
          "end_s": 3855.999999999999,
          "event_id": "З-023",
          "windrow_id": "В-D1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3855.999999999999,
          "end_s": 3956.7999999999993,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 3956.7999999999993,
          "end_s": 4076.7999999999993,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4076.7999999999993,
          "end_s": 4177.599999999999,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4177.599999999999,
          "end_s": 4225.599999999999,
          "event_id": "З-025",
          "windrow_id": "В-D1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4225.599999999999,
          "end_s": 4326.4,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 4326.4,
          "end_s": 4446.4,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4446.4,
          "end_s": 4547.2,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4547.2,
          "end_s": 4595.2,
          "event_id": "З-027",
          "windrow_id": "В-D1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4595.2,
          "end_s": 4696.0,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 4696.0,
          "end_s": 4816.0,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4816.0,
          "end_s": 4916.8,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4916.8,
          "end_s": 4964.8,
          "event_id": "З-029",
          "windrow_id": "В-D1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4964.8,
          "end_s": 5065.6,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5065.6,
          "end_s": 5185.6,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5185.6,
          "end_s": 5252.8,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 5252.8,
          "end_s": 5272.000000000001,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5272.000000000001,
          "end_s": 5320.000000000001,
          "event_id": "З-031",
          "windrow_id": "В-D2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5320.000000000001,
          "end_s": 5357.200000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5357.200000000001,
          "end_s": 5477.200000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5477.200000000001,
          "end_s": 5544.400000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5544.400000000001,
          "end_s": 5592.400000000001,
          "event_id": "З-033",
          "windrow_id": "В-D2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5592.400000000001,
          "end_s": 5629.6,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5629.6,
          "end_s": 5749.6,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5749.6,
          "end_s": 5816.8,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5816.8,
          "end_s": 5864.8,
          "event_id": "З-035",
          "windrow_id": "В-D2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5864.8,
          "end_s": 5902.0,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5902.0,
          "end_s": 6022.0,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6022.0,
          "end_s": 6089.2,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 6089.2,
          "end_s": 6097.200000000001,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6097.200000000001,
          "end_s": 6145.200000000001,
          "event_id": "З-037",
          "windrow_id": "В-D2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6145.200000000001,
          "end_s": 6182.400000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 6182.400000000001,
          "end_s": 6302.400000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6302.400000000001,
          "end_s": 6388.200000000001,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6388.200000000001,
          "end_s": 6436.200000000001,
          "event_id": "З-039",
          "windrow_id": "В-B2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6436.200000000001,
          "end_s": 6522.000000000001,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 6522.000000000001,
          "end_s": 6642.000000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6642.000000000001,
          "end_s": 6709.200000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 6709.200000000001,
          "end_s": 6721.000000000001,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6721.000000000001,
          "end_s": 6769.000000000001,
          "event_id": "З-041",
          "windrow_id": "В-B1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6769.000000000001,
          "end_s": 6806.200000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 6806.200000000001,
          "end_s": 6926.200000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6926.200000000001,
          "end_s": 7012.000000000001,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 7012.000000000001,
          "end_s": 7027.600000000001,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7027.600000000001,
          "end_s": 7075.600000000001,
          "event_id": "З-043",
          "windrow_id": "В-B2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7075.600000000001,
          "end_s": 7161.4000000000015,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 7161.4000000000015,
          "end_s": 7281.4000000000015,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7281.4000000000015,
          "end_s": 7367.200000000002,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7367.200000000002,
          "end_s": 7415.200000000002,
          "event_id": "З-045",
          "windrow_id": "В-B2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7415.200000000002,
          "end_s": 7501.000000000002,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 7501.000000000002,
          "end_s": 7621.000000000002,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7621.000000000002,
          "end_s": 7729.600000000002,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7729.600000000002,
          "end_s": 7777.600000000002,
          "event_id": "З-047",
          "windrow_id": "В-A2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7777.600000000002,
          "end_s": 7886.200000000003,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 7886.200000000003,
          "end_s": 8006.200000000003,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8006.200000000003,
          "end_s": 8114.800000000003,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8114.800000000003,
          "end_s": 8123.600000000003,
          "event_id": "З-049",
          "windrow_id": "В-A2-2",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8123.600000000003,
          "end_s": 8232.200000000003,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 8232.200000000003,
          "end_s": 8352.200000000003,
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8352.200000000003,
          "end_s": 8460.800000000003,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 8460.800000000003,
          "end_s": 8463.800000000005,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8463.800000000005,
          "end_s": 8511.800000000005,
          "event_id": "З-051",
          "windrow_id": "В-A2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8511.800000000005,
          "end_s": 8620.400000000005,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 8620.400000000005,
          "end_s": 8740.400000000005,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8740.400000000005,
          "end_s": 8759.000000000005,
          "from_node": 11,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 8759.000000000005,
          "end_s": 8959.800000000005,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8959.800000000005,
          "end_s": 9007.800000000005,
          "event_id": "З-053",
          "windrow_id": "В-C1-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9007.800000000005,
          "end_s": 9026.400000000005,
          "from_node": 3,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9026.400000000005,
          "end_s": 9146.400000000005,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9146.400000000005,
          "end_s": 9165.000000000005,
          "from_node": 11,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9165.000000000005,
          "end_s": 9213.000000000005,
          "event_id": "З-055",
          "windrow_id": "В-C1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9213.000000000005,
          "end_s": 9231.600000000006,
          "from_node": 3,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9231.600000000006,
          "end_s": 9351.600000000006,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9351.600000000006,
          "end_s": 9418.800000000007,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9418.800000000007,
          "end_s": 9466.800000000007,
          "event_id": "З-057",
          "windrow_id": "В-C2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9466.800000000007,
          "end_s": 9504.000000000007,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9504.000000000007,
          "end_s": 9624.000000000007,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9624.000000000007,
          "end_s": 9691.200000000008,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9691.200000000008,
          "end_s": 9739.200000000008,
          "event_id": "З-059",
          "windrow_id": "В-C2-2",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9739.200000000008,
          "end_s": 9776.400000000009,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9776.400000000009,
          "end_s": 9896.400000000009,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9896.400000000009,
          "end_s": 9915.00000000001,
          "from_node": 11,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 9915.00000000001,
          "end_s": 9936.000000000011,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9936.000000000011,
          "end_s": 9984.000000000011,
          "event_id": "З-061",
          "windrow_id": "В-C1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9984.000000000011,
          "end_s": 10002.600000000011,
          "from_node": 3,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 10002.600000000011,
          "end_s": 10122.600000000011,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10122.600000000011,
          "end_s": 10189.800000000012,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 10189.800000000012,
          "end_s": 10205.400000000012,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10205.400000000012,
          "end_s": 10253.400000000012,
          "event_id": "З-063",
          "windrow_id": "В-C2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10253.400000000012,
          "end_s": 10290.600000000013,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 10290.600000000013,
          "end_s": 10410.600000000013,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10410.600000000013,
          "end_s": 10530.000000000013,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10530.000000000013,
          "end_s": 10578.000000000013,
          "event_id": "З-065",
          "windrow_id": "В-G1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10578.000000000013,
          "end_s": 10697.400000000012,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 10697.400000000012,
          "end_s": 10817.400000000012,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10817.400000000012,
          "end_s": 10936.800000000012,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10936.800000000012,
          "end_s": 10984.800000000012,
          "event_id": "З-067",
          "windrow_id": "В-G1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10984.800000000012,
          "end_s": 11104.200000000012,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 11104.200000000012,
          "end_s": 11224.200000000012,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11224.200000000012,
          "end_s": 11343.600000000011,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11343.600000000011,
          "end_s": 11391.600000000011,
          "event_id": "З-069",
          "windrow_id": "В-G1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11391.600000000011,
          "end_s": 11511.000000000011,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 11511.000000000011,
          "end_s": 11631.000000000011,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11631.000000000011,
          "end_s": 11750.40000000001,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11750.40000000001,
          "end_s": 11798.40000000001,
          "event_id": "З-071",
          "windrow_id": "В-G1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11798.40000000001,
          "end_s": 11917.80000000001,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 11917.80000000001,
          "end_s": 12037.80000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12037.80000000001,
          "end_s": 12172.20000000001,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12172.20000000001,
          "end_s": 12220.20000000001,
          "event_id": "З-073",
          "windrow_id": "В-F1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12220.20000000001,
          "end_s": 12354.60000000001,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 12354.60000000001,
          "end_s": 12474.60000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12474.60000000001,
          "end_s": 12609.00000000001,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12609.00000000001,
          "end_s": 12657.00000000001,
          "event_id": "З-075",
          "windrow_id": "В-F1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12657.00000000001,
          "end_s": 12791.400000000009,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 12791.400000000009,
          "end_s": 12911.400000000009,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12911.400000000009,
          "end_s": 13045.800000000008,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13045.800000000008,
          "end_s": 13093.800000000008,
          "event_id": "З-077",
          "windrow_id": "В-F1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13093.800000000008,
          "end_s": 13228.200000000008,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 13228.200000000008,
          "end_s": 13348.200000000008,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13348.200000000008,
          "end_s": 13482.600000000008,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13482.600000000008,
          "end_s": 13530.600000000008,
          "event_id": "З-079",
          "windrow_id": "В-F1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13530.600000000008,
          "end_s": 13665.000000000007,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 13665.000000000007,
          "end_s": 13785.000000000007,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13785.000000000007,
          "end_s": 13885.800000000007,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13885.800000000007,
          "end_s": 13933.800000000007,
          "event_id": "З-081",
          "windrow_id": "В-F2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13933.800000000007,
          "end_s": 14034.600000000006,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 14034.600000000006,
          "end_s": 14154.600000000006,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14154.600000000006,
          "end_s": 14255.400000000005,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14255.400000000005,
          "end_s": 14303.400000000005,
          "event_id": "З-083",
          "windrow_id": "В-F2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14303.400000000005,
          "end_s": 14404.200000000004,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 14404.200000000004,
          "end_s": 14524.200000000004,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14524.200000000004,
          "end_s": 14625.000000000004,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14625.000000000004,
          "end_s": 14673.000000000004,
          "event_id": "З-085",
          "windrow_id": "В-F2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14673.000000000004,
          "end_s": 14773.800000000003,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 14773.800000000003,
          "end_s": 14893.800000000003,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14893.800000000003,
          "end_s": 14994.600000000002,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14994.600000000002,
          "end_s": 15042.600000000002,
          "event_id": "З-087",
          "windrow_id": "В-F2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15042.600000000002,
          "end_s": 15143.400000000001,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 15143.400000000001,
          "end_s": 15263.400000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15263.400000000001,
          "end_s": 15382.800000000001,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15382.800000000001,
          "end_s": 15430.800000000001,
          "event_id": "З-089",
          "windrow_id": "В-E2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15430.800000000001,
          "end_s": 15550.2,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 15550.2,
          "end_s": 15670.2,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15670.2,
          "end_s": 15789.6,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15789.6,
          "end_s": 15837.6,
          "event_id": "З-091",
          "windrow_id": "В-E2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15837.6,
          "end_s": 15957.0,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 15957.0,
          "end_s": 16077.0,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16077.0,
          "end_s": 16196.4,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16196.4,
          "end_s": 16244.4,
          "event_id": "З-093",
          "windrow_id": "В-E2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16244.4,
          "end_s": 16363.8,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 16363.8,
          "end_s": 16483.8,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16483.8,
          "end_s": 16569.6,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 16569.6,
          "end_s": 16571.400000000005,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16571.400000000005,
          "end_s": 16619.400000000005,
          "event_id": "З-095",
          "windrow_id": "В-G2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16619.400000000005,
          "end_s": 16705.200000000004,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 16705.200000000004,
          "end_s": 16825.200000000004,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16825.200000000004,
          "end_s": 16911.000000000004,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16911.000000000004,
          "end_s": 16959.000000000004,
          "event_id": "З-097",
          "windrow_id": "В-G2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16959.000000000004,
          "end_s": 17044.800000000003,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 17044.800000000003,
          "end_s": 17164.800000000003,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17164.800000000003,
          "end_s": 17284.200000000004,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 17284.200000000004,
          "end_s": 17293.800000000003,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17293.800000000003,
          "end_s": 17341.800000000003,
          "event_id": "З-099",
          "windrow_id": "В-E2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17341.800000000003,
          "end_s": 17461.200000000004,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 17461.200000000004,
          "end_s": 17581.200000000004,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17581.200000000004,
          "end_s": 17700.600000000006,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17700.600000000006,
          "end_s": 17748.600000000006,
          "event_id": "З-101",
          "windrow_id": "В-E2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17748.600000000006,
          "end_s": 17868.000000000007,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 17868.000000000007,
          "end_s": 17988.000000000007,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17988.000000000007,
          "end_s": 18107.40000000001,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18107.40000000001,
          "end_s": 18155.40000000001,
          "event_id": "З-103",
          "windrow_id": "В-E2-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18155.40000000001,
          "end_s": 18274.80000000001,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 18274.80000000001,
          "end_s": 18394.80000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18394.80000000001,
          "end_s": 18480.60000000001,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 18480.60000000001,
          "end_s": 18528.60000000001,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18528.60000000001,
          "end_s": 18576.60000000001,
          "event_id": "З-105",
          "windrow_id": "В-G2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18576.60000000001,
          "end_s": 18662.40000000001,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 18662.40000000001,
          "end_s": 18782.40000000001,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18782.40000000001,
          "end_s": 18868.200000000008,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18868.200000000008,
          "end_s": 18916.200000000008,
          "event_id": "З-107",
          "windrow_id": "В-G2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18916.200000000008,
          "end_s": 19002.000000000007,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 19002.000000000007,
          "end_s": 19122.000000000007,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19122.000000000007,
          "end_s": 19222.800000000007,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 19222.800000000007,
          "end_s": 19318.200000000008,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19318.200000000008,
          "end_s": 19366.200000000008,
          "event_id": "З-109",
          "windrow_id": "В-E1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19366.200000000008,
          "end_s": 19467.000000000007,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 19467.000000000007,
          "end_s": 19587.000000000007,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19587.000000000007,
          "end_s": 19687.800000000007,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19687.800000000007,
          "end_s": 19735.800000000007,
          "event_id": "З-111",
          "windrow_id": "В-E1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19735.800000000007,
          "end_s": 19836.600000000006,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 19836.600000000006,
          "end_s": 19956.600000000006,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19956.600000000006,
          "end_s": 20057.400000000005,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20057.400000000005,
          "end_s": 20105.400000000005,
          "event_id": "З-113",
          "windrow_id": "В-E1-1",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20105.400000000005,
          "end_s": 20206.200000000004,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 20206.200000000004,
          "end_s": 20326.200000000004,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20326.200000000004,
          "end_s": 20427.000000000004,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20427.000000000004,
          "end_s": 20475.000000000004,
          "event_id": "З-115",
          "windrow_id": "В-E1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20475.000000000004,
          "end_s": 20575.800000000003,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 20575.800000000003,
          "end_s": 20695.800000000003,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20695.800000000003,
          "end_s": 20796.600000000002,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20796.600000000002,
          "end_s": 20844.600000000002,
          "event_id": "З-117",
          "windrow_id": "В-E1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20844.600000000002,
          "end_s": 20945.4,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 20945.4,
          "end_s": 21065.4,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21065.4,
          "end_s": 21166.2,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21166.2,
          "end_s": 21214.2,
          "event_id": "З-119",
          "windrow_id": "В-E1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21214.2,
          "end_s": 21315.0,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 21315.0,
          "end_s": 21435.0,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21435.0,
          "end_s": 21603.0,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 21603.0,
          "end_s": 21616.8,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21616.8,
          "end_s": 21664.8,
          "event_id": "З-121",
          "windrow_id": "В-L1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21664.8,
          "end_s": 21832.8,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 21832.8,
          "end_s": 21952.8,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21952.8,
          "end_s": 22120.8,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22120.8,
          "end_s": 22168.8,
          "event_id": "З-123",
          "windrow_id": "В-L1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22168.8,
          "end_s": 22336.8,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 22336.8,
          "end_s": 22456.8,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22456.8,
          "end_s": 22624.8,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22624.8,
          "end_s": 22672.8,
          "event_id": "З-125",
          "windrow_id": "В-L1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22672.8,
          "end_s": 22840.8,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 22840.8,
          "end_s": 22960.8,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22960.8,
          "end_s": 23128.8,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 23128.8,
          "end_s": 23148.0,
          "event_id": "З-127",
          "windrow_id": "В-L1-0",
          "volume_m3": 4.799999999999997,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23148.0,
          "end_s": 23316.0,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 23316.0,
          "end_s": 23436.0,
          "volume_m3": 4.799999999999997,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23436.0,
          "end_s": 23622.6,
          "from_node": 11,
          "to_node": 9,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 23622.6,
          "end_s": 23654.199999999997,
          "event_id": "З-129",
          "windrow_id": "В-K2-0",
          "volume_m3": 7.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23654.199999999997,
          "end_s": 23840.799999999996,
          "from_node": 9,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 23840.799999999996,
          "end_s": 23960.799999999996,
          "volume_m3": 7.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23960.799999999996,
          "end_s": 24147.399999999994,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 24147.399999999994,
          "end_s": 24169.599999999995,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24169.599999999995,
          "end_s": 24201.199999999993,
          "event_id": "З-131",
          "windrow_id": "В-J2-0",
          "volume_m3": 7.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 24201.199999999993,
          "end_s": 24387.799999999992,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 24387.799999999992,
          "end_s": 24507.799999999992,
          "volume_m3": 7.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 24507.799999999992,
          "end_s": 24694.39999999999,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24694.39999999999,
          "end_s": 24742.39999999999,
          "event_id": "З-132",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 24742.39999999999,
          "end_s": 24928.99999999999,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 24928.99999999999,
          "end_s": 25048.99999999999,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25048.99999999999,
          "end_s": 25235.599999999988,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25235.599999999988,
          "end_s": 25283.599999999988,
          "event_id": "З-134",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25283.599999999988,
          "end_s": 25470.199999999986,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 25470.199999999986,
          "end_s": 25590.199999999986,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25590.199999999986,
          "end_s": 25776.799999999985,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25776.799999999985,
          "end_s": 25824.799999999985,
          "event_id": "З-136",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25824.799999999985,
          "end_s": 26011.399999999983,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 26011.399999999983,
          "end_s": 26131.399999999983,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26131.399999999983,
          "end_s": 26317.99999999998,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 26317.99999999998,
          "end_s": 26365.99999999998,
          "event_id": "З-138",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26365.99999999998,
          "end_s": 26552.59999999998,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 26552.59999999998,
          "end_s": 26672.59999999998,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26672.59999999998,
          "end_s": 26859.19999999998,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 26859.19999999998,
          "end_s": 26907.19999999998,
          "event_id": "З-140",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26907.19999999998,
          "end_s": 27093.799999999977,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 27093.799999999977,
          "end_s": 27213.799999999977,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27213.799999999977,
          "end_s": 27400.399999999976,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27400.399999999976,
          "end_s": 27448.399999999976,
          "event_id": "З-142",
          "windrow_id": "В-I1-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27448.399999999976,
          "end_s": 27634.999999999975,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 27634.999999999975,
          "end_s": 27754.999999999975,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27754.999999999975,
          "end_s": 27941.599999999973,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27941.599999999973,
          "end_s": 27979.999999999975,
          "event_id": "З-144",
          "windrow_id": "В-I1-0",
          "volume_m3": 9.599999999999994,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27979.999999999975,
          "end_s": 28166.599999999973,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 28166.599999999973,
          "end_s": 28286.599999999973,
          "volume_m3": 9.599999999999994,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28286.599999999973,
          "end_s": 28439.599999999973,
          "from_node": 11,
          "to_node": 7,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 28439.599999999973,
          "end_s": 28518.399999999998,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 28518.399999999998,
          "end_s": 28566.399999999998,
          "event_id": "З-146",
          "windrow_id": "В-I2-0",
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28566.399999999998,
          "end_s": 28719.399999999998,
          "from_node": 7,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 28719.399999999998,
          "end_s": 28839.399999999998,
          "volume_m3": 12.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        }
      ]
    },
    {
      "id": "Самосвал-02",
      "class": "truck",
      "timeline": [
        {
          "kind": "travel",
          "start_s": 0.0,
          "end_s": 22.799999999999997,
          "from_node": 0,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 22.799999999999997,
          "end_s": 139.2,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 139.2,
          "end_s": 219.2,
          "event_id": "З-002",
          "windrow_id": "В-A1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 219.2,
          "end_s": 305.0,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 305.0,
          "end_s": 425.0,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 425.0,
          "end_s": 510.79999999999995,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 510.79999999999995,
          "end_s": 590.8,
          "event_id": "З-004",
          "windrow_id": "В-A1-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 590.8,
          "end_s": 676.5999999999999,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 676.5999999999999,
          "end_s": 796.5999999999999,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 796.5999999999999,
          "end_s": 882.3999999999999,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 882.3999999999999,
          "end_s": 891.1999999999998,
          "event_id": "З-006",
          "windrow_id": "В-A1-2",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 891.1999999999998,
          "end_s": 976.9999999999998,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 976.9999999999998,
          "end_s": 1096.9999999999998,
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1096.9999999999998,
          "end_s": 1164.1999999999998,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1164.1999999999998,
          "end_s": 1227.7999999999997,
          "event_id": "З-008",
          "windrow_id": "В-B1-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1227.7999999999997,
          "end_s": 1264.9999999999998,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 1264.9999999999998,
          "end_s": 1384.9999999999998,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1384.9999999999998,
          "end_s": 1493.5999999999997,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1493.5999999999997,
          "end_s": 1573.5999999999997,
          "event_id": "З-010",
          "windrow_id": "В-A2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1573.5999999999997,
          "end_s": 1682.1999999999996,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 1682.1999999999996,
          "end_s": 1802.1999999999996,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 1802.1999999999996,
          "end_s": 1902.9999999999995,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 1902.9999999999995,
          "end_s": 1939.9999999999995,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 1939.9999999999995,
          "end_s": 2019.9999999999995,
          "event_id": "З-012",
          "windrow_id": "В-D1-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2019.9999999999995,
          "end_s": 2120.7999999999997,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 2120.7999999999997,
          "end_s": 2240.7999999999997,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2240.7999999999997,
          "end_s": 2341.6,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2341.6,
          "end_s": 2415.2,
          "event_id": "З-014",
          "windrow_id": "В-D1-2",
          "volume_m3": 18.4,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2415.2,
          "end_s": 2516.0,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 2516.0,
          "end_s": 2636.0,
          "volume_m3": 18.4,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2636.0,
          "end_s": 2721.8,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 2721.8,
          "end_s": 2801.8,
          "event_id": "З-016",
          "windrow_id": "В-A1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 2801.8,
          "end_s": 2887.6000000000004,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 2887.6000000000004,
          "end_s": 3007.6000000000004,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3007.6000000000004,
          "end_s": 3074.8,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3074.8,
          "end_s": 3154.8,
          "event_id": "З-018",
          "windrow_id": "В-D2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3154.8,
          "end_s": 3192.0,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 3192.0,
          "end_s": 3312.0,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3312.0,
          "end_s": 3379.2,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3379.2,
          "end_s": 3452.7999999999997,
          "event_id": "З-020",
          "windrow_id": "В-D2-1",
          "volume_m3": 18.4,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3452.7999999999997,
          "end_s": 3489.9999999999995,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 3489.9999999999995,
          "end_s": 3609.9999999999995,
          "volume_m3": 18.4,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3609.9999999999995,
          "end_s": 3677.1999999999994,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3677.1999999999994,
          "end_s": 3740.7999999999993,
          "event_id": "З-022",
          "windrow_id": "В-B1-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3740.7999999999993,
          "end_s": 3777.999999999999,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 3777.999999999999,
          "end_s": 3897.999999999999,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 3897.999999999999,
          "end_s": 3998.7999999999993,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 3998.7999999999993,
          "end_s": 4078.7999999999993,
          "event_id": "З-024",
          "windrow_id": "В-D1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4078.7999999999993,
          "end_s": 4179.599999999999,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 4179.599999999999,
          "end_s": 4299.599999999999,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4299.599999999999,
          "end_s": 4400.4,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4400.4,
          "end_s": 4426.0,
          "event_id": "З-026",
          "windrow_id": "В-D1-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4426.0,
          "end_s": 4526.8,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 4526.8,
          "end_s": 4646.8,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4646.8,
          "end_s": 4747.6,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 4747.6,
          "end_s": 4827.6,
          "event_id": "З-028",
          "windrow_id": "В-D1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 4827.6,
          "end_s": 4928.400000000001,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 4928.400000000001,
          "end_s": 5048.400000000001,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5048.400000000001,
          "end_s": 5149.200000000001,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5149.200000000001,
          "end_s": 5174.800000000001,
          "event_id": "З-030",
          "windrow_id": "В-D1-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5174.800000000001,
          "end_s": 5275.600000000001,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5275.600000000001,
          "end_s": 5395.600000000001,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5395.600000000001,
          "end_s": 5462.800000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5462.800000000001,
          "end_s": 5542.800000000001,
          "event_id": "З-032",
          "windrow_id": "В-D2-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5542.800000000001,
          "end_s": 5580.000000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5580.000000000001,
          "end_s": 5700.000000000001,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5700.000000000001,
          "end_s": 5767.200000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 5767.200000000001,
          "end_s": 5792.800000000001,
          "event_id": "З-034",
          "windrow_id": "В-D2-2",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5792.800000000001,
          "end_s": 5830.000000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 5830.000000000001,
          "end_s": 5950.000000000001,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 5950.000000000001,
          "end_s": 6017.200000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6017.200000000001,
          "end_s": 6097.200000000001,
          "event_id": "З-036",
          "windrow_id": "В-D2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6097.200000000001,
          "end_s": 6134.400000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 6134.400000000001,
          "end_s": 6254.400000000001,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6254.400000000001,
          "end_s": 6321.6,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6321.6,
          "end_s": 6347.200000000001,
          "event_id": "З-038",
          "windrow_id": "В-D2-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6347.200000000001,
          "end_s": 6384.400000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 6384.400000000001,
          "end_s": 6504.400000000001,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6504.400000000001,
          "end_s": 6590.200000000001,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6590.200000000001,
          "end_s": 6653.800000000001,
          "event_id": "З-040",
          "windrow_id": "В-B2-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6653.800000000001,
          "end_s": 6739.600000000001,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 6739.600000000001,
          "end_s": 6859.600000000001,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6859.600000000001,
          "end_s": 6926.800000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 6926.800000000001,
          "end_s": 6990.4000000000015,
          "event_id": "З-042",
          "windrow_id": "В-B1-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 6990.4000000000015,
          "end_s": 7027.600000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 7027.600000000001,
          "end_s": 7147.600000000001,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7147.600000000001,
          "end_s": 7233.4000000000015,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7233.4000000000015,
          "end_s": 7297.000000000002,
          "event_id": "З-044",
          "windrow_id": "В-B2-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7297.000000000002,
          "end_s": 7382.800000000002,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 7382.800000000002,
          "end_s": 7502.800000000002,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7502.800000000002,
          "end_s": 7588.600000000002,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7588.600000000002,
          "end_s": 7652.200000000003,
          "event_id": "З-046",
          "windrow_id": "В-B2-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7652.200000000003,
          "end_s": 7738.000000000003,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 7738.000000000003,
          "end_s": 7858.000000000003,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 7858.000000000003,
          "end_s": 7966.600000000003,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 7966.600000000003,
          "end_s": 8046.600000000003,
          "event_id": "З-048",
          "windrow_id": "В-A2-2",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8046.600000000003,
          "end_s": 8155.2000000000035,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 8155.2000000000035,
          "end_s": 8275.200000000004,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8275.200000000004,
          "end_s": 8383.800000000005,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8383.800000000005,
          "end_s": 8463.800000000005,
          "event_id": "З-050",
          "windrow_id": "В-A2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8463.800000000005,
          "end_s": 8572.400000000005,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 8572.400000000005,
          "end_s": 8692.400000000005,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8692.400000000005,
          "end_s": 8801.000000000005,
          "from_node": 11,
          "to_node": 0,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.6,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 8801.000000000005,
          "end_s": 8809.800000000005,
          "event_id": "З-052",
          "windrow_id": "В-A2-1",
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 8809.800000000005,
          "end_s": 8918.400000000005,
          "from_node": 0,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 8918.400000000005,
          "end_s": 9038.400000000005,
          "volume_m3": 2.200000000000003,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9038.400000000005,
          "end_s": 9057.000000000005,
          "from_node": 11,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9057.000000000005,
          "end_s": 9120.600000000006,
          "event_id": "З-054",
          "windrow_id": "В-C1-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9120.600000000006,
          "end_s": 9139.200000000006,
          "from_node": 3,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9139.200000000006,
          "end_s": 9259.200000000006,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9259.200000000006,
          "end_s": 9277.800000000007,
          "from_node": 11,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9277.800000000007,
          "end_s": 9341.400000000007,
          "event_id": "З-056",
          "windrow_id": "В-C1-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9341.400000000007,
          "end_s": 9360.000000000007,
          "from_node": 3,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9360.000000000007,
          "end_s": 9480.000000000007,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9480.000000000007,
          "end_s": 9547.200000000008,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9547.200000000008,
          "end_s": 9610.800000000008,
          "event_id": "З-058",
          "windrow_id": "В-C2-1",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9610.800000000008,
          "end_s": 9648.00000000001,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9648.00000000001,
          "end_s": 9768.00000000001,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9768.00000000001,
          "end_s": 9835.20000000001,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 9835.20000000001,
          "end_s": 9898.80000000001,
          "event_id": "З-060",
          "windrow_id": "В-C2-2",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 9898.80000000001,
          "end_s": 9936.000000000011,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 9936.000000000011,
          "end_s": 10056.000000000011,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10056.000000000011,
          "end_s": 10074.600000000011,
          "from_node": 11,
          "to_node": 3,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10074.600000000011,
          "end_s": 10138.200000000012,
          "event_id": "З-062",
          "windrow_id": "В-C1-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10138.200000000012,
          "end_s": 10156.800000000012,
          "from_node": 3,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 10156.800000000012,
          "end_s": 10276.800000000012,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10276.800000000012,
          "end_s": 10344.000000000013,
          "from_node": 11,
          "to_node": 2,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10344.000000000013,
          "end_s": 10407.600000000013,
          "event_id": "З-064",
          "windrow_id": "В-C2-0",
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10407.600000000013,
          "end_s": 10444.800000000014,
          "from_node": 2,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 10444.800000000014,
          "end_s": 10564.800000000014,
          "volume_m3": 15.899999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10564.800000000014,
          "end_s": 10684.200000000013,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 10684.200000000013,
          "end_s": 10764.200000000013,
          "event_id": "З-066",
          "windrow_id": "В-G1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 10764.200000000013,
          "end_s": 10883.600000000013,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 10883.600000000013,
          "end_s": 11003.600000000013,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11003.600000000013,
          "end_s": 11123.000000000013,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11123.000000000013,
          "end_s": 11148.600000000013,
          "event_id": "З-068",
          "windrow_id": "В-G1-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11148.600000000013,
          "end_s": 11268.000000000013,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 11268.000000000013,
          "end_s": 11388.000000000013,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11388.000000000013,
          "end_s": 11507.400000000012,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11507.400000000012,
          "end_s": 11587.400000000012,
          "event_id": "З-070",
          "windrow_id": "В-G1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11587.400000000012,
          "end_s": 11706.800000000012,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 11706.800000000012,
          "end_s": 11826.800000000012,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11826.800000000012,
          "end_s": 11946.200000000012,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 11946.200000000012,
          "end_s": 11971.800000000012,
          "event_id": "З-072",
          "windrow_id": "В-G1-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 11971.800000000012,
          "end_s": 12091.200000000012,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 12091.200000000012,
          "end_s": 12211.200000000012,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12211.200000000012,
          "end_s": 12345.600000000011,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12345.600000000011,
          "end_s": 12425.600000000011,
          "event_id": "З-074",
          "windrow_id": "В-F1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12425.600000000011,
          "end_s": 12560.000000000011,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 12560.000000000011,
          "end_s": 12680.000000000011,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12680.000000000011,
          "end_s": 12814.40000000001,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 12814.40000000001,
          "end_s": 12840.000000000011,
          "event_id": "З-076",
          "windrow_id": "В-F1-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 12840.000000000011,
          "end_s": 12974.40000000001,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 12974.40000000001,
          "end_s": 13094.40000000001,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13094.40000000001,
          "end_s": 13228.80000000001,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13228.80000000001,
          "end_s": 13308.80000000001,
          "event_id": "З-078",
          "windrow_id": "В-F1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13308.80000000001,
          "end_s": 13443.20000000001,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 13443.20000000001,
          "end_s": 13563.20000000001,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13563.20000000001,
          "end_s": 13697.60000000001,
          "from_node": 11,
          "to_node": 6,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 13697.60000000001,
          "end_s": 13723.20000000001,
          "event_id": "З-080",
          "windrow_id": "В-F1-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13723.20000000001,
          "end_s": 13857.60000000001,
          "from_node": 6,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 13857.60000000001,
          "end_s": 13977.60000000001,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 13977.60000000001,
          "end_s": 14078.400000000009,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14078.400000000009,
          "end_s": 14158.400000000009,
          "event_id": "З-082",
          "windrow_id": "В-F2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14158.400000000009,
          "end_s": 14259.200000000008,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 14259.200000000008,
          "end_s": 14379.200000000008,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14379.200000000008,
          "end_s": 14480.000000000007,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14480.000000000007,
          "end_s": 14505.600000000008,
          "event_id": "З-084",
          "windrow_id": "В-F2-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14505.600000000008,
          "end_s": 14606.400000000007,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 14606.400000000007,
          "end_s": 14726.400000000007,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14726.400000000007,
          "end_s": 14827.200000000006,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 14827.200000000006,
          "end_s": 14907.200000000006,
          "event_id": "З-086",
          "windrow_id": "В-F2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 14907.200000000006,
          "end_s": 15008.000000000005,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 15008.000000000005,
          "end_s": 15128.000000000005,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15128.000000000005,
          "end_s": 15228.800000000005,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15228.800000000005,
          "end_s": 15254.400000000005,
          "event_id": "З-088",
          "windrow_id": "В-F2-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15254.400000000005,
          "end_s": 15355.200000000004,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 15355.200000000004,
          "end_s": 15475.200000000004,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15475.200000000004,
          "end_s": 15594.600000000004,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 15594.600000000004,
          "end_s": 15674.600000000004,
          "event_id": "З-090",
          "windrow_id": "В-E2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15674.600000000004,
          "end_s": 15794.000000000004,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 15794.000000000004,
          "end_s": 15914.000000000004,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 15914.000000000004,
          "end_s": 16033.400000000003,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16033.400000000003,
          "end_s": 16113.400000000003,
          "event_id": "З-092",
          "windrow_id": "В-E2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16113.400000000003,
          "end_s": 16232.800000000003,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 16232.800000000003,
          "end_s": 16352.800000000003,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16352.800000000003,
          "end_s": 16472.200000000004,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16472.200000000004,
          "end_s": 16504.200000000004,
          "event_id": "З-094",
          "windrow_id": "В-E2-0",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16504.200000000004,
          "end_s": 16623.600000000006,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 16623.600000000006,
          "end_s": 16743.600000000006,
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16743.600000000006,
          "end_s": 16829.400000000005,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 16829.400000000005,
          "end_s": 16909.400000000005,
          "event_id": "З-096",
          "windrow_id": "В-G2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 16909.400000000005,
          "end_s": 16995.200000000004,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 16995.200000000004,
          "end_s": 17115.200000000004,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17115.200000000004,
          "end_s": 17201.000000000004,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17201.000000000004,
          "end_s": 17226.600000000002,
          "event_id": "З-098",
          "windrow_id": "В-G2-1",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17226.600000000002,
          "end_s": 17312.4,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 17312.4,
          "end_s": 17432.4,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17432.4,
          "end_s": 17551.800000000003,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17551.800000000003,
          "end_s": 17631.800000000003,
          "event_id": "З-100",
          "windrow_id": "В-E2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17631.800000000003,
          "end_s": 17751.200000000004,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 17751.200000000004,
          "end_s": 17871.200000000004,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 17871.200000000004,
          "end_s": 17990.600000000006,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 17990.600000000006,
          "end_s": 18070.600000000006,
          "event_id": "З-102",
          "windrow_id": "В-E2-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18070.600000000006,
          "end_s": 18190.000000000007,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 18190.000000000007,
          "end_s": 18310.000000000007,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18310.000000000007,
          "end_s": 18429.40000000001,
          "from_node": 11,
          "to_node": 4,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ],
              [
                158.605,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18429.40000000001,
          "end_s": 18461.40000000001,
          "event_id": "З-104",
          "windrow_id": "В-E2-1",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18461.40000000001,
          "end_s": 18580.80000000001,
          "from_node": 4,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.005
              ],
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 18580.80000000001,
          "end_s": 18700.80000000001,
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18700.80000000001,
          "end_s": 18786.60000000001,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 18786.60000000001,
          "end_s": 18866.60000000001,
          "event_id": "З-106",
          "windrow_id": "В-G2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 18866.60000000001,
          "end_s": 18952.40000000001,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 18952.40000000001,
          "end_s": 19072.40000000001,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19072.40000000001,
          "end_s": 19158.200000000008,
          "from_node": 11,
          "to_node": 1,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.605,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19158.200000000008,
          "end_s": 19183.800000000007,
          "event_id": "З-108",
          "windrow_id": "В-G2-0",
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19183.800000000007,
          "end_s": 19269.600000000006,
          "from_node": 1,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 19269.600000000006,
          "end_s": 19389.600000000006,
          "volume_m3": 6.399999999999999,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19389.600000000006,
          "end_s": 19490.400000000005,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19490.400000000005,
          "end_s": 19570.400000000005,
          "event_id": "З-110",
          "windrow_id": "В-E1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19570.400000000005,
          "end_s": 19671.200000000004,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 19671.200000000004,
          "end_s": 19791.200000000004,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19791.200000000004,
          "end_s": 19892.000000000004,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 19892.000000000004,
          "end_s": 19972.000000000004,
          "event_id": "З-112",
          "windrow_id": "В-E1-1",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 19972.000000000004,
          "end_s": 20072.800000000003,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 20072.800000000003,
          "end_s": 20192.800000000003,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20192.800000000003,
          "end_s": 20293.600000000002,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20293.600000000002,
          "end_s": 20325.600000000002,
          "event_id": "З-114",
          "windrow_id": "В-E1-1",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20325.600000000002,
          "end_s": 20426.4,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 20426.4,
          "end_s": 20546.4,
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20546.4,
          "end_s": 20647.2,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 20647.2,
          "end_s": 20727.2,
          "event_id": "З-116",
          "windrow_id": "В-E1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20727.2,
          "end_s": 20828.0,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 20828.0,
          "end_s": 20948.0,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 20948.0,
          "end_s": 21048.8,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21048.8,
          "end_s": 21128.8,
          "event_id": "З-118",
          "windrow_id": "В-E1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21128.8,
          "end_s": 21229.6,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 21229.6,
          "end_s": 21349.6,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21349.6,
          "end_s": 21450.399999999998,
          "from_node": 11,
          "to_node": 5,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21450.399999999998,
          "end_s": 21482.399999999998,
          "event_id": "З-120",
          "windrow_id": "В-E1-0",
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21482.399999999998,
          "end_s": 21583.199999999997,
          "from_node": 5,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 21583.199999999997,
          "end_s": 21703.199999999997,
          "volume_m3": 8.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21703.199999999997,
          "end_s": 21871.199999999997,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 21871.199999999997,
          "end_s": 21951.199999999997,
          "event_id": "З-122",
          "windrow_id": "В-L1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 21951.199999999997,
          "end_s": 22119.199999999997,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 22119.199999999997,
          "end_s": 22239.199999999997,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22239.199999999997,
          "end_s": 22407.199999999997,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22407.199999999997,
          "end_s": 22487.199999999997,
          "event_id": "З-124",
          "windrow_id": "В-L1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22487.199999999997,
          "end_s": 22655.199999999997,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 22655.199999999997,
          "end_s": 22775.199999999997,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 22775.199999999997,
          "end_s": 22943.199999999997,
          "from_node": 11,
          "to_node": 10,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 22943.199999999997,
          "end_s": 23023.199999999997,
          "event_id": "З-126",
          "windrow_id": "В-L1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.615,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23023.199999999997,
          "end_s": 23191.199999999997,
          "from_node": 10,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 23191.199999999997,
          "end_s": 23311.199999999997,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23311.199999999997,
          "end_s": 23497.799999999996,
          "from_node": 11,
          "to_node": 9,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 23497.799999999996,
          "end_s": 23577.799999999996,
          "event_id": "З-128",
          "windrow_id": "В-K2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.61,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23577.799999999996,
          "end_s": 23764.399999999994,
          "from_node": 9,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 23764.399999999994,
          "end_s": 23884.399999999994,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 23884.399999999994,
          "end_s": 24089.599999999995,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24089.599999999995,
          "end_s": 24169.599999999995,
          "event_id": "З-130",
          "windrow_id": "В-J2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 24169.599999999995,
          "end_s": 24374.799999999996,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 24374.799999999996,
          "end_s": 24494.799999999996,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 24494.799999999996,
          "end_s": 24699.999999999996,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "wait",
          "start_s": 24699.999999999996,
          "end_s": 24742.39999999999,
          "reason": "loader_busy",
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 24742.39999999999,
          "end_s": 24822.39999999999,
          "event_id": "З-133",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 24822.39999999999,
          "end_s": 25027.59999999999,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 25027.59999999999,
          "end_s": 25147.59999999999,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25147.59999999999,
          "end_s": 25352.799999999992,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25352.799999999992,
          "end_s": 25432.799999999992,
          "event_id": "З-135",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25432.799999999992,
          "end_s": 25637.999999999993,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 25637.999999999993,
          "end_s": 25757.999999999993,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 25757.999999999993,
          "end_s": 25963.199999999993,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 25963.199999999993,
          "end_s": 26043.199999999993,
          "event_id": "З-137",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26043.199999999993,
          "end_s": 26248.399999999994,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 26248.399999999994,
          "end_s": 26368.399999999994,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26368.399999999994,
          "end_s": 26573.599999999995,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 26573.599999999995,
          "end_s": 26653.599999999995,
          "event_id": "З-139",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26653.599999999995,
          "end_s": 26858.799999999996,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 26858.799999999996,
          "end_s": 26978.799999999996,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 26978.799999999996,
          "end_s": 27183.999999999996,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27183.999999999996,
          "end_s": 27263.999999999996,
          "event_id": "З-141",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27263.999999999996,
          "end_s": 27469.199999999997,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 27469.199999999997,
          "end_s": 27589.199999999997,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27589.199999999997,
          "end_s": 27794.399999999998,
          "from_node": 11,
          "to_node": 8,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 27794.399999999998,
          "end_s": 27874.399999999998,
          "event_id": "З-143",
          "windrow_id": "В-I1-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.605,
              53.01
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 27874.399999999998,
          "end_s": 28079.6,
          "from_node": 8,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 28079.6,
          "end_s": 28199.6,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28199.6,
          "end_s": 28438.399999999998,
          "from_node": 11,
          "to_node": 7,
          "purpose": "to_windrow",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.62,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.61,
                53.0
              ],
              [
                158.61,
                53.005
              ],
              [
                158.615,
                53.005
              ],
              [
                158.615,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.605,
                53.01
              ],
              [
                158.6,
                53.005
              ]
            ]
          }
        },
        {
          "kind": "load",
          "start_s": 28438.399999999998,
          "end_s": 28518.399999999998,
          "event_id": "З-145",
          "windrow_id": "В-I2-0",
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.6,
              53.005
            ]
          }
        },
        {
          "kind": "travel",
          "start_s": 28518.399999999998,
          "end_s": 28757.199999999997,
          "from_node": 7,
          "to_node": 11,
          "purpose": "to_dump",
          "geometry": {
            "type": "LineString",
            "coordinates": [
              [
                158.6,
                53.005
              ],
              [
                158.605,
                53.01
              ],
              [
                158.61,
                53.01
              ],
              [
                158.615,
                53.01
              ],
              [
                158.615,
                53.005
              ],
              [
                158.61,
                53.005
              ],
              [
                158.61,
                53.0
              ],
              [
                158.615,
                53.0
              ],
              [
                158.62,
                53.0
              ]
            ]
          }
        },
        {
          "kind": "dump",
          "start_s": 28757.199999999997,
          "end_s": 28877.199999999997,
          "volume_m3": 20.0,
          "geometry": {
            "type": "Point",
            "coordinates": [
              158.62,
              53.0
            ]
          }
        }
      ]
    }
  ],
  "metrics": {
    "objective_weights": {
      "w_latency": 1.0,
      "w_deadhead": 1.0,
      "w_wait": 0.5,
      "w_overtime": 1000.0,
      "w_makespan": 0.0
    },
    "plows": {
      "П-01": {
        "latency": 96090285.12,
        "deadhead_s": 366.6,
        "wait_s": 0.0,
        "return_s": 5427.432,
        "overtime_s": 0.0,
        "tasks": 38
      },
      "П-02": {
        "latency": 74006628.0,
        "deadhead_s": 463.8,
        "wait_s": 0.0,
        "return_s": 5493.12,
        "overtime_s": 0.0,
        "tasks": 26
      }
    },
    "total": {
      "windrow_volume_m3": 3264.0,
      "loaded_m3": 1971.8,
      "leftover_m3": 1292.2,
      "loads": 146,
      "windrows": 64,
      "unreachable": 2,
      "makespan_s": 28955.2
    }
  }
}
;
