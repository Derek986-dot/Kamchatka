# Архитектура Снегоплана

Статус: рабочая сборка после разбиения на `data/` + `backend/` + `frontend/`.
Цель этого слоя — чтобы продукт запускался и компоненты общались; точечные
исправления алгоритмов/данных идут отдельно (см. `docs/PROJECT_ANALYSIS.md`).

## 1. Принципы

1. **Данные отдельно от кода.** `data/` — входные карты, сценарии и примеры.
   Код не пишет туда результаты (кроме явных утилит экспорта).
2. **Backend владеет расчётом.** Планирование, city-адаптер, Excel, аналитика,
   snapshot — только backend. Frontend не запускает HGS и не считает маршруты.
3. **Один HTTP-контракт.** Frontend общается с backend только через `/api/*`
   (`docs/API.md`), а не через файловые пути.
4. **Файловые контракты сохранены.** `input.json` / `plan.json` / snapshot /
   GPS CSV остаются валидными и для CLI, и для API.
5. **Никакого молчаливого fallback HGS.** Если запрошен `engine=hgs`, а
   бинарника нет — 422 и инструкция. `engine=swgi` — явный выбор (и дефолт API,
   чтобы продукт работал без C++ toolchain).
6. **Локальность.** API слушает `127.0.0.1`, без auth; это пилот, не интернет.

## 2. Структура

```text
Kamchatka-main/
├── data/                     читаемые данные, не код
│   ├── maps/                 городской граф и светофоры
│   └── examples/             input.json, demo_input.xlsx, GPS, snapshot, сценарий
│
├── backend/
│   ├── api/
│   │   └── server.py         HTTP API + раздача frontend/data
│   ├── shiftplan/            Python-конвейер (пакет shiftplan)
│   │   ├── shiftplan/        model/router/plows/hgs_plows/loading/plan/snapshot
│   │   │   └── analytics/    GPS import, match, compare, protocol, calibration, web
│   │   ├── analytics/        генератор смен (simulate.py) и сквозное демо
│   │   ├── tests/            pytest
│   │   ├── xlsx_io.py
│   │   └── make_input.py
│   ├── city_map.py           тонкий CLI к shiftplan/city_graph.py
│   └── hgs/                  C++17 HGS (core) + harness
│
├── frontend/
│   ├── index.html            диспетчерская панель
│   ├── city-map.html         canvas-просмотрщик городского графа
│   ├── city-map-worker.js    загрузка/разбор карты в Web Worker
│   ├── js/                   util/gps/map/api/plan/analytics/app + demo data
│   ├── css/
│   └── test/                 node smoke/dom tests
│
├── docs/
│   ├── ARCHITECTURE.md       этот файл
│   ├── API.md                HTTP-контракт
│   ├── PROJECT_ANALYSIS.md   исторический аудит и backlog
│   └── legacy/               старые README/CONTRACT/START_HERE и т.п.
└── .github/workflows/ci.yml
```

## 3. Компоненты и ответственность

### 3.1 `data/`

- `maps/graph_city_data.js` — 39 023 узла / 81 510 дуг (формат `window.GRAPH_DATA=`).
- `maps/signals_osm.js`, `maps/signals_ksodd.js` — светофоры (точки/адреса).
- `examples/input.json` — синтетический вход планировщика.
- `examples/demo_input.xlsx` — тот же вход в Excel.
- `examples/city_map_scenario_smoke.json` — сценарий для city-адаптера.
- `examples/gps_minimal.csv`, `trackers_minimal.csv` — GPS и привязка трекеров.
- `examples/snapshot_minimal.json` — пример снимка плана.

Типы и схемы: `data/README.md`. Данные read-only для backend; результат
планирования пишется в `backend/shiftplan/out/` или возвращается по API.

### 3.2 `backend/shiftplan` — конвейер

| Модуль | Вход | Выход | Ответственность |
|---|---|---|---|
| `model.Problem` | `input.json` (dict) | объект Problem | индексация графа, парк, скорости, проходы |
| `router.Router` | Problem, ширина/скорость | времена/пути | Dijkstra, светофоры, габариты |
| `plows.build_tasks` | Problem | `(edge, pass, eff_width)` | декомпозиция по ширине |
| `plows.plan_plows` | tasks, routers | routes + sim | SWGI (без HGS) |
| `hgs_plows.plan_plows_hgs` | tasks, routers | routes + sim | адаптер HGS, компактные матрицы, валидация |
| `loading.make_windrows` | routes | windrows, road_events | валы после проходов |
| `loading.simulate_loading` | windrows | loads, таймлайны, leftovers | погрузчик/самосвалы/полигон |
| `plan.build_plan` | Problem, engine | `plan.json` (dict) | сводка, метрики, геометрия |
| `snapshot.*` | Problem, plan | snapshot store | версии, шаги, назначения |
| `city_map` | graph + scenario | `input.json` | city -> контракт входа |
| `xlsx_io` | JSON/XLSX | XLSX/JSON | Excel-обмен |
| `analytics/*` | GPS/plan/snapshot | SQLite/events/profile | импорт, матчинг, аудит, калибровка |

