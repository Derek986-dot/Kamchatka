# data/: карты, сценарии и примеры

`data/` содержит только входные данные и небольшие эталонные примеры. Код не
пишет сюда, кроме явных утилит (`make_input.py`, `xlsx_io.py export`).

```text
data/
├── maps/
│   ├── graph_city_data.js     городской граф (Git LFS), window.GRAPH_DATA={...}
│   ├── signals_osm.js         светофоры OSM, window.OSM_SIGNALS_DATA=[...]
│   └── signals_ksodd.js       адресный перечень КСОДД, window.KSODD_SIGNALS=[...]
├── examples/
│   ├── input.json             синтетический вход планировщика
│   ├── demo_input.xlsx        тот же вход в Excel
│   ├── city_shift_center.json  реальный пример центра Петропавловска
│   ├── city_shift_center.xlsx  тот же пример в Excel (для импорта в SPA)
│   ├── city_map_scenario_smoke.json  сценарий city-адаптера
│   ├── analytics_truck_detour.json   пример причин для политики рёбер
│   ├── gps_minimal.csv        минимальный GPS
│   ├── trackers_minimal.csv   привязка трекер → машина
│   ├── snapshot_minimal.json  пример снимка плана
│   ├── demo_plan_city.json    регенерируемый демо-план (см. §7)
│   └── demo_gps_city.json     регенерируемый демо-GPS (см. §7)
└── contractors.json           справочник подрядчиков
```

## 1. Источники карты: происхождение, лицензия, владелец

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
| Объём | 39 023 узла / 81 508 направленных дуг, ~50 МБ |

Чего в репозитории нет и что нужно уточнить перед публикацией:

- отдельного файла `LICENSE` для данных — сейчас лицензия зафиксирована только
  этой таблицей (ODbL для OSM-части);
- координат для `signals_ksodd.js` — известны только адреса;
- исходного скрипта генерации графа внутри репо (он живёт в `mapdata/`).

## 2. Городская карта (`maps/graph_city_data.js`)

Формат — JS-обёртка с JSON внутри; JS не исполняется, префикс срезается, остаток
разбирается как JSON:

```js
window.GRAPH_DATA={...};
```

Канонический разбор — `src/shiftplan/domain/city_graph.py`; `src/shiftplan/domain/city_map.py` —
адаптер сценария в `input.json`.

Валидатор графа требует уникальные ID, координаты WGS84, существующие `u/v`,
положительный `length_m`, положительные `lanes`/`width_m` при их наличии,
корректный `oneway` (`bool` или `yes/no`) и минимум две точки в заданной
`geometry`. Две нулевые дуги исходной OSM-выгрузки удалены из экспорта.

Схема:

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
| `edges[].length_m` | number | да | конечная положительная длина, м |
| `edges[].slope_pct` | number | нет | уклон, % |
| `edges[].priority` | integer | нет | 1/2/3, по умолчанию 3 |
| `edges[].geometry` | array<[number,number]> | нет | полилиния WGS84 |

Фактический объём: **39 023 узла / 81 508 дуг**. Файл большой; не редактировать
вручную.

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

Координат нет; на карту попадают только OSM-точки.

## 3. Git LFS

`graph_city_data.js` хранится в Git LFS. Для работы с картой:

```bat
git lfs install
git lfs pull
```

Обычные CI jobs получают указатель LFS и не скачивают данные карты; city job
включает `lfs: true`. Если LFS недоступен, есть fallback (нужна авторизация в
приватном источнике через `gh auth login` или `GH_TOKEN`):

```bat
python scripts/fetch_city_map.py --dest data\maps\graph_city_data.js
```

Без данных карты city-сценарий не запускается; остальные примеры работают.

## 4. Лицензии и происхождение

| Файл | Источник | Лицензия |
|---|---|---|
| `maps/graph_city_data.js` | OSM-выгрузка | ODbL 1.0, © OpenStreetMap contributors |
| `maps/signals_osm.js` | OSM | ODbL 1.0, © OpenStreetMap contributors |
| `maps/signals_ksodd.js` | КСОДД (внутренний документ) | по согласованию, координат нет |

При публикации производных карты нужна атрибуция «© OpenStreetMap
contributors». Полная таблица владельцев и порядка обновления — §1.

## 5. Примеры (`examples/`)

### `input.json` — вход планировщика

Полная схема — [`contract.md`](contract.md) §1. Кратко:

