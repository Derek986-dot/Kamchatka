# PROJECT_ANALYSIS — Снегоплан / Kamchatka

> **Исторический срез:** анализ выполнен до реструктуризации. Ниже пути указаны
> для старой раскладки (`shiftplan/`, `hgs/`, `web-site/`). Актуальная структура —
> `data/`, `backend/`, `frontend/`, `docs/`; контракты и запуск см. в
> `docs/ARCHITECTURE.md`, `docs/API.md` и README папок.

Дата анализа: 2026-11-23  
Объект: `Kamchatka-main/` (объединённый проект «Снегоплан»)  
Режим: статический разбор + локальные прогоны Python/Node; нативный HGS не собирался (нет C++ toolchain).  
Назначение файла: рабочая карта проекта, список подтверждённых дефектов и готовый backlog задач.  
Как читать: дефекты — `F-xx`, задачи — `T-xx`; всё, что проверено запуском, помечено в разделе 2.

---

## 0.1 Состояние после реструктуризации (2026-11-23)

Проект разложен на `data/`, `backend/`, `frontend/`, `docs/`; добавлен
stdlib HTTP API (`backend/api/server.py`) и клиент (`frontend/js/api.js`).
Канонический city-адаптер — `backend/city_map.py` (умеет
`window.GRAPH_DATA=`); пакетная копия пока оставлена для тестов.

Проверено после переноса: API health/maps/plan/city adapt, SWGI CLI, city_map
39 023/81 508/24, frontend node-тесты (включая `api-smoke.js`), pytest —
тот же baseline без HGS: **66 passed, 9 skipped, 1 failed, 14 errors**.
F-02 смягчён (документация и API используют канонический адаптер), но F-03,
F-04, F-05, F-07 и остальные задачи из раздела 4 остаются.

Сделано в итерации сборки:

- создана структура `data/`, `backend/`, `frontend/`, `docs/` и перенесены
  код/данные без потери работоспособности;
- добавлен `backend/api/server.py` (health/maps/examples/plan/city adapt,
  раздача frontend/data, CORS, safe paths, `PLAN_LOCK`);
- добавлен `frontend/js/api.js`; кнопка «Построить маршруты» вызывает
  `POST /api/plan`, статус backend виден в шапке;
- `city-map.html` теперь читает `data/maps/*`, добавлена ссылка из панели;
- обновлены пути тестов, `xlsx_io`/`make_input`, CI, `.gitignore`;
- написаны `docs/ARCHITECTURE.md`, `docs/API.md`, `data/README.md`,
  `backend/README.md`, `backend/api/README.md`, `frontend/README.md`;
- добавлен `frontend/test/api-smoke.js`.

Не сделано (лечим точечно): F-01, F-03…F-23 из раздела 3.

## 0. TL;DR для следующего агента

- В репозитории объединены 4 проекта: Python-конвейер `shiftplan/`, C++ ядро `hgs/`, статический `web-site/`, городской граф + просмотрщик (`index.html`, `graph_city_data.js`, `city_map.py`).
- Конвейер в режиме `--engine swgi` полностью работает офлайн; HGS — обязательный внешний бинарник, которого в репозитории нет.
- Проверено: SWGI end-to-end, Excel → план, snapshot + validate, GPS import/analyze, city_map (корневой скрипт), web-site тесты — успешно.
- Главные проблемы: документированная команда `python -m shiftplan.city_map graph_city_data.js` падает; тесты без HGS дают 14 errors + 1 failed; Python 3.10 не парсит `...Z`; city-пайплайн не умеет snapshot (`scale_start_utc`); Excel молча теряет `calibration_profile`; матчер GPS имеет сложность `O(points × edges)`; в `opencode.json` лежит рабочий API-ключ.
- Фактические результаты тестов без HGS: **66 passed, 9 skipped, 1 failed, 14 errors** (всего 90). С HGS ожидается ~89 passed + 1 skip, как в README.

---

## 1. Архитектура

### 1.1 Дерево и роли

```text
Kamchatka-main/
├── README.md, START_HERE.md, CONTRACT.md, CITY_MAP.md,
│   INTEGRATION.md, WORKLOG.md, ANALYTICS.md      документация и контракты
├── index.html                                    canvas-просмотрщик городского графа
├── graph_city_data.js                            52 МБ: window.GRAPH_DATA={...}
├── signals_osm.js, signals_ksodd.js              светофоры (OSM-точки, адреса КСОДД)
├── city_map.py                                   КОРНЕВОЙ адаптер графа -> input.json
│
├── shiftplan/                                    Python-конвейер (stdlib-only)
│   ├── shiftplan/
│   │   ├── model.py        Problem: граф, парк, скорости, проходы
│   │   ├── router.py       Dijkstra по времени, светофоры, габариты
│   │   ├── plows.py        задачи (ребро, проход), SWGI, simulate
│   │   ├── hgs_plows.py    адаптер к HGS, компактные матрицы, валидация
│   │   ├── loading.py      валы -> погрузчик -> самосвалы -> полигон
│   │   ├── plan.py         сборка plan.json
│   │   ├── snapshot.py     версионируемый снимок плана
│   │   ├── city_map.py     КОПИЯ адаптера (без JS-обёртки!)
│   │   └── analytics/      GPS import, match, compare, protocol, calibration, web
│   ├── analytics/          ВТОРОЙ пакет: simulate.py, demo.py (генератор смен)
│   ├── tests/              pytest (90 тестов)
│   ├── xlsx_io.py          Excel <-> JSON
│   ├── make_input.py       синтетический input.json
│   └── input.json, demo_input.xlsx
│
├── hgs/
│   ├── SPEC.md             контракт вход/выход HGS
│   ├── core/               C++17: main, instance, hgs (HGS-алгоритм), json.hpp
│   └── tests/              harness + stub_solver.py
│
└── web-site/               статический диспетчерский интерфейс (SVG, без сборки)
    ├── js/ util, gps, map, plan, analytics, app, data-demo
    └── test/ smoke.js, dom-smoke.js, dom-static.js
```

### 1.2 Два независимых runtime

1. **Python-конвейер** — планирование смены, аналитика, Excel, city-адаптер, snapshot.
2. **C++ HGS** — внешний CLI, вызывается через `subprocess`; знает только задачи/машины/матрицы/целевую функцию.
3. **Статические UI** — `web-site/` (диспетчерская панель) и корневой `index.html` (canvas-граф). Оба не считают план; только читают артефакты.

### 1.3 Поток данных планирования