Типы входа/выхода: `backend/README.md` (сводно) и `docs/API.md` (HTTP).
Детальный файловый контракт — `docs/legacy/CONTRACT.md`.

### 3.3 `backend/hgs` — C++ solver

- CLI: `hgs input.json output.json` (`-` = stdin/stdout).
- Контракт: `backend/hgs/SPEC.md`.
- Не знает про снег/карту: только задачи, машины, матрицы, objective.
- Python-адаптер (`hgs_plows.py`) строит компактные матрицы и валидирует выход.
- Разрешение бинарника: `--hgs` → `SHIFTPLAN_HGS` → `PATH` →
  `backend/hgs/core/build/hgs[.exe]`.

### 3.4 `backend/api` — HTTP-слой

`backend/api/server.py` — stdlib `ThreadingHTTPServer`:

- отдаёт `frontend/` (`/`, `/js/...`, `/css/...`, `/city-map.html`);
- отдаёт `data/` (`/data/...`) для city-map;
- JSON API: `/api/health`, `/api/maps`, `/api/examples`, `/api/plan`,
  `/api/city/adapt`;
- планирование сериализуется `PLAN_LOCK` (CPU-тяжёлое);
- CORS `*` для локальной разработки;
- лимит тела 64 MiB;
- ошибки: `{ok:false,error:{message,details}}` + HTTP-код.

Полный контракт: `docs/API.md`.

### 3.5 `frontend` — статический UI

- `index.html` — две вкладки: «Планирование» и «Анализ».
- `city-map.html` — отдельный canvas-просмотрщик городского графа.
- `js/api.js` — клиент `/api/*`.
- `js/plan.js` — импорт `input.json`/`plan.json`, вызов `POST /api/plan` по
  кнопке «Построить маршруты», таймлайны, диагностика, маршрутный лист.
- `js/analytics.js` — GPS CSV/JSON, демотреки, пометки в `localStorage`.
- `js/map.js` — SVG-карта (pan/zoom, слои).
- `js/data-demo.js` — встроенный демо-вход/план (офлайн).

Frontend работает и без backend (`file://`) как просмотрщик; при `http(s)`
показывает статус backend и умеет считать план через API.

## 4. Потоки

### 4.1 Планирование через UI

```text
Browser (frontend)
  [Импорт input.json] ──────────────┐
  [Построить маршруты]              │
        │                           │
        │ POST /api/plan {input}    │
        v                           │
backend/api/server.py               │
        │                           │
        v                           │
shiftplan.model.Problem             │
        │                           │
        v                           │
shiftplan.plan.build_plan ──> hgs_plows (HGS)  или  plows (SWGI)
        │                           │
        v                           │
plan.json (dict) <──────────────────┘
        │
        v
frontend.plan.importPlanJson -> таймлайны/карта/диагностика
```

### 4.2 City -> план

```text
data/maps/graph_city_data.js + data/examples/city_map_scenario_smoke.json
        │
        v
backend/city_map.py  (load_city_graph + build_shiftplan_input)
        │
        v
input.json ──> backend/shiftplan (CLI или POST /api/plan)
        │
        v
plan.json
```

City-адаптер не считает маршруты; он только приводит граф к контракту входа.

### 4.3 GPS-аналитика

```text
GPS CSV/JSON + trackers.csv + snapshot.json
        │
        v
shiftplan.analytics.gps.import_gps -> SQLite
        │
        v
match.match_track -> compare.compare_plan -> protocol.ProtocolStore
        │
        v
calibration.fit_profile / approve_profile
        │
        v
локальный dashboard (shiftplan.analytics.web) или JSON
```

## 5. Контракты и типы (сводка)

| Артефакт | Тип | Где описан |
|---|---|---|
| `input.json` | объект: `meta/nodes/edges/traffic_lights/load_points/dump/vehicles` | `data/README.md`, `docs/legacy/CONTRACT.md` §1 |
| `plan.json` | объект: `meta/unreachable/road_events/windrows/leftovers/loads/vehicles/metrics` | `backend/README.md`, §3 |
| Excel | листы `meta/nodes/edges/traffic_lights/load_points/dump/dump_polygon/plows/loaders/trucks` | `data/README.md` |
| snapshot | `shiftplan-snapshot-store/1`: `zone/graph/versions[]` | `backend/README.md`, §7 |
| GPS CSV | `tracker_id,timestamp,lat,lon` + опции | `data/README.md`, `GPS_CSV.md` |
| HGS instance/result | `classes/tasks/vehicles/objective/params` -> `status/routes/...` | `backend/hgs/SPEC.md` |
| HTTP API | JSON-объекты по endpoint | `docs/API.md` |
| city graph | `nodes[{id,lon,lat}]`, `edges[{id,u,v,width_m,length_m,...}]` | `data/README.md` |
| city scenario | `meta/vehicles/dump/load_points/traffic_lights/required` | `data/README.md` |

