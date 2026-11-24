# data/ — карты, сценарии и примеры

Здесь только **входные данные** и небольшие эталонные примеры. Код ничего не
должен писать сюда, кроме явных утилит (`make_input.py`, `xlsx_io.py export`).

```text
data/
├── maps/
│   ├── graph_city_data.js     городской граф, 52 МБ, window.GRAPH_DATA={...};
│   ├── signals_osm.js         точки светофоров OSM
│   └── signals_ksodd.js       адресный перечень КСОДД (без координат)
└── examples/
    ├── input.json             синтетический вход планировщика
    ├── demo_input.xlsx        тот же вход в Excel
    ├── city_map_scenario_smoke.json  сценарий city-адаптера
    ├── gps_minimal.csv        минимальный GPS
    ├── trackers_minimal.csv   привязка трекер -> машина
    └── snapshot_minimal.json  пример снимка плана
```

## 0. Источники карты: происхождение, лицензия, владелец

Инвентаризация `MAP-01`. Таблица отвечает на четыре вопроса: откуда файл, в
каком формате, под какой лицензией и кто отвечает за обновление.

| Файл | Источник | Формат | Лицензия / атрибуция | Владелец и обновление |
|---|---|---|---|---|
| `maps/graph_city_data.js` | выгрузка OSM `mapdata/data/osm_petropavlovsk.json` (проект `Derek986-dot/Kamchatka`), снимок OSM на `2026-05-31T22:37:44Z`; генерация `2026-11-23T00:38:56Z` | JS-обёртка `window.GRAPH_DATA={...}`, JSON внутри | Данные © участники OpenStreetMap, лицензия **ODbL 1.0**; при публикации нужна атрибуция «© OpenStreetMap contributors» | Map engineer; пересборка скриптом `mapdata`, не редактировать вручную |
| `maps/signals_osm.js` | точки светофоров из той же OSM-выгрузки | JS-массив `window.OSM_SIGNALS_DATA=[...]` | ODbL 1.0, © OpenStreetMap contributors | Map engineer; обновляется вместе с графом |
| `maps/signals_ksodd.js` | адресный перечень светофоров из муниципального документа КСОДД (стр. 42–44, `ksodd.pdf`) | JS-массив `window.KSODD_SIGNALS=[...]`, **без координат** | Внутренний документ заказчика/администрации; публикация — по согласованию | Product/Lead + Map engineer; координаты добавляются вручную по OSM |

Ключевые параметры графа (из `meta`):

| Параметр | Значение |
|---|---|
| `crs` | `WGS84` |
| `bbox` | `[158.4530159, 52.8895223, 158.8332213, 53.1771271]` |
| `filter` | drivable-классы OSM; parking aisles и driveways исключены |
| `scope` | дороги Петропавловска-Камчатского, крупнейшая связная компонента; Вилючинск/Рыбачий исключены |
| `slope_pct` | OSM `incline`, иначе локальный градиент DEM Copernicus GLO-90 (90 м) |
| Объём | 39 023 узла / 81 510 направленных дуг, ~50 МБ |

Чего в репозитории нет и что нужно уточнить перед публикацией:

- отдельного файла `LICENSE` для данных — сейчас лицензия зафиксирована только
  этой таблицей (ODbL для OSM-части);
- координат для `signals_ksodd.js` — известны только адреса;
- исходного скрипта генерации графа внутри репо (он живёт в `mapdata/`).

Новый участник по этой таблице должен уметь ответить: граф — производная OSM
(ODbL), светофоры OSM — тоже OSM, перечень КСОДД — внутренний документ, точка
входа обновления — Map engineer.

## 1. Карты (`data/maps/`)

### `graph_city_data.js`

Формат: JS-обёртка, внутри JSON:

```js
window.GRAPH_DATA={...};
```

`backend/city_map.py` срезает префикс текстово и парсит JSON. JS не исполняется.

Схема: **`city-graph/1`**. Её проверяет чистая функция
`validate_city_graph(graph) -> list[str]` (в `backend/city_map.py` и
`backend/shiftplan/shiftplan/city_map.py`): она возвращает адресные ошибки
(«ребро `E42`: u=999 отсутствует в nodes», «geometry должна быть полилинией
минимум из 2 точек») и не бросает трейсбеков. `load_city_graph` вызывает её до
сборки входа; рёбра с `length_m <= 0` отбрасываются заранее и попадают в
`meta.dropped_zero_length` (диагностика адаптера).