```text
input.json (meta, nodes, edges, lights, vehicles, dump)
    |
    v
Problem(model.py) -- Router(Dijkstra, габарит, светофор) --+
    |                                                       |
    v                                                       v
build_tasks(plows.py): (edge, pass, eff_width)      compact_travel_matrix
    |                                                       |
    +--> HGS (hgs_plows.py, subprocess, hgs/SPEC.md) <-----+
    |         |  post-validate: каждая задача 1 раз, времена по Router
    |         v
    |     routes плугов
    +--> SWGI (plows.py) -- если явно --engine swgi
    |
    v
make_windrows(loading.py): вал = длина × eff_width × snow
    |
    v
simulate_loading: очередь валов -> погрузчик -> самосвал -> полигон
    |
    v
plan.py: таймлайны, road_events, windrows, loads, leftovers, metrics
    |
    +--> plan.json
    +--> snapshot.json (--snapshot): версии, шаги, назначения, UTC-шкала
```

### 1.4 Поток аналитики

```text
GPS CSV/JSON --> gps.py: валидация, дубли/конфликты, привязка трекера
                   --> SQLite: imports, raw_files, tracker_bindings, gps_points
                   |
                   v
match.py: split fragments -> match to directed graph edges
                   |
                   v
compare.py: observed passages vs snapshot version (active at passage time)
                   |
                   v
protocol.py: protocol versions, events, operator review (optimistic locking)
                   |
                   v
calibration.py: observations -> fit_profile -> approve/rollback
                   |
                   v
web.py: локальный dashboard/API (ProtocolStore)
```

### 1.5 Контракты и версии

| Артефакт | Где описан | Версия/схема |
|---|---|---|
| Вход планировщика | `CONTRACT.md` §1, `shiftplan/model.py` | `meta.priority_weights` обязателен |
| Выход плана | `CONTRACT.md` §3, `shiftplan/plan.py` | `plan.json` |
| Excel | `CONTRACT.md` §2, `xlsx_io.py` | листы `meta/nodes/edges/...` |
| HGS | `hgs/SPEC.md` | `status/routes/unassigned/objective/stats` |
| Снимок плана | `CONTRACT.md` §7, `shiftplan/snapshot.py` | `shiftplan-snapshot/1`, store `/1` |
| GPS | `GPS_CSV.md`, `gps.py` | `shiftplan-analytics/1` |
| Анализ смены | `analytics/compare.py` | `shiftplan-analysis/1` |
| Калибровка | `analytics/calibration.py` | `shiftplan-calibration/1` |
| Городской граф | `CONTRACT.md` §8, `city_map.py` | `nodes/edges` + `required/bbox` |

### 1.6 Точки входа

| Команда | cwd | Что делает | Нужен HGS |
|---|---|---|---|
| `python -m shiftplan.cli input.json out/plan.json` | `shiftplan/` | план смены (HGS по умолчанию) | да |
| `... --engine swgi` | `shiftplan/` | план без внешних зависимостей | нет |
| `python -m shiftplan.cli demo_input.xlsx out/plan.json` | `shiftplan/` | Excel -> JSON -> план | да |
| `python -m shiftplan.city_map GRAPH SCENARIO OUT` | `shiftplan/` | city JSON -> `input.json` | нет |
| `python city_map.py GRAPH.js SCENARIO OUT` | корень | city JS/JSON -> `input.json` | нет |
| `python xlsx_io.py export/import` | `shiftplan/` | Excel <-> JSON | нет |
| `python -m analytics.simulate --map ...` | `shiftplan/` | синтетические смены + GPS | да |
| `python -m analytics.demo --map ...` | `shiftplan/` (PYTHONPATH) | сквозное демо аналитики | да |
| `python -m shiftplan.analytics.cli import ...` | `shiftplan/` | GPS -> SQLite | нет |
| `python -m shiftplan.analytics.web --db ...` | `shiftplan/` | локальный dashboard | нет |
| `node test/smoke.js` и др. | `web-site/` | проверки UI | нет |
| `python hgs/tests/run_tests.py --quick` | корень | harness HGS | да (или stub) |

---

## 2. Что реально проверено

Окружение: Windows, Python 3.12 (`C:\Users\Kaban4ick\AppData\Local\Programs\Python\Python312\python.exe`; алиас `python` в Windows сломан), Node 24, HGS-бинарник и C++ toolchain отсутствуют.

| # | Команда | Результат |
|---|---|---|
| 1 | `pytest tests -q` (без HGS) | **66 passed, 9 skipped, 1 failed, 14 errors** |
| 2 | `pytest -rs` | 7 skip в `test_hgs_engine.py`, 2 skip в `test_snapshot.py` — «бинарник HGS не собран» |
| 3 | `python -m shiftplan.cli input.json plan.json --engine swgi` | OK: 64 вала, 146 рейсов, 3264 м³, вывезено 1971.8, остаток 1292.2, unreachable 2, makespan 28955.2 с |
| 4 | `python -m shiftplan.cli demo_input.xlsx ... --engine swgi` | OK, метрики совпали с JSON-входом |
| 5 | `... --snapshot ... --engine swgi` | OK: 1 версия, `PV-f78dfc74a994`, graph `d576b2eeab0d`, steps 863; `validate_store=True`; повторная выдача не добавила версию |
| 6 | `python city_map.py graph_city_data.js ...` (корневой) | OK: 39 023 узла, 81 508 рёбер, 24 required, 8 см снега; dropped 2 zero-length |
| 7 | `python -m shiftplan.city_map graph_city_data.js ...` (пакет) | **FAIL**: `Expecting value: line 1 column 1` |
| 8 | city `input.json` -> `shiftplan.cli --engine swgi` | OK: 52 вала, 57 рейсов, 170.156 м³, makespan 13781.8 с |
| 9 | city `input.json` -> `cli --snapshot` | план записан, затем **FAIL**: `meta.scale_start_utc ... получено: None` |
| 10 | `node test/smoke.js && node test/dom-smoke.js && node test/dom-static.js` | все проверки PASS |
| 11 | `python -m compileall` + `node --check` всех js | OK |
| 12 | `hgs/tests/run_tests.py --quick --hgs hgs/tests/stub_solver.py` | ALL TESTS PASSED (это stub, не нативный HGS) |
| 13 | benchmark `match_track` на 81 508 рёбрах, 100 точках | 6.55 с, 16 passages (линейный скан рёбер) |
| 14 | Excel roundtrip `input.json` -> xlsx -> json | `calibration_profile` **потерян**; `geometry` рёбер отсутствует в Excel |

Не проверено: нативная сборка/работа HGS (нет компилятора), ручной браузерный сценарий, CI на GitHub, Python 3.10 runtime (проверен только факт падения `fromisoformat` с `Z` на 3.9).

---

## 3. Дефекты и риски

### P0 — ломает заявленный сценарий или безопасность