```json
{
  "meta": {
    "name": "string", "comment": "string", "zone": "string", "tz": "string",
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
    "plows": [{"id": "П-01", "blade_width_m": 3.0, "width_m": 2.6,
               "v_work_kmh": 15.0, "v_empty_kmh": 60.0, "snow_ref_cm": 4.0,
               "start_node": 0, "end_node": 0,
               "shift_start_s": 0.0, "shift_end_s": 28800.0}],
    "loaders": [{"id": "Погрузчик-01", "width_m": 2.5, "v_empty_kmh": 30.0,
                 "bucket_m3": 4.0, "cycle_s": 16.0, "base_node": 0,
                 "shift_start_s": 0.0, "shift_end_s": 28800.0}],
    "trucks": [{"id": "Самосвал-01", "capacity_m3": 12.0, "width_m": 2.5,
                "v_empty_kmh": 60.0, "start_node": 0,
                "shift_start_s": 0.0, "shift_end_s": 28800.0}]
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

### `city_shift_center.xlsx` — реальный пример для импорта

Пример смены на **реальном** городском графе: прямоугольник центра
Петропавловска-Камчатского (`bbox = [158.640, 53.010, 158.665, 53.030]`),
907 узлов / 1781 ребро, 36 именованных priority-1 улиц в `required`.
Координаты — OSM, а не условные, поэтому после импорта в SPA план рисуется на
настоящей карте. Формат листов тот же, что у `demo_input.xlsx`.

Пересобрать (нужен `data/maps/graph_city_data.js`):

```bash
PYTHONPATH=src .venv/Scripts/python.exe scripts/make_city_example.py
```

### `city_map_scenario_smoke.json` — сценарий city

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

### `analytics_truck_detour.json` — пример причин для политики рёбер

Набор отзывов оператора (edge → причина), на котором `POST
/api/analytics/policy/preview` показывает «до/после» весов. Воспроизводит кейс
«самосвал поехал по другой дороге» (см. `docs/analytics` в API и WP2
`TZ_Snegoplan_v2.md` §2.10).

### GPS

#### `gps_minimal.csv`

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

#### `trackers_minimal.csv`

```csv
tracker_id,vehicle_id,valid_from_utc,valid_to_utc
TRK-100,П-01,2026-11-22T12:00:00Z,2026-11-23T09:00:00Z
```

Интервал `[valid_from_utc, valid_to_utc)`; пустой `valid_to_utc` — открытый.
Подробно — [`gps-csv.md`](gps-csv.md).

### `snapshot_minimal.json` — снимок плана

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

Полный контракт — [`contract.md`](contract.md) §7.

## 6. Что идёт на выход

`data/` — источник. Результаты:

| Результат | Куда | Формат |
|---|---|---|
| `plan.json` | ответ API или путь из CLI | JSON |
| `snapshot.json` | путь, указанный в `--snapshot` | JSON store |
| Excel-экспорт | путь `xlsx_io.py export` | `.xlsx` |
| SQLite аналитики | путь `--db` | SQLite |
| `input.json` из city | путь, указанный в CLI/API | JSON |

## 7. Демо-артефакты: генерация, а не коммит

`examples/demo_plan_city.json` (~800 КиБ) и `examples/demo_gps_city.json`
(~45 КиБ) воспроизводятся командой `poe demo-regen` примерно за 4 с. По
[`adr/0006-large-data.md`](adr/0006-large-data.md) их место — генерация +
`.gitignore`, а не git. `graph_city_data.js` при этом не трогается (LFS). Если
нужно сравнить демо-план, сначала выполните `poe demo-regen`.

## 8. Что не коммитить

Производные результаты (`out/`, `plan.json`, экспорт `.xlsx`, SQLite аналитики,
`imported.json`, большие выгрузки) в репозиторий не попадают. `data/` — вход,
а не выход. Артефакты сборки HGS лежат в `native/hgs/build/` и также не
коммитятся.

## 9. Как добавлять данные

1. Новая карта — файл в `data/maps/` (`.json` или `.js` с `window.GRAPH_DATA=`).
2. Новый сценарий — `data/examples/*.json`; `required` обязателен.
3. Новый вход планировщика — по [`contract.md`](contract.md); проще взять
   `input.json` за образец.
4. GPS — CSV по [`gps-csv.md`](gps-csv.md); справочник трекеров отдельным CSV.
5. Обновить этот документ, если меняется происхождение/лицензия или схема.