```json
{
  "meta": {
    "name": "string",
    "source": "string",
    "osm_timestamp": "string",
    "bbox": [minlon, minlat, maxlon, maxlat],
    "crs": "WGS84",
    "filter": "string"
  },
  "nodes": [
    {"id": "string", "lon": 158.6, "lat": 53.0, "zone": 1, "kind": "traffic_signals"}
  ],
  "edges": [
    {
      "id": "string", "u": "string", "v": "string", "way_id": "string",
      "oneway": true, "lanes": 2, "lanes_dir": 1, "lanes_source": "osm",
      "width_m": 9.0, "length_m": 380.0, "slope_pct": 0.0, "priority": 1,
      "geometry": [[158.6, 53.0], [158.601, 53.0]]
    }
  ]
}
```

| Поле | Тип | Обязательно | Смысл |
|---|---|---|---|
| `nodes[].id` | string | да | OSM id; в `input.json` станет `int` |
| `nodes[].lon/lat` | number | да | WGS84 |
| `edges[].id` | string | да | id направленной дуги |
| `edges[].u/v` | string | да | from/to node id |
| `edges[].oneway` | boolean | нет | односторонняя |
| `edges[].lanes` | integer | нет | всего полос |
| `edges[].lanes_dir` | integer | нет | полос в направлении; `0/null` — общая |
| `edges[].width_m` | number | да | полная ширина, м |
| `edges[].length_m` | number | да | длина, м; `<=0` отбрасывается |
| `edges[].slope_pct` | number | нет | уклон, % |
| `edges[].priority` | integer | нет | 1/2/3, по умолчанию 3 |
| `edges[].geometry` | array<[number,number]> | нет | полилиния WGS84, минимум 2 точки; `[]`/1 точка — ошибка схемы |

Фактический объём: **39 023 узла / 81 510 дуг** в файле; 2 дуги с
`length_m <= 0` отбрасываются при загрузке, в расчёт идёт 81 508. Файл большой;
не редактировать вручную. Источник — проект road_graph_project / OSM-выгрузка.

### `signals_osm.js`

```js
window.OSM_SIGNALS_DATA=[{"id":305384594,"lon":158.5047,"lat":53.1247,
  "name":null,"direction":null,"source":"OSM"}];
```

### `signals_ksodd.js`

```js
window.KSODD_SIGNALS=[{"id":1,"address":"...","cycle_s":null,"phases":null,
  "note":"...","source":"ksodd.pdf p42"}];
```

Координат нет; такие записи попадают в диагностику `signals.unmatched` с
причиной «нет координат (КСОДД — только адрес)», а не теряются молча.

### Светофоры в расчёте (MAP-08)

`backend/city_map.py ... --signals data/maps/signals_osm.js` (или
`shiftplan.city_map`) читает JS-массив, привязывает каждую точку к ближайшему
узлу графа в радиусе **25 м** и добавляет запись в `traffic_lights`:

```json
{"node": 123, "cycle_s": 0.0, "avg_delay_s": 20.0}
```

Задержка: `avg_delay_s` точки, иначе `cycle_s / 2`, иначе **20 с** по
умолчанию. Несколько сигналов на одном узле схлопываются (`signals.duplicates`),
явные светофоры сценария имеют приоритет. Диагностика адаптера:
`signals.matched`, `signals.duplicates`, `signals.unmatched[]`.
`Router` добавляет `avg_delay_s` при въезде в узел, поэтому маршрут со
светофором дольше, чем без него.

## 2. `examples/input.json` — вход планировщика

Схема (подробно — `docs/legacy/CONTRACT.md` §1):