#### F-01 — Рабочий API-ключ в `opencode.json`
- Severity: P0 (security)
- Evidence: `opencode.json:9` (workspace root, вне `Kamchatka-main/`), поле `provider.polza.options.apiKey`.
- Symptom: секрет лежит открытым текстом в файле рядом с проектом.
- Impact: утечка ключа при передаче папки/архива/скриншота; несанкционированные траты.
- Fix: отозвать/ротировать ключ; хранить в env (`{env:POLZA_API_KEY}`) или в `.env` с `.gitignore`; проверить историю git, если файл когда-либо коммитился.
- Verify: ключ отсутствует в файлах; в конфиге только переменная окружения.

#### F-02 — Документированная city_map-команда не работает с `graph_city_data.js`
- Severity: P0
- Evidence: `START_HERE.md:54`, `README.md:83`, `CITY_MAP.md:3-8` обещают поддержку `window.GRAPH_DATA`; `shiftplan/shiftplan/city_map.py:71-77` делает только `json.load`; корневой `city_map.py:74-102` умеет срезать JS-обёртку.
- Symptom: `python -m shiftplan.city_map ..\graph_city_data.js ...` -> `city_map: ошибка: Expecting value: line 1 column 1 (char 0)`.
- Impact: первый же городской сценарий из документации падает; данные 52 МБ выглядят «битыми».
- Root cause: две копии адаптера; пакетная копия менее функциональна, тесты проверяют только её.
- Fix: оставить один канонический `load_city_graph` (с JS-обёрткой) и использовать его в обоих местах; тест с `window.GRAPH_DATA={...};`.
- Verify: `python -m shiftplan.city_map graph_city_data.js examples/city_map_scenario_smoke.json out.json` -> 39k/81k/24.

#### F-03 — Тесты не запускаются без HGS (14 errors + 1 failed)
- Severity: P0 (reproducibility/developer experience)
- Evidence: `tests/test_shiftplan.py:35-37` — module-fixture `plan` вызывает `build_plan(problem)` с движком HGS по умолчанию; `tests/test_hgs_engine.py:81-85` — `test_default_engine_is_hgs` без skip; только часть тестов использует `_binary_or_skip()` (`test_hgs_engine.py:38-42`).
- Symptom: без `hgs/core/build/hgs.exe` большинство тестов падает на setup, а не skip.
- Impact: нельзя проверить проект «из коробки»; README заявляет 89/90, но фактически 15 тестов не проходят без бинарника.
- Root cause: нет общего fixture/маркера для HGS; skip добавлен точечно.
- Fix: session-scoped fixture `hgs_binary` (skip при отсутствии) и/или тестовый режим `engine=swgi` для инвариантных тестов; отдельный маркер `requires_hgs`; документировать оба числа.
- Verify: `pytest -q` без HGS -> 0 failed/errors; с HGS -> 89 passed + 1 skip; `pytest -m "not requires_hgs"` -> зелёный.

#### F-04 — Заявленный Python 3.10+ несовместим с GPS-временем `...Z`
- Severity: P0 (compatibility)
- Evidence: `README.md:23`, `START_HERE.md:12` — Python 3.10+; `GPS_CSV.md:12` разрешает `2026-11-23T08:00:00Z`; `shiftplan/shiftplan/analytics/gps.py:80` — `datetime.fromisoformat(value.strip())` без замены `Z`; то же в `snapshot.py:130`.
- Symptom: на Python 3.9/3.10 `parse_timestamp("2026-11-22T12:00:00Z")` -> `ValueError: Invalid isoformat string` (проверено на 3.9; 3.11+ работает).
- Impact: импорт GPS и tracker-справочника из примеров падает на заявленной версии Python.
- Fix: `value.strip().replace("Z", "+00:00")` перед `fromisoformat` (или явно поднять требование до 3.11+ и обновить docs/CI).
- Verify: unit-тест с `Z` под 3.10 (CI matrix) и под 3.12.

#### F-05 — City-пайплайн не может выпустить snapshot
- Severity: P0 (функциональный разрыв)
- Evidence: `shiftplan/shiftplan/city_map.py:394-407` — в `meta` только `name/comment/priority_weights/clearance_m`; `snapshot.py:247-248` требует `meta.scale_start_utc`; `cli.py:77-79` пишет план, `cli.py:88-97` только потом падает на snapshot.
- Symptom: после `city_map.py` команда `python -m shiftplan.cli input_city.json out.json --snapshot snap.json` пишет план и завершается кодом 2 с ошибкой `meta.scale_start_utc ... получено: None`.
- Impact: аналитика, сравнение GPS и калибровка недоступны для городского сценария без ручного редактирования JSON; частичный выход (план есть, snapshot нет).
- Fix: пробрасывать `zone`, `tz`, `scale_start_utc` из сценария (и/или CLI-флаги) в `city_map` meta; валидировать до записи; сделать snapshot-валидацию до записи плана (или атомарно через temp).
- Verify: city scenario с `meta.scale_start_utc` -> `--snapshot` успешен; без него — понятная ошибка до записи плана.

### P1 — целостность данных, производительность, надёжность

#### F-06 — Две расходящиеся реализации `city_map`
- Severity: P1
- Evidence: `/city_map.py` (521 строка, JS-обёртка, `sys.path` hack) и `shiftplan/shiftplan/city_map.py` (494 строки, JSON only); тесты импортируют только пакетную (`tests/test_city_map.py:29`).
- Impact: исправление в одной копии не доходит до другой; документация ссылается на обе; корневая копия не покрыта тестами.
- Fix: оставить один модуль (например, `shiftplan/city_map.py` как тонкий CLI-адаптер + общий `load_city_graph`), удалить дубль; тест для JS/JSON.
- Verify: `grep -R "def load_city_graph"` -> одна реализация; оба документированных входа покрыты тестами.

#### F-07 — Excel roundtrip молча теряет `calibration_profile`
- Severity: P1 (data identity)
- Evidence: `xlsx_io.py:24-34` экспортирует только `name/comment/zone/tz/scale_start_utc/clearance_m/priority_weight_*`; `xlsx_io.py:112-125` импортирует тот же whitelist. `work_speed_ms` применяет approved-профиль (`model.py:52-62`), snapshot включает его в `cost_profile_version` (`snapshot.py:106-109`).
- Symptom: `input.json` с approved-калибровкой -> xlsx -> json: ключа нет; план после roundtrip может отличаться по скоростям, snapshot ID меняется.
- Impact: нельзя воспроизвести утверждённый план после Excel-обмена; нарушается идея «cost profile version».
- Fix: добавить `calibration_profile` (JSON-строка/лист) в экспорт/импорт; тест `export -> import` сохраняет `cost_profile_version`.
- Verify: roundtrip с approved-профилем сохраняет поле и fingerprint.

