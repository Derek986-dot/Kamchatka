# backend/ — алгоритм и HTTP-ручки

```text
backend/
├── api/
│   ├── server.py        HTTP API + раздача frontend/data (stdlib)
│   └── README.md
├── shiftplan/           Python-конвейер
│   ├── shiftplan/       пакет: model/router/plows/hgs_plows/loading/plan/snapshot
│   │   ├── analytics/   GPS import/match/compare/protocol/calibration/web
│   │   └── simulator/   генератор смен (simulate.py) и демо (demo.py)
│   ├── analytics/       тонкие обёртки совместимости на shiftplan.simulator
│   ├── tests/
│   ├── xlsx_io.py
│   └── make_input.py
├── city_map.py          «граф города + сценарий» -> input.json
└── hgs/                 C++17 HGS: core/ + tests/
```

Python: **3.10+** (3.12 проверено). Суффикс `...Z` разбирается единым
`shiftplan.timeutil.parse_iso8601` (ALG-04).

Зависимости: `pytest`, `openpyxl` для Excel/тестов; сам конвейер — stdlib-only.
Установка: `pip install -e ".[test,excel]"` из `backend/shiftplan`.
HGS — внешний бинарник.

## 1. Точки входа

| Команда | cwd | Вход | Выход |
|---|---|---|---|
| `python backend/api/server.py` | корень | HTTP | HTTP + статика |
| `python -m shiftplan.cli IN OUT` | `backend/shiftplan` | `input.json` / `.xlsx` | `plan.json` |
| `python -m shiftplan.city_map GRAPH SCENARIO OUT` | `backend/shiftplan` | graph + scenario | `input.json` |
| `python backend/city_map.py GRAPH SCENARIO OUT` | корень | compatibility alias | `input.json` |
| `python -m shiftplan.simulator --map IN --out DIR` | `backend/shiftplan` | `input.json` | synthetic days |
| `python -m shiftplan.simulator.demo --map IN --out DIR` | `backend/shiftplan` | `input.json` | `demo_report.json` |
| `python -m analytics.simulate` / `analytics.demo` | `backend/shiftplan` | то же | старые имена-обёртки |

Установка (`pip install -e backend/shiftplan`) ставит только пакет `shiftplan`.
Обёртки `analytics`, `xlsx_io` и `make_input` остаются в дереве исходников
(`backend/shiftplan`) для совместимости, но в site-packages не попадают — иначе
они занимали бы общие имена и конфликтовали с чужими пакетами.
| `python -m shiftplan.analytics.cli import ...` | `backend/shiftplan` | GPS CSV | SQLite/report |
| `python -m shiftplan.analytics.web --db ...` | `backend/shiftplan` | SQLite | HTTP dashboard |
| `python xlsx_io.py export/import` | `backend/shiftplan` | JSON/XLSX | XLSX/JSON |
| `python -m shiftplan.xlsx_io export/import` | любая | JSON/XLSX | XLSX/JSON |
| `python -m shiftplan.cli --snapshot PATH` | `backend/shiftplan` | `input.json` | plan + snapshot |

## 2. Конвейер: вход -> выход

### 2.1 `input.json` -> `plan.json`

Вход (подробно в `data/README.md`):

```text
meta{nodes, edges, traffic_lights, load_points, dump, vehicles}
```

Ключевые типы:

| Поле | Тип |
|---|---|
| `meta.priority_weights` | object<string, number> |
| `nodes[].id` | int |
| `edges[].id` | string |
| `edges[].from_node/to_node` | int |
| `edges[].length_m/width_m/snow_cm/slope_pct` | number |
| `edges[].priority` | int |
| `edges[].required` | bool |
| `vehicles.plows/loaders/trucks` | array<object> |

Выход `plan.json` (подробно `docs/legacy/CONTRACT.md` §3):

```text
meta, unreachable[], road_events[], windrows[], leftovers[], loads[],
vehicles[{id,class,timeline[]}], metrics{objective_weights, plows{}, total{}}
```

Типы верхнего уровня:

| Поле | Тип |
|---|---|
| `unreachable[]` | array<{edge_id: string, reason: string}> |
| `road_events[]` | array<{edge_id, pass:int, priority:int, cleared_at_s:number, windrow_id, status}> |
| `windrows[]` | array<{id, edge_id, pass:int, priority:int, ready_s, volume_m3, loaded_m3, leftover_m3, geometry:LineString}> |
| `loads[]` | array<{event_id, windrow_id, edge_id, loader_id, truck_id, start_s, end_s, volume_m3}> |
| `leftovers[]` | array<{windrow_id, edge_id, volume_m3, reason}> |
| `vehicles[]` | array<{id:string, class:"plow"\|"loader"\|"truck", timeline:array}> |
| `metrics.total` | object с `windrows/loads/loaded_m3/leftover_m3/unreachable/makespan_s` |