```json
{
  "meta": {
    "name": "string",
    "comment": "string",
    "zone": "string",
    "tz": "string",
    "scale_start_utc": "2026-11-23T00:00:00+12:00",
    "priority_weights": {"1": 10.0, "2": 3.0, "3": 1.0},
    "clearance_m": 0.5,
    "calibration_profile": {"status": "approved", "groups": {}}
  },
  "nodes": [{"id": 0, "lon": 158.6, "lat": 53.0}],
  "edges": [{
    "id": "A1", "from_node": 0, "to_node": 1,
    "length_m": 380.0, "lanes": 2, "width_m": 9.0,
    "snow_cm": 3.0, "slope_pct": 0.0, "priority": 1,
    "required": true, "geometry": [[158.6, 53.0], [158.605, 53.0]]
  }],
  "traffic_lights": [{"node": 2, "cycle_s": 90.0, "avg_delay_s": 30.0}],
  "load_points": [{"node": 0, "name": "База"}],
  "dump": {
    "node": 11, "name": "Снежный полигон", "unload_s": 120.0,
    "polygon": [[158.619, 53.0005], [158.621, 53.0005]]
  },
  "vehicles": {
    "plows": [{
      "id": "П-01", "blade_width_m": 3.0, "width_m": 2.6,
      "v_work_kmh": 15.0, "v_empty_kmh": 60.0, "snow_ref_cm": 4.0,
      "start_node": 0, "end_node": 0,
      "shift_start_s": 0.0, "shift_end_s": 28800.0
    }],
    "loaders": [{
      "id": "Погрузчик-01", "width_m": 2.5, "v_empty_kmh": 30.0,
      "bucket_m3": 4.0, "cycle_s": 16.0, "base_node": 0,
      "shift_start_s": 0.0, "shift_end_s": 28800.0
    }],
    "trucks": [{
      "id": "Самосвал-01", "capacity_m3": 12.0, "width_m": 2.5,
      "v_empty_kmh": 60.0, "start_node": 0,
      "shift_start_s": 0.0, "shift_end_s": 28800.0
    }]
  }
}
```

| Секция | Тип | Обязательно | Примечание |
|---|---|---|---|
| `meta` | object | да | `priority_weights` обязателен |
| `meta.scale_start_utc` | string ISO 8601 | для snapshot | начало шкалы |
| `nodes` | array<object> | да | `id: int`, `lon/lat: number` |
| `edges` | array<object> | да | направленные; `required` по умолчанию `true` |
| `traffic_lights` | array<object> | нет | средняя задержка при въезде |
| `load_points` | array<object> | нет | точки загрузки |
| `dump` | object | да | `node`, `unload_s` |
| `vehicles.plows/loaders/trucks` | arrays | да | пустые допустимы, но план будет пустым |

Единицы: метры, секунды от начала смены, км/ч, см снега, проценты уклона.

### `demo_input.xlsx`

Листы зеркалят JSON:

| Лист | Поля |
|---|---|
| `meta` | `key/value`: name, comment, zone, tz, scale_start_utc, clearance_m, priority_weight_* |
| `nodes` | `id, lon, lat` |
| `edges` | `id, from_node, to_node, length_m, lanes, width_m, snow_cm, slope_pct, priority, required` |
| `traffic_lights` | `node, cycle_s, avg_delay_s` |
| `load_points` | `node, name` |
| `dump` | `key/value`: node, name, unload_s |
| `dump_polygon` | `lon, lat` |
| `plows/loaders/trucks` | заголовки — объединение ключей машин |

Ограничения Excel: `calibration_profile` и `geometry` рёбер не сохраняются
(известный дефект F-07/F-09).

## 3. `examples/city_map_scenario_smoke.json` — сценарий city

```json
{
  "meta": {
    "name": "string", "comment": "string", "clearance_m": 0.5,
    "priority_weights": {"1": 10.0, "2": 3.0, "3": 1.0},
    "snow_cm": 8.0
  },
  "vehicles": {"plows": [], "loaders": [], "trucks": []},
  "dump": {"node": "3606659417", "name": "полигон", "unload_s": 300.0},
  "load_points": [{"node": "3606659417", "name": "база"}],
  "traffic_lights": [],
  "required": {"bbox": [158.646, 53.018, 158.6485, 53.0198]}
}
```