#### F-08 — Генератор смен жёстко зашит на demo-рёбра `E1/E2/I1/I2`
- Severity: P1 (calibration validity)
- Evidence: `shiftplan/analytics/simulate.py:68` — `TARGET_EDGE_IDS = ("E1","E2","I1","I2")`; `:138-145` — исключение этих id из «необязательных»; `demo.py`/`simulate.py` заявляют generic `--map`.
- Symptom: на городском или другом входе целевых рёбер нет; `target_group` пуст; калибровка получает `sufficient=False` или смещённую выборку.
- Impact: «сквозное демо» работает только на синтетическом demo-входе, но выглядит универсальным.
- Fix: `--target-edges`/`meta.target_edges` или вывод целевых рёбер по `slope_pct`/приоритету; дефолт — demo IDs с предупреждением.
- Verify: запуск на входе без `E1...` либо падает с понятной ошибкой, либо строит валидную выборку по правилу.

#### F-09 — Геометрия рёбер хранится, но нигде не используется; snapshot её теряет
- Severity: P1 (visual/GPS accuracy)
- Evidence: `city_map.py:250-251` сохраняет `edge["geometry"]`; `model.py:88-90` `edge_geometry` возвращает только `[from_node, to_node]`; `plows.py:105` и `loading.py:25-26` используют только `edge_geometry`; `snapshot.py:73-74` `_GRAPH_FIELDS` не включает `geometry`; `match.py:74-75` строит кандидатов по прямым `from_node -> to_node`.
- Symptom: изогнутые городские дороги рисуются и матчатся как прямые отрезки между узлами; валики сдвигаются от реальной оси.
- Impact: визуально неверные маршруты; GPS-матчинг на изогнутых улицах даёт ложные/пропущенные проходы.
- Fix: polyline-aware `Problem.edge_geometry` + `offset_right` для полилиний; включать `geometry` в snapshot graph (или явно документировать, что матчинг вершинный); тест на кривом ребре.
- Verify: план для city-ребра с 3+ точками содержит изогнутую геометрию; snapshot graph её сохраняет.

#### F-10 — GPS-матчер `O(points × edges)` — минуты/часы на городском графе
- Severity: P1 (performance)
- Evidence: `match.py:31-43` перебирает все `edges` для каждой точки; `:74-80` — по всем точкам; нет пространственного индекса. Замер: 81 508 рёбер, 100 точек -> **6.55 с**; экстраполяция на смену ~28 800 точек -> ~30 мин на одну смену.
- Impact: аналитика полного города практически не работает в интерактиве; demo на маленьком графе маскирует проблему.
- Fix: bbox/grid/R-tree индекс рёбер; предфильтр по радиусу; benchmark-тест с бюджетом; при необходимости — batch/numexpr.
- Verify: тот же сценарий 100 точек < 0.5 с; 10k точек — приемлемое время, тест не деградирует.

#### F-11 — `compare.py` может путать задания между версиями снимка
- Severity: P1 (audit correctness)
- Evidence: `compare.py:33` — единый `used = set()`; `:42` — кандидаты из активной версии, но фильтр `s["step_id"] not in used`; `step_id` — порядковый `vehicle/Sxxx` (`snapshot.py:160-161`) и переиспользуется при перевыдаче.
- Symptom: проход из версии A помечает `П-01/S003`; в версии B тот же ordinal относится к другому ребру -> кандидат ложно исключён, появляется ложный `missing_pass` или пропускается `late`.
- Impact: аудит перевыдач и калибровка получают ложные события.
- Fix: ключ использования — `(plan_version_id, task_id)` или `(vehicle_id, task_id, start_utc)`, а не только ordinal `step_id`; тест с двумя версиями и коллизией ordinal.
- Verify: regression-тест `test_compare_regressions.py` с перевыдачей и одинаковым ordinal.

#### F-12 — HGS-адаптер ломается на не-ASCII путях Windows
- Severity: P1 (Windows robustness)
- Evidence: `hgs/core/README.md:22` — «Windows file paths with non-ANSI chars unsupported (use `-`)»; `hgs_plows.py:273-281` создаёт `tempfile.mkdtemp()` (обычно `C:\Users\<имя>\AppData\Local\Temp`) и передаёт путь аргументом.
- Symptom: у пользователя с кириллическим именем профиля HGS не открывает `in.json`/`out.json`.
- Impact: обязательный движок не работает на типичной русской Windows-машине.
- Fix: использовать stdin/stdout (`hgs - -`) через `subprocess.run(input=json_bytes, capture_output=True)`; либо ASCII-short temp (`C:\hgs_tmp`) с fallback; тест на путь с не-ASCII.
- Verify: HGS-вызов с профилем, содержащим кириллицу, успешен.

#### F-13 — `analytics/web.py`: потоконебезопасный SQLite, XSS, фиктивный GPS-import
- Severity: P1 (local pilot hardening)
- Evidence: `protocol.py:72-77` — `sqlite3.connect(..., check_same_thread=False)`; `web.py:95-98` — `ThreadingHTTPServer` без lock; `web.py:15` — `INDEX_HTML` вставляет `s` (shift id) в `innerHTML` без escape; `web.py:77-79` — `/gps-imports` возвращает `accepted`, ничего не импортируя; `web.py:38` — путь shift берётся из percent-encoded URL без `unquote`.
- Impact: гонки/`database is locked` при двух операторах; stored XSS через shift_id; ложное ощущение, что GPS загружен.
- Fix: соединение на запрос или общий `Lock`; `escapeHtml`/`textContent` для shift id; реализовать импорт или вернуть 501; `unquote` пути; тест на два параллельных review.
- Verify: параллельные PATCH не падают; shift_id с `<img onerror=...>` не исполняется; `/gps-imports` либо работает, либо 501.

#### F-14 — `web-site` рисует все рёбра в SVG: городской граф подвесит вкладку
- Severity: P1 (UX/performance)
- Evidence: `web-site/js/map.js:87-113` — по одному `<line>` на ребро; `plan.js:386-399` — по элементу на каждый сегмент таймлайна; ограничений/упрощения нет.
- Symptom: импорт `input.json` с 81k рёбер -> 81k DOM-узлов + десятки тысяч сегментов; вкладка зависает.
- Impact: городской сценарий в web-интерфейсе неработоспособен; demo на 28 рёбрах скрывает проблему.
- Fix: canvas/WebGL слой для базового графа, viewport-culling, LOD/simplification, лимит с предупреждением; тест с большим синтетическим графом.
- Verify: 81k рёбер открываются за приемлемое время или показывается предупреждение с выбором bbox.

### P2 — поддерживаемость, документация, покрытие