`timeline[]`: `{kind:"travel"|"work"|"wait"|"load"|"dump", start_s:number,
end_s:number, geometry:Point|LineString, ...}`.

### 2.2 Движки

- `--engine swgi` (или `engine=swgi` в API) — без HGS, детерминированно.
- `--engine hgs` (по умолчанию в CLI) — бинарник ищется:
  `--hgs PATH` -> `SHIFTPLAN_HGS` -> `PATH` ->
  `backend/hgs/core/build/hgs[.exe]`.
- Нет бинарника -> понятная ошибка, без stub/fallback.

### 2.3 Snapshot

`--snapshot PATH` пишет `shiftplan-snapshot-store/1`:
`zone`, `graph{version,nodes,edges}`, `versions[]` (`plan_version_id`, `steps[]`,
`assignments[]`, `engine`, `time`, `vehicles`). Требует
`meta.scale_start_utc` во входе.

## 3. City-адаптер

Каноническая реализация находится в `shiftplan.city_graph`; оба CLI используют
её. Она читает чистый JSON и `window.GRAPH_DATA={...};`, не исполняя JavaScript,
и валидирует уникальность ID, координаты, концы рёбер, длины, полосы и геометрию.

```bat
cd backend/shiftplan
python -m shiftplan.city_map ../../data/maps/graph_city_data.js ^
  ../../data/examples/city_map_scenario_smoke.json out/input_city.json ^
  --snow-cm 8 --signals ../../data/maps/signals_osm.js ^
  --signals ../../data/maps/signals_ksodd.js --diag out/diag_city.json
```

Вход:

| Аргумент | Тип | Описание |
|---|---|---|
| `graph` | JSON/JS | `nodes[{id,lon,lat}]`, `edges[{id,u,v,...}]` |
| `scenario` | JSON | `meta/vehicles/dump/load_points/traffic_lights/required` |
| `--snow-cm` | number | перекрывает `meta.snow_cm` |
| `--bbox` | `minlon,minlat,maxlon,maxlat` | отбор required |
| `--edges-file` | txt | id рёбер по одному на строку |
| `--diag` | path | JSON-диагностика |
| `--signals FILE` | JS/JSON/GeoJSON/CSV | можно повторять; точки привязываются к узлу в радиусе 30 м |
| `--zone`, `--tz`, `--scale-start-utc` | text | метаданные для snapshot; перекрывают сценарий |

Светофоры сливаются по узлу; задержка берётся из явного `avg_delay_s`,
иначе `cycle_s/2`, иначе 20 секунд. Непривязанные сигналы, в том числе
адресные записи КСОДД без координат, отражаются в `diag.signals`.

Выход: `input.json` по контракту §1. Передавать `zone`, `tz` и
`scale_start_utc` можно в `scenario.meta` или CLI. Для атомарного выпуска
плана и snapshot используйте `shiftplan.cli --snapshot PATH`; оба файла
проверяются и подготавливаются до замены целевых файлов.

## 4. HTTP API

```bat
python backend/api/server.py --port 8080 --engine swgi
```

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/api/health` | статус, движки, HGS |
| GET | `/api/maps` | список карт |
| GET | `/api/maps/{name}` | карта (`?summary=1` — счётчики) |
| GET | `/api/examples` | список примеров |
| GET | `/api/examples/{name}` | пример |
| POST | `/api/plan` | `{input\|input_path, engine, options}` -> `plan.json` |
| POST | `/api/city/adapt` | graph+scenario -> `input.json` |

Полный контракт и примеры: `docs/API.md`.

## 5. Excel

```bat
cd backend/shiftplan
python xlsx_io.py export ../../data/examples/input.json ../../data/examples/demo_input.xlsx
python xlsx_io.py import ../../data/examples/demo_input.xlsx ../../data/examples/imported.json
```

Схема листов: `data/README.md`. `calibration_profile` и `geometry` пока не
переносятся (F-07/F-09).

## 6. Аналитика

- `shiftplan/analytics/gps.py` — CSV -> SQLite (`raw_files`, `gps_points`,
  `tracker_bindings`, `imports`), идемпотентность по
  `(shift_id, config_hash, sha256)`.
- `match.py` — GPS -> направленные рёбра (сейчас `O(points × edges)`, F-10).
- `compare.py` — события `late/missing_pass/deviation/stop` против snapshot.
- `protocol.py` — версии протокола, review с optimistic locking.
- `calibration.py` — fit/approve/rollback профиля.
- `web.py` — локальный dashboard (пилот).

Вход: GPS CSV, trackers CSV, snapshot store.  
Выход: SQLite + JSON-отчёт/события/профиль.

### Операторский цикл разбора и калибровки

```bat
python -m shiftplan.analytics.workflow queue --db analytics.sqlite --shift zone/2026-11-23
python -m shiftplan.analytics.workflow review --db analytics.sqlite --event E-0001-late ^
  --protocol-version 1 --status confirmed --reason traffic --author operator1