## 6. Выбор движка

- API: `default_engine` = `SHIFTPLAN_API_ENGINE` или `swgi`.
- Запрос `POST /api/plan` может явно указать `"engine":"hgs"`.
- `hgs` без бинарника -> HTTP 422, сообщение с командой сборки.
- CLI: `--engine hgs` (по умолчанию) / `--engine swgi`.
- Snapshot/аналитика ожидают движок, которым реально считали; поле `engine`
  фиксируется в снимке.

## 7. Ошибки и статусы API

| Код | Когда |
|---|---|
| 200 | успех |
| 204 | CORS preflight |
| 400 | невалидный JSON/поля/сценарий, ошибка расчёта по данным |
| 404 | неизвестный endpoint/файл |
| 413 | тело > 64 MiB |
| 422 | запрошен HGS, но бинарник не найден; ошибки валидации движка |
| 502 | HGS запустился и вернул ошибку |
| 500 | непредвиденная ошибка |

Формат ошибки: `{"ok": false, "error": {"message": "...", "details": ...}}`.

## 8. Безопасность и конкурентность

- API локальный (`127.0.0.1`), без аутентификации; не публиковать наружу.
- Статика ограничена `_safe_join` (не выйти за `frontend/`/`data/`).
- Планирование под глобальным `PLAN_LOCK` (один CPU-тяжёлый расчёт за раз).
- SQLite-аналитика (`analytics/web.py`) — отдельный локальный пилот; см. F-13
  в `docs/PROJECT_ANALYSIS.md` (потокобезопасность требует доработки).
- Секреты не хранить в репозитории; ключ в `opencode.json` берётся из
  env-переменной `POLZA_API_KEY`; старый ключ подлежит отзыву (F-01).

## 9. Решения (ADR-кратко)

1. **stdlib-only API** вместо Flask/FastAPI — ноль зависимостей, быстрый старт;
   при росте API можно заменить на FastAPI без изменения контракта.
2. **SWGI по умолчанию в API** — продукт должен запускаться без C++ toolchain;
   HGS остаётся основным движком для качества и включается явно.
3. **Файловые контракты не ломаем** — CLI, Excel, snapshot, GPS остаются
   совместимыми; API — дополнительный слой.
4. **`data/` read-only** — все производные артефакты в `backend/shiftplan/out/`
   или в ответе API.
5. **Старый `shiftplan` пакет сохранён** под `backend/shiftplan`, чтобы не
   переписывать ~180 тестов и импорты; рефакторинг — точечно (см. backlog).

## 10. Известный технический долг

См. `docs/PROJECT_ANALYSIS.md` (F-01…F-23). Для текущей сборки важны:

Закрыто в 0.1.0: F-02/F-06 (один `city_graph.py`), F-03 (skip без HGS),
F-04 (`Z`-время), F-05 (city → snapshot), F-07 (Excel сохраняет калибровку),
F-09/F-10 в плане/снимке/матчере (полилинии + пространственный индекс),
F-19 (граф в Git LFS). Остаётся:

- F-01: ключ Polza ждёт отзыва/ротации (в конфиге уже только env).
- F-09 (остаток): Excel не переносит `geometry` рёбер.
- F-13/F-14: `analytics/web.py` (потоки/XSS/импорт) и SVG-карта основного UI
  для 81k рёбер (`WEB-08`, `WEB-05`); `city-map.html` уже на canvas + worker.
- F-16…F-18: документация/линт/полнота CI (`WEB-09`, `WEB-10`, `WEB-11`).

## 11. Как расширять

- Новый endpoint: добавить в `backend/api/server.py` (`_api_get`/`_api_post`) +
  описать в `docs/API.md` + клиент в `frontend/js/api.js` при необходимости.
- Новый городской сценарий: положить в `data/examples/`, не менять код.
- Новая карта: положить в `data/maps/`, `GET /api/maps` увидит её.
- Новый движок: реализовать в `backend/shiftplan` и выбрать через
  `engine`/CLI, не трогая frontend.
- Новый UI-экран: отдельный `frontend/*.html` + ссылка в шапке; backend не
  обязателен, если страница только читает данные.