#### F-15 — Два пакета `analytics` с разным смыслом
- Severity: P2
- Evidence: `shiftplan/analytics/__init__.py` — только docstring (генератор/демо); `shiftplan/shiftplan/analytics/__init__.py` — библиотека GPS/протоколов; `demo.py:15` — `from analytics import simulate`; `simulate.py:58` — `sys.path` hack; `test_demo.py:1` — `from analytics.demo import ...`.
- Impact: `python -m analytics.simulate` работает только из `shiftplan/`; IDE/импорты путаются; упаковка невозможна без переименования.
- Fix: переименовать верхний пакет в `shiftplan/simulator` (или `tools/`), либо сделать полноценный namespace с `__main__.py`; убрать `sys.path` hack.
- Verify: `python -m shiftplan.simulator --help` из корня; тесты без PYTHONPATH.
- Статус: закрыто. Устанавливается только пакет `shiftplan`
  (`pyproject.toml`: `packages = ["shiftplan", ...]`, без `py-modules`);
  `analytics`, `xlsx_io` и `make_input` остались обёртками в дереве исходников
  и больше не занимают общие имена в site-packages. `xlsx_io` переехал в
  `shiftplan.xlsx_io`, `python -m analytics.simulate` работает из
  `backend/shiftplan`.

#### F-16 — Устаревшие/битые фрагменты документации
- Severity: P2
- Evidence:
  - `web-site/README.md:42` и `:75` ссылаются на `.web-site-checkout/CONTRACT.md` и `.web-site-checkout/shiftplan` — таких путей нет.
  - `web-site/README.md:89` — `xlsx_io.export(xlsx_io.import_xlsx('demo_input.xlsx'), 'input.json')`: `import_xlsx` возвращает 0 и требует второй путь; пример нерабочий.
  - `README.md:3` — ветка `algorithm/snow-routing`; `WORKLOG.md:3` — интеграционная ветка.
  - `shiftplan/shiftplan/plows.py:2-8` — docstring утверждает, что HGS-бинарника нет; README делает HGS движком по умолчанию.
  - `CITY_MAP.md` описывает корневой `city_map.py`, а `START_HERE.md:54` — модуль `shiftplan.city_map`; реализации различаются (см. F-02/F-06).
- Impact: новые участники выполняют нерабочие команды; документация противоречит коду.
- Fix: единый «source of truth» по entry points; удалить `.web-site-checkout`-упоминания; исправить пример xlsx; обновить докстринги.
- Verify: все команды из README/START_HERE выполняются на чистом checkout (CI smoke).

#### F-17 — Мёртвый код
- Severity: P2
- Evidence: `hgs_plows.py:107-123` `travel_matrix` (не вызывается); `plows.py:33` `PlowTask.tid` (не читается); `analytics/demo.py:133-145` `_plan_variant_metrics` (не вызывается); `xlsx_io.py:104-107` первая `missing` перезаписывается.
- Impact: ложное ощущение покрытия; лишние O(N²) Dijkstra-функции.
- Fix: удалить или использовать; `ruff`/`vulture` в CI.
- Verify: `ruff check` без unused; grep по именам пуст.

#### F-18 — CI не проверяет web-site, корневой city_map и snapshot city
- Severity: P2
- Evidence: `.github/workflows/ci.yml:8-45` — HGS; `:47-84` — shiftplan pytest + CLI; нет job для `web-site/test/*.js`, `city_map.py` (root), city -> snapshot, Python 3.10/3.12 matrix, lint.
- Impact: регрессии F-02/F-05/F-14 не ловятся.
- Fix: добавить jobs `web`, `city`, `lint`, `python-matrix`; smoke-команды из README.
- Verify: PR с поломкой city_map JS падает в CI.

#### F-19 — Размер репозитория и generated-артефакты
- Severity: P2
- Evidence: `graph_city_data.js` — 51 654.6 KB; `web-site/js/data-demo.js` — 491.5 KB; корневой `index.html` грузит 52 МБ синхронно (`index.html:40`).
- Impact: медленный clone/checkout, большой diff, память браузера; 52 МБ в обычном git плохо сжимается.
- Fix: Git LFS/артефакт релиза/генерация по команде; для `data-demo` — отдельный файл или fetch; документировать.
- Verify: repo size/CI checkout time; приложение работает без изменения UX.

#### F-20 — Мелкие ошибки сообщений/порядка операций
- Severity: P2
- Evidence: `snapshot.py:127-128` сообщает `meta.issued_at_utc`, хотя это CLI-аргумент; `cli.py:77-97` пишет план до проверки snapshot; `hgs.cpp:864-867` при `time_limit_s <= 0` возвращает пустые маршруты со `status=ok` (ошибка всплывёт позже в decode); `hgs_plows.py:344` `svc_by_tid[tid][pid]` может дать `KeyError` вместо `HgsValidationError`; `plan.py:138` `shift_s` берёт только первый плуг.
- Impact: неверная диагностика, частичные файлы, непонятные падения.
- Fix: исправить текст, валидировать `time_limit_s > 0`, оборачивать доступ к svc, писать план после snapshot (temp+rename), собирать `shift_s` из всех машин/меты.
- Verify: negative-тесты на `--hgs-time-limit 0`, snapshot с битой метой, разные смены плугов.

#### F-21 — Семантика `truck.shift_end_s` не определена
- Severity: P2 (model clarity)
- Evidence: `loading.py:104-172` проверяет только `loader.shift_end_s`; `tr["veh"]["shift_end_s"]` не используется; `make_input.py:117-126` задаёт его для самосвалов; `README.md:80` говорит «самосвалы без финиша».
- Impact: либо данные входа игнорируются (баг), либо контракт вводит в заблуждение; при реальном парке с разными сменами план оптимистичен.
- Fix: либо явно удалить `shift_end_s` у trucks из контракта/примеров, либо учитывать его в цикле погрузки и метриках; тест.
- Verify: truck с ранним `shift_end_s` не получает рейсы после конца смены (или поле удалено из контракта).

#### F-22 — Нет фиксации зависимостей/упаковки
- Severity: P2
- Evidence: нет `pyproject.toml`, `requirements.txt`, `pytest.ini`, `conftest.py`; CI ставит `pip install pytest openpyxl` без версий (`.github/workflows/ci.yml:73`).
- Impact: «зелёный» CI может сломаться от нового pytest/openpyxl; нет единой команды установки.
- Fix: `pyproject.toml` с `requires-python`, optional-deps `test/excel`, `[tool.pytest.ini_options]`, lock/constraints; README — `pip install -e .[test,excel]`.
- Verify: чистая установка по README; CI использует lock.

#### F-23 — Пробелы покрытия
- Severity: P2
- Evidence: тесты есть для pipeline/router/loading/snapshot/GPS/protocol/city (SWGI), но нет тестов на: JS-обёртку city_map (F-02), city -> snapshot (F-05), Excel `calibration_profile` (F-07), generic `--map` в simulate (F-08), кривую геометрию (F-09), benchmark матчера (F-10), коллизию step_id (F-11), web API concurrency/XSS (F-13), Python 3.10 `Z` (F-04), root `city_map.py` (F-06).
- Impact: дефекты выше не видны в CI.
- Fix: добавить перечисленные regression-тесты в рамках T-02/T-04/T-05/T-06/T-07/T-09/T-10/T-11/T-12.
- Verify: coverage отчёта по критичным модулям; каждый F-xx имеет тест или явное решение «не будем».

