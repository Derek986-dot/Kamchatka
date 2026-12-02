# Архитектура Снегоплана

Статус: рабочая сборка после перевода на единый пакет `src/shiftplan/` и
FastAPI; legacy `backend/`, `frontend/` и `legacy_server.py` удалены (W5c).

## 1. Принципы

1. **Данные отдельно от кода.** `data/` — входные карты, сценарии и примеры.
   Код не пишет туда результаты (кроме явных утилит экспорта).
2. **Backend владеет расчётом.** Планирование, city-адаптер, Excel, аналитика,
   snapshot — только backend. SPA не запускает HGS и не считает маршруты.
3. **Один HTTP-контракт.** SPA общается с backend только через `/api/*`
   (`docs/API.md`, `docs/openapi.json`), а не через файловые пути.
4. **Файловые контракты сохранены.** `input.json` / `plan.json` / snapshot /
   GPS CSV остаются валидными и для CLI, и для API.
5. **Никакого молчаливого fallback HGS.** Если запрошен `engine=hgs`, а
   бинарника нет — `422` и инструкция. `engine=swgi` — явный выбор (и дефолт
   API, чтобы продукт работал без C++ toolchain).
6. **Локальность.** API слушает `127.0.0.1`, без auth; это пилот, не интернет.

## 2. Структура

```text
Kamchatka/
├── data/                     читаемые данные, не код
│   ├── maps/                 городской граф, светофоры
│   ├── examples/             input.json, demo_input.xlsx, GPS, snapshot, сценарий
│   └── tiles/                кэш тайлов карты (опционально)
│
├── src/shiftplan/
│   ├── api/                  FastAPI-приложение (единственный HTTP-слой)
│   │   ├── app.py            create_app, middleware (CORS/лимит/guard/request-id)
│   │   ├── errors.py         единый конверт ошибок TZ 4.3
│   │   ├── security.py       локальные origin, write-guard
│   │   ├── health.py         GET /api/health
│   │   ├── deps.py           DI: Settings, request_id
│   │   └── routers/          catalog / maps / plans
│   ├── core/                 Settings (pydantic-settings), timeutil
│   ├── domain/               конвейер: model/router/plows/loading/city_map/
│   │                         city_graph/policy/quality/snapshot
│   ├── engines/              hgs_cpp (адаптер к native/hgs)
│   ├── services/             api_logic (HTTP-free логика ручек), demo, excel,
│   │                         hgs_district
│   ├── analytics/            GPS import, match, compare, protocol,
│   │                         calibration, operator dashboard (web.py, T4.5)
│   ├── simulator/            генератор смен (simulate.py) и сквозное демо
│   ├── plan.py               build_plan: сборка plan.json
│   ├── cli.py                CLI (serve / plan / …) на Typer
│   └── console.py            UTF-8 stdio
│
├── native/hgs/               C++17 HGS (core) + harness
│   └── build/hgs[.exe]       собранный бинарник (вне git)
│
├── web/                      React SPA (Vite, MapLibre, Vitest)
│   ├── src/                  App, PlannerPanel, AnalyticsPanel, MapView, api.ts
│   └── dist/                 прод-сборка, раздаётся FastAPI (вне git)
│
├── tests/                    unit / integration / e2e
├── scripts/                  poe-инструменты (build/check/verify)
├── docs/                     документация (этот файл, API, ADR, BLOCKERS)
└── pyproject.toml            пакет, ruff/mypy/pytest/poe
```

## 3. Компоненты и ответственность

### 3.1 `data/`

- `maps/graph_city_data.js` — городской граф (формат `window.GRAPH_DATA=`).
- `maps/signals_*.js` — светофоры (точки/адреса).
- `examples/input.json` — синтетический вход планировщика.
- `examples/demo_input.xlsx` — тот же вход в Excel.
- `examples/city_map_scenario_smoke.json` — сценарий для city-адаптера.
- `examples/gps_minimal.csv`, `trackers_minimal.csv` — GPS и привязка трекеров.
- `examples/snapshot_minimal.json` — пример снимка плана.

Типы и схемы: `data/README.md`. Данные read-only для backend; результат
планирования возвращается по API или пишется в `out/` явными утилитами.

### 3.2 `domain/` — конвейер