| Поле | Тип | Обязательно |
|---|---|---|
| `meta.priority_weights` | object<string,number> | да |
| `meta.snow_cm` | number | да, если нет `--snow-cm` |
| `vehicles` | как в `input.json` | да |
| `dump.node/unload_s` | string/int, number | да |
| `required.edges` | array<string> | один из двух |
| `required.bbox` | [number,number,number,number] | один из двух |

Узлы сценария — id узлов графа (строки или числа). `required` обязателен:
автоматически «весь город» не обслуживается.

## 4. GPS

### `gps_minimal.csv`

```csv
tracker_id,timestamp,lat,lon,source_point_id,accuracy_m,speed_kmh,heading_deg,ignition,equipment_state
TRK-100,2026-11-23T08:00:00+12:00,53.0000,158.6000,P-1,5.0,12.5,90,on,plowing
```

| Колонка | Тип | Обяз. |
|---|---|---|
| `tracker_id` | string | да |
| `timestamp` | ISO 8601 с UTC-смещением (`+12:00` или `Z`) | да |
| `lat`, `lon` | number | да |
| `source_point_id` | string | нет |
| `accuracy_m`, `speed_kmh`, `heading_deg` | number | нет |
| `ignition`, `equipment_state` | string | нет |

### `trackers_minimal.csv`

```csv
tracker_id,vehicle_id,valid_from_utc,valid_to_utc
TRK-100,П-01,2026-11-22T12:00:00Z,2026-11-23T09:00:00Z
```

Интервал `[valid_from_utc, valid_to_utc)`; пустой `valid_to_utc` — открытый.

## 5. `examples/snapshot_minimal.json` — снимок плана

Схема `shiftplan-snapshot-store/1`:

```json
{
  "store_schema": "shiftplan-snapshot-store/1",
  "zone": "kamchatka-demo",
  "graph": {"version": "hex", "nodes": [], "edges": []},
  "versions": [{
    "plan_version_id": "PV-...",
    "shift_id": "kamchatka-demo/2026-11-23",
    "schema_version": "shiftplan-snapshot/1",
    "graph_version": "hex",
    "planner_version": "shiftplan/1",
    "cost_profile_version": "hex",
    "issued_at_utc": "ISO",
    "effective_from_utc": "ISO",
    "prev_plan_version_id": null,
    "engine": {"name": "hgs", "hgs_build_id": "...", "seed": 1,
               "time_limit_s": 10.0, "time_profile": {}},
    "time": {"scale": {"unit": "s", "origin": "shift_start",
                        "start_s": 0.0, "end_s": 28800.0},
             "scale_start_utc": "ISO", "shift_start_utc": "ISO",
             "shift_end_utc": "ISO", "tz": "Asia/Kamchatka"},
    "vehicles": [{"id": "П-01", "class": "plows"}],
    "unreachable": [],
    "steps": [{"step_id": "П-01/S000", "type": "work", "start_s": 0.0,
               "end_s": 120.0, "edge_ids": ["E1"], "task_id": "Т-E1-0"}],
    "assignments": [{"assignment_id": "ASG-001", "task_ids": [],
                     "step_ids": [], "prev_assignment_id": null}]
  }]
}
```

Полный контракт — `docs/legacy/CONTRACT.md` §7.

## 6. Что идёт на выход

`data/` — источник. Результаты:

| Результат | Куда | Формат |
|---|---|---|
| `plan.json` | `backend/shiftplan/out/` или ответ API | JSON |
| `snapshot.json` | путь, указанный в `--snapshot` | JSON store |
| Excel-экспорт | путь `xlsx_io.py export` | `.xlsx` |
| SQLite аналитики | путь `--db` | SQLite |
| `input.json` из city | путь, указанный в CLI/API | JSON |

## 7. Как добавлять данные

1. Новая карта — файл в `data/maps/` (`.json` или `.js` с `window.GRAPH_DATA=`).
2. Новый сценарий — `data/examples/*.json`; `required` обязателен.
3. Новый вход планировщика — `input.json`; проще сгенерировать
   `python backend/shiftplan/make_input.py` (пишет в `data/examples/input.json`).
4. GPS — CSV по схеме выше; справочник трекеров — отдельный CSV.
5. Не коммитить производные `out/`, `imported.json`, большие выгрузки без
   необходимости.