### Сильные стороны (чтобы не потерять при рефакторинге)

- HGS не подменяется stub и не откатывается молча: `hgs_plows.resolve_hgs_binary` + явные `HgsError`/`HgsBinaryNotFoundError`.
- Пост-валидация HGS (`decode_routes`) независимо пересчитывает времена, проверяет «каждая задача ровно один раз», исполнителя и достижимость.
- Компактные матрицы (`compact_travel_matrix`, `one_to_many`) — правильное решение для 39k узлов.
- Snapshot: версии, стабильные `step_id`, назначения, idempotent reissue, `validate_store`.
- GPS import: идемпотентность по `(shift_id, config_hash, sha256)`, сохранение сырых байт, явные состояния `accepted/duplicate/conflict/invalid/unassigned`.
- Протокол оператора: версии + optimistic locking (`ConflictError`), аудит и экспорт.
- Калибровка: holdout целыми сменами, консервативные пороги, approve/rollback.
- Web: без CDN/сборки, экранирование HTML, CSV-инъекции нейтрализуются, DOM-тесты.
- Понятные контракты `CONTRACT.md`/`SPEC.md`, синтетические данные помечены.

---

## 4. Backlog задач

Статусы: `pending` по умолчанию. Приоритеты: P0 (блокер), P1 (важно), P2 (улучшение).  
Формат задачи: цель -> файлы -> acceptance -> проверка.

### 4.1 Сводная таблица

| ID | Pri | Область | Задача | Findings |
|---|---|---|---|---|
| T-01 | P0 | Security | Ротировать ключ Polza и убрать секрет из `opencode.json` | F-01 |
| T-02 | P0 | City map | Один канонический city_map с JS-обёрткой + docs + тест | F-02, F-06, F-23 |
| T-03 | P0 | Tests | Сделать HGS-зависимые тесты skip/fixture, зелёный прогон без бинарника | F-03 |
| T-04 | P0 | Compat | Починить `Z`-время для Python 3.10 (или поднять требование до 3.11) | F-04 |
| T-05 | P0 | City -> snapshot | Пробрасывать `zone/tz/scale_start_utc`, атомарная запись плана | F-05, F-20 |
| T-06 | P1 | Excel | Сохранять `calibration_profile` (и решить судьбу `geometry`) в roundtrip | F-07 |
| T-07 | P1 | Simulator | Параметризовать target edges вместо demo `E1/E2/I1/I2` | F-08 |
| T-08 | P1 | Geometry | Использовать polyline-геометрию рёбер в плане/валах/snapshot/матчере | F-09 |
| T-09 | P1 | Performance | Пространственный индекс для `match_track` + benchmark | F-10 |
| T-10 | P1 | Audit | Ключ использования задания — версия+task_id, не ordinal step_id | F-11 |
| T-11 | P1 | Windows | HGS через stdin/stdout или ASCII-short temp; тест с кириллицей | F-12 |
| T-12 | P1 | Web API | Lock/per-request SQLite, escape shift_id, реальный или удалённый `/gps-imports` | F-13 |
| T-13 | P1 | Web UI | Canvas/LOD/culling для больших графов + предупреждение | F-14 |
| T-14 | P2 | Docs | Привести README/START_HERE/CITY_MAP/web-site README к фактическим entry points | F-16 |
| T-15 | P2 | Cleanup | Удалить мёртвый код, включить ruff/vulture | F-17 |
| T-16 | P2 | CI | Добавить web/city/lint/python-3.10 jobs | F-18 |
| T-17 | P2 | Model | Определить `truck.shift_end_s` (учитывать или удалить) | F-21 |
| T-18 | P2 | Packaging | `pyproject.toml`, extras, pytest config, lock | F-22 |
| T-19 | P2 | Data size | Вынести 52 МБ граф в LFS/артефакт/генератор | F-19 |
| T-20 | P2 | Naming | Развести `analytics` (генератор) и `shiftplan.analytics` (библиотека) | F-15 |

### 4.2 Детальные карточки P0/P1

#### T-01 — Ротировать ключ
- Файлы: `opencode.json` (workspace root, не коммитить), `.gitignore`.
- Шаги: отозвать ключ в Polza; заменить на `{env:POLZA_API_KEY}`; проверить, не попал ли ключ в историю/архивы; при необходимости очистить историю.
- Acceptance: в файлах нет значения ключа (только имя env-переменной); приложение стартует с env-ключом; ключ отозван.
- Проверка: поиск по префиксу ключа Polza в файлах проекта/воркспейса (ожидается 0; значение в отчёте намеренно не приводится).

#### T-02 — Канонический city_map
- Файлы: `city_map.py`, `shiftplan/shiftplan/city_map.py`, `tests/test_city_map.py`, `CITY_MAP.md`, `START_HERE.md`, `README.md`.
- Шаги: вынести `load_city_graph` (JSON + `window.GRAPH_DATA=` + `;`) в один модуль; использовать в CLI и тестах; удалить/тонкий wrapper для корневого скрипта; добавить тест с JS-обёрткой и `--diag`; проверить `city_map_scenario_smoke.json`.
- Acceptance: обе команды (`python city_map.py ...` и `python -m shiftplan.city_map ...`) читают `graph_city_data.js`; тест в CI; docs с одной командой.
- Проверка: см. раздел 2, строки 6-7; ожидается 39 023/81 508/24.

#### T-03 — Тесты без HGS
- Файлы: `shiftplan/tests/conftest.py` (новый), `tests/test_shiftplan.py`, `tests/test_hgs_engine.py`, `tests/test_snapshot.py`, `README.md`, `START_HERE.md`.
- Шаги: session-fixture `hgs_binary` (skip с сообщением); маркер `requires_hgs`; для инвариантных тестов использовать `engine="swgi"` или отдельную фикстуру; `test_default_engine_is_hgs` — skip без бинарника; обновить числа в docs.
- Acceptance: `pytest -q` без HGS -> 0 failed/errors; `-m "not requires_hgs"` зелёный; с HGS -> 89 passed + 1 skip.
- Проверка: запуск в окружении без `hgs/core/build/hgs.exe`.

#### T-04 — Python 3.10 `Z`
- Файлы: `shiftplan/shiftplan/analytics/gps.py`, `snapshot.py`, `match.py` (уже заменяет), `README.md`, `START_HERE.md`, `.github/workflows/ci.yml`.
- Шаги: helper `parse_iso8601` с `replace("Z","+00:00")`; использовать в `gps.parse_timestamp` и `snapshot._parse_utc`; добавить тест с `Z`; матрица CI 3.10/3.12 (или поднять requires-python до 3.11 и обновить docs).
- Acceptance: tracker `valid_from_utc=...Z` и GPS `timestamp=...Z` работают на 3.10; CI matrix зелёный.
- Проверка: `python3.10 -m pytest tests -q`.