python -m shiftplan.analytics.workflow close --db analytics.sqlite --shift zone/2026-11-23 --author operator1
python -m shiftplan.analytics.workflow candidate --db analytics.sqlite --out candidate.json ^
  --min-support 30 --min-shifts 3 --author analyst
python -m shiftplan.analytics.workflow approve --db analytics.sqlite --version CP-xxxx --author lead
python -m shiftplan.analytics.workflow rollback --db analytics.sqlite --author lead
python -m shiftplan.analytics.workflow apply --db analytics.sqlite --input next.json --output next2.json
```

Наблюдения сохраняются в протоколе смены; профили и решения — в SQLite
(`calibration_profiles`, `calibration_decisions`, `calibration_state`).
Полный сценарий и поля оператора: `docs/legacy/OPERATOR_WORKFLOW.md`.
Покрытие смены (`planned/covered/missing/extra`, км) возвращает
`compare_plan` в блоке `coverage`.

Кандидат может содержать **edge policy** (`shiftplan-edge-policy/1`):
`travel_multiplier` меняет выбор пути, `priority_multiplier` — вес задачи,
`skip_service` убирает ребро из уборки (проезд остаётся). Политика строится
только из подтверждённых событий (`--policy-min-shifts`, по умолчанию 2) и
применяется вместе с approved-профилем (`meta.calibration_profile.edge_policy`).
`Router` выбирает путь по cost, но таймлайн и матрицы HGS используют
фактическое время.

## 7. HGS

```bat
cmake -S backend/hgs/core -B backend/hgs/core/build -DCMAKE_BUILD_TYPE=Release
cmake --build backend/hgs/core/build --config Release
```

CLI: `backend/hgs/core/build/hgs.exe input.json output.json` (`-` = stdin/stdout).
Контракт: `backend/hgs/SPEC.md`. Python-адаптер: `shiftplan/hgs_plows.py`.

Сборка без Visual Studio (MinGW/WinLibs), статически:

```bat
g++ -O2 -std=c++17 -static -static-libgcc -static-libstdc++ ^
  -o backend/hgs/core/build/hgs.exe ^
  backend/hgs/core/main.cpp backend/hgs/core/instance.cpp backend/hgs/core/hgs.cpp
```

### Бюджет времени и seed (замеры 2026-11-23)

| Вход | Задач/проходов | 1 с vs 10 с | Итог |
|---|---|---|---|
| tiny (exact-бенчмарк) | 5–9 | зазор 0% уже при 0.2 с | 40/40 оптимум |
| demo | 64 | результаты идентичны | 1 с достаточно |
| city (81k рёбер) | 52 | результаты идентичны | 1 с достаточно |
| synthetic m300 | 300 | 3 с заметно лучше 1 с | для 300+ держать 5–10 с |

Политика: дефолт остаётся **10 с** (запас для больших графов). Для входов
до ~100 задач достаточно `--hgs-time-limit 1…2`. Multi-seed портфель не
нужен: latency одинакова у seed 1/2/3, различаются только deadhead/makespan
на ~0.2–0.4%; фиксированный seed сохраняет воспроизводимость.

Замеры: `backend/hgs/tests/benchmark.py` (exact/greedy) и
`backend/shiftplan/bench_engines.py` (HGS/SWGI на одном входе).

## 8. Тесты

```bat
cd backend/shiftplan
python -m pytest tests -q
```

Без собранного HGS — зелёный прогон: HGS-зависимые тесты skip
(`python -m pytest tests -q -m "not requires_hgs"`). С собранным HGS —
`137 passed, 1 skipped` (skip: нет `out/plan.json`). HGS harness:

```bat
python backend/hgs/tests/run_tests.py --quick --hgs backend/hgs/core/build/hgs.exe
```

## 9. Границы ответственности

- Backend не рендерит карту и не хранит UI-состояние.
- Backend не читает `localStorage` и не знает про браузер.
- `data/` — только чтение; результаты — в `out/`/ответе API.
- API не является публичным сервисом: локальный пилот без auth.