| Модуль | Вход | Выход | Ответственность |
|---|---|---|---|
| `domain.model.Problem` | `input.json` (dict) | объект Problem | индексация графа, парк, скорости, проходы |
| `domain.router.Router` | Problem, ширина/скорость | времена/пути | Dijkstra, светофоры, габариты |
| `domain.plows.build_tasks` | Problem | `(edge, pass, eff_width)` | декомпозиция по ширине |
| `domain.plows.plan_plows` | tasks, routers | routes + sim | SWGI (без HGS) |
| `domain.loading.*` | routes | windrows, loads, таймлайны | валы, погрузчик/самосвалы/полигон |
| `plan.build_plan` | Problem, engine | `plan.json` (dict) | сводка, метрики, геометрия |
| `domain.snapshot.*` | Problem, plan | snapshot store | версии, шаги, назначения |
| `domain.city_map` | graph + scenario | `input.json` | city -> контракт входа |
| `services.excel` | JSON/XLSX | XLSX/JSON | Excel-обмен |
| `services.hgs_district` | параметры района | демо-план | компактный district-демо для HGS |

### 3.3 `native/hgs` — C++ solver

- CLI: `hgs input.json output.json` (`-` = stdin/stdout).
- Контракт: `native/hgs/README.md`.
- Не знает про снег/карту: только задачи, машины, матрицы, objective.
- Python-адаптер `engines/hgs_cpp.py` строит компактные матрицы и валидирует выход.
- Разрешение бинарника: `--hgs` → `SHIFTPLAN_HGS` →
  `SNEGOPLAN_HGS_BIN` → `PATH` → `native/hgs/build/hgs[.exe]`.

### 3.4 `api/` — HTTP-слой (FastAPI + uvicorn)

- `create_app(settings)` собирает приложение; схема — `/api/openapi.json`,
  документация — `/api/docs`; снимок проверяется `poe openapi-check`.
- Ручки: `GET /api/health`, `/api/contractors`, `/api/maps[/{name}]`,
  `/api/tiles/{z}/{x}/{y}`, `/api/examples[/{name}]`, `/api/plans/demo`,
  `/api/analytics/demo`; `POST /api/plan`, `/api/plans/build`, `/api/city/adapt`.
- Логика без HTTP — `services/api_logic.py` (валидация, графы, планы, `ApiError`).
- CORS только для локальных origin (`127.0.0.1`/`localhost`/`::1`).
- Write-guard: POST с чужим `Origin` → `403`; локальный `Origin` без
  `application/json` → `415`; без `Origin` — разрешено.
- Тело ограничено `SNEGOPLAN_MAX_BODY_MB` (по умолчанию 32 MiB); полный
  городской граф (`?full=1`, ~53 МБ) режется на 8 MiB с подсказкой про `bbox`.
- Тяжёлые ручки — синхронные (threadpool) под общим семафором
  `services.api_logic.PLAN_SEMAPHORE` (2 одновременных расчёта).
- Статика: собранный SPA из `web/dist/` (`StaticFiles`); если не собран — 503.

Полный контракт: `docs/API.md`.

### 3.5 `web/` — React SPA

- `App.tsx` — вкладки «Планирование» / «Анализ».
- `PlannerPanel` — импорт Excel, сборка демо-плана, движок, таймлайн, KPI.
- `AnalyticsPanel` — импорт GPS, отклонения; при `analytics: null` скрывается.
- `MapView` — MapLibre + bbox-срез городского графа (`fetchGraphBbox`).
- `api.ts` — клиент `/api/*`; типы генерируются из `docs/openapi.json`
  (`web_types_check`).

## 4. Потоки

### 4.1 Планирование через UI

```text
Browser (web/)
  [Импорт Excel / демо] ───────────┐
  [Построить маршруты]             │
        │ POST /api/plan | /api/plans/build
        v                          │
Shiftplan API (FastAPI)            │
        │                          │
        v                          │
domain.model.Problem               │
        │                          │
        v                          │
plan.build_plan ──> engines.hgs_cpp (HGS)  или  domain.plows (SWGI)
        │                          │
        v                          │
plan.json (dict) <─────────────────┘
        │
        v
web/ -> таймлайны/карта/KPI
```

### 4.2 City → план

```text
data/maps/graph_city_data.js + data/examples/city_map_scenario_smoke.json
        │
        v
domain.city_map  (load_city_graph + build_shiftplan_input)
        │
        v
input.json ──> CLI или POST /api/plan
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
analytics.gps.import_gps -> SQLite
        │
        v
match.match_track -> compare.compare_plan -> protocol.ProtocolStore
        │
        v
calibration.fit_profile / approve_profile
        │
        v
operator dashboard (analytics.web, T4.5) или JSON
```

## 5. Контракты и типы (сводка)