#### T-05 — City -> snapshot
- Файлы: `shiftplan/shiftplan/city_map.py`, `CONTRACT.md` §8, `examples/city_map_scenario_smoke.json`, `snapshot.py`, `cli.py`, `tests/test_city_map.py`.
- Шаги: в scenario meta поддержать `zone/tz/scale_start_utc` и пробросить в выходную `meta`; добавить валидацию до записи; в CLI писать план после успешного snapshot (temp+rename) или писать snapshot только по флагу; тест city -> `--snapshot` + `validate_store`.
- Acceptance: city input с `scale_start_utc` даёт валидный snapshot; без поля — понятная ошибка до записи плана.
- Проверка: city smoke + `--snapshot` -> `snapshot written`, `validate_store=True`.

#### T-06 — Excel и калибровка
- Файлы: `shiftplan/xlsx_io.py`, `CONTRACT.md` §2, `tests/test_shiftplan.py`/`test_hgs_engine.py`.
- Шаги: экспорт/импорт `calibration_profile` как JSON-строки (лист `meta` ключ `calibration_profile_json`); при отсутствии — `None`; решить, включать ли `geometry` (отдельный лист или предупреждение); тест: `cost_profile_fingerprint` до/после roundtrip совпадает.
- Acceptance: approved-профиль сохраняется; `snapshot.cost_profile_version` стабилен; docs обновлены.
- Проверка: roundtrip с `meta.calibration_profile` -> поле на месте.

#### T-07 — Target edges для simulate
- Файлы: `shiftplan/analytics/simulate.py`, `analytics/demo.py`, `ANALYTICS.md`, `DEMO.md`.
- Шаги: `--target-edge-ids` / `meta.target_edges`, дефолт `E1/E2/I1/I2` только для demo; если целевых нет — предупреждение и `target_group_obs=0`; тест на входе без demo-ID.
- Acceptance: generic `--map` не молчит; demo воспроизводится; калибровка не получает фиктивную выборку.
- Проверка: `python -m analytics.simulate --map input.json --out ...` с другим графом.

#### T-08 — Геометрия рёбер
- Файлы: `shiftplan/shiftplan/model.py`, `plows.py`, `loading.py`, `snapshot.py`, `analytics/match.py`, `tests/test_city_map.py`.
- Шаги: `edge_geometry` -> полная полилиния (fallback на 2 узла); `offset_right` для полилиний (сдвиг каждого сегмента + стыки); `steps_from_plan` для work/travel — сохранять `edge_ids` (уже); в snapshot graph добавить `geometry` (или отдельный флаг); matcher использовать полилинию для расстояния/проекции; тест на ребре из 3+ точек.
- Acceptance: план и snapshot содержат изогнутую геометрию; матчер не хуже на прямых; визуально совпадает с графом.
- Проверка: city-ребро с `geometry` -> `plan.vehicles[].timeline[].geometry.coordinates.length > 2`.

#### T-09 — Индекс для матчера
- Файлы: `shiftplan/shiftplan/analytics/match.py`, `tests/`.
- Шаги: grid по bbox (клетка ~100–200 м) или R-tree; кандидаты только из клеток в радиусе `match_radius_m`; benchmark на 81k рёбер/100 точек; порог в тесте (например, < 1 с).
- Acceptance: 100 точек < 0.5–1 с; качество матчинга не падает на demo; memory приемлема.
- Проверка: benchmark из раздела 2, строка 13, повторяется в CI (или отдельный perf-job).

#### T-10 — Идентичность заданий в compare
- Файлы: `shiftplan/shiftplan/analytics/compare.py`, `tests/test_compare_regressions.py`.
- Шаги: `used` -> `(plan_version_id, task_id)`; при матчинге брать `s["task_id"]`; для reissue учитывать `effective_from_utc`; тест: две версии с одинаковым ordinal, разные `task_id`.
- Acceptance: нет ложных `missing_pass`/`late` после перевыдачи; старые версии не переписываются.
- Проверка: regression-тест из F-11.

#### T-11 — HGS и пути Windows
- Файлы: `shiftplan/shiftplan/hgs_plows.py`, `hgs/core/README.md`, `tests/test_hgs_engine.py`.
- Шаги: предпочтительный режим `subprocess.run([binary, "-", "-"], input=..., capture_output=True)`; fallback на temp с ASCII-short (`C:\hgs_tmp` / `tempfile` + проверка `isascii`); понятная ошибка; тест с кириллическим `TEMP`.
- Acceptance: HGS работает при не-ASCII `%TEMP%`; таймаут/ошибки по-прежнему понятны.
- Проверка: `SHIFTPLAN_HGS` + `TEMP=C:\Users\Иван\Temp` (виртуально) -> план.

#### T-12 — Web API hardening
- Файлы: `shiftplan/shiftplan/analytics/web.py`, `protocol.py`, `tests/test_protocol.py`.
- Шаги: lock вокруг `ProtocolStore` или connection-per-request; escape shift_id в `INDEX_HTML`; `unquote` пути; `/gps-imports` -> реальный импорт или 501; тест на XSS и параллельные review.
- Acceptance: нет `database is locked` при двух потоках; `<script>` в shift_id не исполняется; API не врёт.
- Проверка: `ThreadingHTTPServer` + 10 параллельных PATCH.

#### T-13 — Большой граф в web-site
- Файлы: `web-site/js/map.js`, `plan.js`, `test/`.
- Шаги: canvas-слой для base graph; culling по viewport; LOD (упрощение линий); предупреждение при > N рёбер; тест с синтетическим 50k графом.
- Acceptance: city input не вешает вкладку; интерактивность сохраняется; demo без регрессий.
- Проверка: node-тест на `setBaseGraph` с 50k рёбер (DOM-мок) и/или ручной smoke.

### 4.3 Порядок выполнения

- **M0 — безопасность и воспроизводимость (P0):** T-01, T-02, T-03, T-04, T-05.
- **M1 — целостность данных и алгоритмы (P1):** T-06, T-07, T-08, T-10.
- **M2 — производительность и UX (P1):** T-09, T-11, T-12, T-13.
- **M3 — поддерживаемость (P2):** T-14…T-20.

Критерий завершения milestone: CI зелёный; тесты без HGS не падают; документация отражает фактические команды; для каждого закрытого F-xx есть regression-тест или запись «не будем делать» с причиной.

---

## 5. Открытые вопросы / решения, которые нужно принять

1. **Канонический city_map:** корневой `city_map.py` или `shiftplan.city_map`? Если пакетный — перенести JS-обёртку; если корневой — убрать модуль и обновить `START_HERE`.
2. **Python 3.10:** поддерживаем реально (чиним `Z`) или поднимаем минимум до 3.11? От этого зависит CI и docs.
3. **Excel как полноценный обмен:** должен ли он сохранять `calibration_profile` и `geometry`? Если нет — явно писать, что snapshot после Excel не воспроизводим.
4. **Геометрия:** план должен следовать кривым дорогам (task T-08) или остаётся vertex-based моделью? Это влияет на UI, GPS и snapshot.
5. **`analytics.simulate --map`:** это универсальный генератор или demo-only? Если универсальный — убрать hardcode `E1/E2/I1/I2`.
6. **Самосвалы:** учитывать `shift_end_s` (T-17) или удалить поле из контракта?
7. **`web.py`:** локальный пилот (достаточно lock + escape) или основа API (нужны auth, CORS, миграции)?
8. **52 МБ граф:** держать в git, LFS или генерировать? Влияет на clone/CI.

---

## 6. Приложение: воспроизведение

Все команды — из корня `Kamchatka-main/`, если не указано иное.  
Python 3.12: `py -3.12` (или полный путь `...\Python312\python.exe`).

```powershell
# 1. Тесты без HGS (ожидаемо: 66 passed, 9 skipped, 1 failed, 14 errors)
cd shiftplan
py -3.12 -m pytest tests -q -rs

# 2. SWGI end-to-end
py -3.12 -m shiftplan.cli input.json out\plan_swgi.json --engine swgi

# 3. Excel -> SWGI
py -3.12 -m shiftplan.cli demo_input.xlsx out\plan_xlsx.json --engine swgi

# 4. Snapshot + validate + идемпотентность
py -3.12 -m shiftplan.cli input.json out\plan_swgi.json --engine swgi --snapshot out\snap.json
py -3.12 -c "import json,sys; sys.path.insert(0,'.'); from shiftplan.snapshot import validate_store; print(validate_store(json.load(open('out/snap.json',encoding='utf-8'))))"

# 5. City: корневой скрипт (работает с graph_city_data.js)
cd ..
py -3.12 city_map.py graph_city_data.js examples\city_map_scenario_smoke.json out\input_city.json --diag out\diag_city.json

# 6. City: модуль (падает на .js — ожидаемый дефект F-02)
cd shiftplan
py -3.12 -m shiftplan.city_map ..\graph_city_data.js ..\examples\city_map_scenario_smoke.json out\input_city2.json

# 7. План по city-входу + snapshot (snapshot падает — F-05)
py -3.12 -m shiftplan.cli ..\out\input_city.json out\plan_city.json --engine swgi --snapshot out\snap_city.json

# 8. GPS import + analyze на примерах
py -3.12 -c "import json,sys; sys.path.insert(0,'.'); from shiftplan.analytics.gps import import_gps,list_points,open_db; from shiftplan.analytics.compare import analyze_shift; snap=json.load(open('examples/snapshot_minimal.json',encoding='utf-8')); rep=import_gps('out/a.sqlite','examples/gps_minimal.csv',shift_id='kamchatka-demo/2026-11-23',trackers='examples/trackers_minimal.csv',snapshot_store=snap); pts=list_points(open_db('out/a.sqlite'),rep['import_id']); print(analyze_shift(pts,snap)['metrics'])"

# 9. Web-site проверки
cd ..\web-site
node test\smoke.js
node test\dom-smoke.js
node test\dom-static.js

# 10. Синтаксис
cd ..
py -3.12 -m compileall -q shiftplan city_map.py hgs\tests
Get-ChildItem web-site\js\*.js | ForEach-Object { node --check $_.FullName }

# 11. HGS harness на stub (не нативный HGS)
py -3.12 hgs\tests\run_tests.py --quick --hgs hgs\tests\stub_solver.py

# 12. Benchmark матчера (81k рёбер, 100 точек; ~6.5 с на этой машине)
py -3.12 -c "import sys,json,time; sys.path.insert(0,'shiftplan'); from shiftplan.analytics.match import match_track; g=json.load(open(r'out/input_city.json',encoding='utf-8')); pts=[{'lat':53.019+1e-4*i,'lon':158.647+1e-4*i,'fix_utc':'2026-11-23T%02d:%02d:00+12:00'%(8+i//60,i%60),'vehicle_id':'p','source_point_id':'P%d'%i,'speed_kmh':10} for i in range(100)]; t=time.time(); r=match_track(pts,g); print('elapsed',round(time.time()-t,2))"
```

Примечание: для нативного HGS нужен C++17 toolchain; в этом окружении `g++`, `cmake` и MSVC C++ не найдены, поэтому проверялся только stub-harness.

---

## 7. Быстрая карта файлов для навигации

| Файл | Зачем открывать |
|---|---|
| `README.md`, `START_HERE.md` | официальные entry points и ограничения |
| `CONTRACT.md` | §1 вход, §2 Excel, §3 выход, §4 HGS, §7 snapshot, §8 city |
| `hgs/SPEC.md` | контракт HGS (единственный источник для C++) |
| `shiftplan/shiftplan/plan.py` | сборка плана и метрик |
| `shiftplan/shiftplan/hgs_plows.py` | адаптер HGS, матрицы, валидация |
| `shiftplan/shiftplan/snapshot.py` | версии, fingerprint, assignments |
| `shiftplan/shiftplan/city_map.py` | city -> input (пакетная копия) |
| `city_map.py` | city -> input (корневая копия, JS) |
| `shiftplan/shiftplan/analytics/gps.py` | импорт GPS и SQLite |
| `shiftplan/shiftplan/analytics/match.py` | GPS -> рёбра (узкое место) |
| `shiftplan/shiftplan/analytics/compare.py` | события план vs факт |
| `shiftplan/shiftplan/analytics/calibration.py` | профили калибровки |
| `shiftplan/analytics/simulate.py` | генератор смен (hardcoded targets) |
| `shiftplan/analytics/demo.py` | сквозное демо |
| `web-site/js/plan.js` | UI планирования |
| `web-site/js/analytics.js` | UI анализа GPS |
| `web-site/js/map.js` | SVG-карта (риск 81k рёбер) |
| `index.html` | canvas-просмотрщик графа (52 МБ) |
| `.github/workflows/ci.yml` | что реально проверяется |

---

## 8. Журнал анализа (что и как проверялось)

- Прочитаны все ключевые модули `shiftplan/`, `hgs/`, `web-site/`, документация и CI.
- Запущены: pytest, SWGI CLI (JSON/Excel), snapshot + validate, city_map (root/package), city plan, GPS import/match/compare, node-тесты, compileall, `node --check`, HGS stub-harness, benchmark матчера, Excel roundtrip, проверка `fromisoformat` на Python 3.9/3.11.
- Не изменялся код проекта; создан только этот файл.
- Если в будущем меняются контракты — сначала обновлять этот файл (разделы 1.5, 3, 4), затем код/тесты.