| Артефакт | Тип | Где описан |
|---|---|---|
| `input.json` | объект: `meta/nodes/edges/traffic_lights/load_points/dump/vehicles` | `data/README.md`, `docs/legacy/CONTRACT.md` §1 |
| `plan.json` | объект: `meta/unreachable/road_events/windrows/leftovers/loads/vehicles/metrics` | `docs/API.md`, `docs/legacy/CONTRACT.md` |
| Excel | листы `meta/nodes/edges/traffic_lights/load_points/dump/dump_polygon/plows/loaders/trucks` | `data/README.md` |
| snapshot | `shiftplan-snapshot-store/1`: `zone/graph/versions[]` | `docs/legacy/CONTRACT.md` §7 |
| GPS CSV | `tracker_id,timestamp,lat,lon` + опции | `data/README.md`, `GPS_CSV.md` |
| HGS instance/result | `classes/tasks/vehicles/objective/params` -> `status/routes/...` | `native/hgs/README.md` |
| HTTP API | JSON-объекты по endpoint | `docs/API.md`, `docs/openapi.json` |
| city graph | `nodes[{id,lon,lat}]`, `edges[{id,u,v,width_m,length_m,...}]` | `data/README.md` |
| city scenario | `meta/vehicles/dump/load_points/traffic_lights/required` | `data/README.md` |

## 6. Выбор движка

- API: `default_engine` из `SNEGOPLAN_DEFAULT_ENGINE` (по умолчанию `swgi`).
- Запрос `POST /api/plan` может явно указать `"engine":"hgs"`.
- `hgs` без бинарника -> HTTP `422` с командой сборки.
- CLI `serve --engine {swgi,hgs,lns}` задаёт дефолт API.
- Snapshot/аналитика фиксируют движок, которым реально считали.

## 7. Ошибки и статусы API

| Код | Когда |
|---|---|
| 200 | успех |
| 204 | CORS preflight |
| 400 | невалидный JSON/поля/сценарий, ошибка расчёта по данным |
| 403 | POST с чужим `Origin` |
| 404 | неизвестный endpoint/файл |
| 405 | неподдерживаемый метод (с `Allow`) |
| 413 | тело больше лимита / слишком большой граф |
| 415 | POST без `application/json` с локальным `Origin` |
| 422 | запрошен HGS, но бинарник не найден; ошибки валидации движка |
| 502 | HGS запустился и вернул ошибку |
| 500 | непредвиденная ошибка |

Формат ошибки (TZ 4.3):

```json
{"ok": false, "error": {"code": "invalid_request", "message": "...", "details": null, "request_id": "..."}}
```

## 8. Безопасность и конкурентность

- API локальный (`127.0.0.1`), без аутентификации; не публиковать наружу.
- Статика раздаётся `StaticFiles` из `web/dist/` (выход за каталог невозможен).
- Тяжёлое планирование — под `PLAN_SEMAPHORE` (2 одновременных расчёта);
  ручки выполняются в threadpool, event loop не блокируется.
- `analytics/web.py` (операторский дашборд) — отдельный локальный пилот на
  stdlib `http.server`; см. B-09 в `docs/BLOCKERS.md`.
- Секреты не хранить в репозитории; проверяется `poe secrets-check`.

## 9. Решения (ADR-кратко)

1. **FastAPI + uvicorn** вместо самописного `http.server` — OpenAPI, валидация,
   генерация типов для SPA (см. `docs/adr/0004-fastapi.md`).
2. **SWGI по умолчанию в API** — продукт должен запускаться без C++ toolchain;
   HGS остаётся основным движком для качества и включается явно.
3. **Файловые контракты не ломаем** — CLI, Excel, snapshot, GPS остаются
   совместимыми; API — дополнительный слой.
4. **`data/` read-only** — производные артефакты возвращаются по API или
   пишутся в `out/` явными утилитами.
5. **Единый пакет `src/shiftplan/`** — legacy `backend/`/`frontend/` удалены;
   `domain`/`engines`/`services` постепенно типизируются (см.
   `docs/typing-ratchet.md`).

## 10. Известный технический долг

См. `docs/BLOCKERS.md` и `docs/PROJECT_ANALYSIS.md`. Для текущей сборки важны:

- F-01: ключ Polza ждёт отзыва/ротации (в конфиге уже только env).
- F-13/F-14: `analytics/web.py` (потоки/XSS) и производительность карты.
- F-16…F-18: типизация `domain`/`engines`/`services`, глубокая зачистка
  мёртвого кода (`WEB-11`).

## 11. Как расширять

- Новый endpoint: добавить роутер в `src/shiftplan/api/routers/`, логику — в
  `services/api_logic.py`, описать в `docs/API.md`, обновить
  `poe openapi-check`.
- Новый городской сценарий: положить в `data/examples/`, не менять код.
- Новая карта: положить в `data/maps/`, `GET /api/maps` увидит её.
- Новый движок: реализовать в `src/shiftplan/engines/` и выбрать через
  `engine`/CLI, не трогая SPA.
