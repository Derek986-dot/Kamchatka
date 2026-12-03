# Kamchatka / Snegoplan — актуальное ревью и передача проекта

> Обновлено 2026-12-02 (итерация TZ_Snegoplan_v2, WP0–WP6: удалён LNS,
> причины оператора → веса рёбер, чистка репозитория, полная валидация).
> Это единственный актуальный обзор. Предыдущая версия описывала уже удалённые
> `src/shiftplan/legacy_server.py`, `backend/` и `frontend/` и устарела.
>
> Ветка: `remediation/v2-final` (от `remediation/integration`). Изменения
> итерации не закоммичены. Гейты: `poe verify` зелёный, e2e 14/14, coverage
> 68 %, smoke живого сервера пройден; полный pytest — 321 passed.

---

## 0. Как пользоваться этим документом

Агент, которому передают проект, должен прочитать разделы 1–13, чтобы понять
устройство, затем разделы 14–17 (техдолг, инварианты, план). Всё, что помечено
«проверено», реально прогонялось в этом окружении; «не проверено» — гипотеза.

## 1. Что это за продукт (кратко)

«Снегоплан» — локальный пилот для планирования смен снегоуборки в Петропавловске-
Камчатском: маршрутизация плугов по городскому графу, моделирование погрузки
снега погрузчиками и вывоза самосвалами на полигон, снимки (snapshot)
выданных планов, GPS-аналитика «план против факта» и калибровка времени работ.
Пользователь — диспетчер; интерфейс — React SPA; всё работает на localhost,
без аутентификации.

Ключевая бизнес-ценность: по входному сценарию (граф + парк + снег) получить
воспроизводимый план с метриками (валы, рейсы, объёмы, makespan) и показать
его на карте/таймлайне.

## 2. Технологический стек и размер

- Python ≥ 3.10 (активное окружение — `.venv`, Python 3.12). Пакет `snegoplan`.
- Backend: **FastAPI + uvicorn + Pydantic v2 / pydantic-settings**.
- C++17: HGS-солвер в `native/hgs`, отдельный бинарник `native/hgs/build/hgs.exe`.
- Frontend: **React 19 + Vite 8 + TypeScript + MapLibre + @gravity-ui/uikit**,
  тесты Vitest, типы из OpenAPI (`openapi-typescript`).
- Инструменты: ruff, mypy, pytest(+cov), vulture, poethepoet (`poe`), pre-commit.
- Размер: `data/` ~55 МБ (из них `graph_city_data.js` ~51 МБ под Git LFS),
  `src/` ~2.2 МБ, `web/` ~233 МБ с `node_modules`.

## 3. Карта репозитория

```text
Kamchatka/
├── src/shiftplan/                 Python-пакет (единственный backend)
│   ├── api/                       FastAPI-приложение
│   │   ├── app.py                 create_app, middleware, авто-роутинг SPA
│   │   ├── errors.py              конверт ошибок TZ 4.3 + exception handlers
│   │   ├── security.py            LOCAL_HOSTS, is_local_origin, WRITE_METHODS
│   │   ├── health.py              GET /api/health (+ модели EngineStatus/HealthResponse)
│   │   ├── deps.py                DI: get_settings, get_request_id
│   │   └── routers/
│   │       ├── catalog.py         contractors, plans/demo, analytics/demo, examples, city/adapt
│   │       ├── maps.py            maps, maps/{name}, tiles/{z}/{x}/{y}
│   │       └── plans.py           plan, plans/build
│   ├── core/config.py             Settings (SNEGOPLAN_*), REPO_ROOT/DATA_DIR/WEB_DIST_DIR
│   ├── core/timeutil.py           parse_iso8601 (совместимость Z / +hh:mm)
│   ├── domain/                    конвейер: model, router, plows, loading,
│   │                              city_map, city_graph, policy, quality, snapshot
│   ├── engines/hgs_cpp.py         адаптер к native/hgs (компактные матрицы, валидация)
│   ├── services/
│   │   ├── api_logic.py           HTTP-free логика ручек (валидация, графы, планы, ApiError)
│   │   ├── demo.py                генерация демо-артефактов (`python -m shiftplan.services.demo regen`)
│   │   ├── excel.py               импорт/экспорт XLSX (openpyxl)
│   │   └── hgs_district.py        district-демо для HGS (компактное ядро)
│   ├── analytics/                 gps, match, compare, protocol, calibration,
│   │                              policy_learning, workflow, cli, web (operator dashboard)
│   ├── simulator/                 генератор смен (simulate.py, demo.py)
│   ├── plan.py                    build_plan -> plan.json (dict)
│   ├── cli.py                     CLI: `serve` и «input output» расчёт
│   └── console.py                 UTF-8 stdio (кириллица в консоли)
│
├── native/hgs/                    C++17 HGS: main/instance/hgs/json.hpp + tests/
│   └── build/hgs.exe              собранный бинарник (вне git, присутствует локально)
│
├── web/                           React SPA
│   ├── src/App.tsx                вкладки «Планирование» / «Анализ»
│   ├── src/pages/PlannerPanel.tsx импорт Excel, движок, сборка демо-плана, KPI
│   ├── src/pages/AnalyticsPanel.tsx  GPS-импорт, отклонения
│   ├── src/components/{MapView,Timeline,KpiBar}.tsx
│   ├── src/api.ts                 клиент /api/* с таймаутами
│   ├── src/api/generated.ts       типы, сгенерированные из docs/openapi.json
│   ├── src/*.test.ts              Vitest
│   └── dist/                      прод-сборка (вне git), её раздаёт FastAPI
│
├── data/
│   ├── contractors.json           3 подрядчика (mup, dorservice, ip-snegov)
│   ├── maps/graph_city_data.js    городской граф (LFS, ~51 МБ), signals_*.js
│   └── examples/                  input.json, demo_input.xlsx, demo_plan_city.json,
│                                  demo_gps_city.json, gps_minimal.csv, trackers_minimal.csv,
│                                  snapshot_minimal.json, city_map_scenario_smoke.json, city_shift_center.xlsx
│
├── tests/
│   ├── unit/                      31 файл (алгоритмы, аналитика, snapshot, excel, ...)
│   ├── integration/               test_health, test_hgs_district, test_scenarios,
│   │                              test_server_hardening (TestClient)
│   └── e2e/browser_scenarios.cjs  Edge headless e2e (14 проверок)
│
├── scripts/                       build_hgs, hgs_check, bench_engines, web_build,
│                                  web_check, web_types_check, openapi_check,
│                                  check_docs_refs, secrets_check, fetch_tiles,
│                                  fetch_city_map, make_demo_routes, _console
├── docs/                          API/ARCHITECTURE/PRODUCT/RELEASE/BLOCKERS/
│                                  coverage/runbook/typing-ratchet + adr/ + product/ + legacy/
├── pyproject.toml                 зависимости, ruff/mypy/pytest/coverage/vulture, poe
├── vulture_whitelist.py           whitelist для `poe deadcode` (min_confidence=90)
├── .github/workflows/ci.yml       CI = только `uv run poe ...`
├── .gitattributes                 LFS для data/maps/graph_city_data.js
└── PROJECT_REVIEW.md              этот файл
```

## 4. Топология рантайма

- Один процесс uvicorn обслуживает **и** API `/api/*`, **и** собранный SPA из
  `web/dist` (через `StaticFiles`, смонтированный на `/`).
- Если `web/dist/index.html` нет — `GET /` отдаёт `503` с подсказкой собрать SPA
  (страницы legacy больше нет).
- HGS — отдельный процесс (`subprocess`), запускается только при `engine=hgs`.
- Аналитический дашборд оператора (`analytics.web`) — **отдельный** stdlib
  `ThreadingHTTPServer`, не часть продуктового API (см. B-09).

## 5. Сквозные потоки

### 5.1 Демо/районный план (SPA, по умолчанию SWGI)
`POST /api/plans/build {contractor_id, snow_cm, ...}` → `services.api_logic._build_demo_plan`
→ для swgi: `domain.city_map` + `plan.build_plan`; для hgs:
`services.hgs_district.build_district_demo` (компактное ядро) → JSON плана в ответ.

### 5.2 Импорт Excel
`POST /api/plan {xlsx_base64, filename, engine}` или `{input_path}` →
`_input_from_excel` (openpyxl) → `plan.build_plan` → JSON плана.

### 5.3 Карта и тайлы
`GET /api/maps/{name}?format=geojson&bbox=...` → bbox-срез (упрощение линий) для
MapLibre. `?full=1` ограничен 8 МиБ (иначе 413 с подсказкой про bbox).
`GET /api/tiles/{z}/{x}/{y}.png` — прокси/кэш тайлов.

### 5.4 Аналитика (отдельный процесс)
`analytics.gps.import_gps → SQLite → match → compare → protocol → calibration`,
плюс локальный дашборд `analytics.web`.

## 6. HTTP API (фактический, 12 путей)

FastAPI, схема `/api/openapi.json`, Swagger `/api/docs`, ReDoc выключен.
Все пути (метод — эндпоинт):

- `GET /api/health` — статус/движки/Excel/UI/graph/max_body_mb.
- `GET /api/contractors` — список подрядчиков из `data/contractors.json`.
- `GET /api/plans/demo` — предрасчитанный демо-план (`data/examples/demo_plan_city.json`).
- `GET /api/analytics/demo` — предрасчитанные демо-GPS (`demo_gps_city.json`).
- `GET /api/examples` — список файлов `data/examples`.
- `GET /api/examples/{name}` — JSON инлайном, прочие файлы как `Response` (есть `.xlsx`).
- `POST /api/city/adapt` — city-граф + сценарий → `input.json`.
- `GET /api/maps` — список карт.
- `GET /api/maps/{name}` — summary / geojson-срез / full (≤8 МиБ).
- `GET /api/tiles/{z}/{x}/{y}` — PNG-тайл (требует `.png`, нечисловые → 400).
- `POST /api/plan` — план по `input_path` / Excel / inline input.
- `POST /api/plans/build` — демо-план района для подрядчика.

Ошибки — единый конверт (TZ 4.3):

```json
{"ok": false, "error": {"code": "invalid_request", "message": "...", "details": null, "request_id": "..."}}
```

Коды: 400 invalid_request, 403 forbidden, 404 not_found, 405 method_not_allowed,
413 payload_too_large, 415 unsupported_media_type, 422 unprocessable_entity,
500 internal_error, 502 bad_gateway.

### Безопасность и конкурентность
- CORS: `allow_origins=settings.allowed_origins` (localhost:5173).
- `WriteGuardMiddleware`: POST с чужим `Origin` → 403; локальный `Origin` без
  `application/json` → 415; **без `Origin` — разрешено** (curl/скрипты).
- `BodyLimitMiddleware`: `SNEGOPLAN_MAX_BODY_MB` (по умолчанию 32 МиБ).
- `options.hgs` в теле ограничен корнем репозитория (`_hgs_binary_option`).
- 500 не утекает внутренним текстом (общее сообщение + лог).
- Тяжёлые ручки — синхронные (threadpool) под `services.api_logic.PLAN_SEMAPHORE`
  (жёстко 2 одновременных расчёта). `Settings.plan_concurrency` **не подключён**.
- `Settings.token` / `--token` **не реализованы** как auth (мёртвый конфиг).

## 7. Контракты данных (сводка)

### 7.1 `input.json` (вход планировщика)
`meta` (name, zone, tz, scale_start_utc, priority_weights, clearance_m,
calibration_profile{status,mode,groups}, edge_policy{skip,priority,travel}),
`nodes[{id,lon,lat}]`, `edges[{id,from_node,to_node,length_m,lanes,width_m,snow_cm,
slope_pct,priority,required,name,geometry}]`, `traffic_lights[{node,cycle_s,
avg_delay_s}]`, `load_points[{node,name}]`, `dump{node,name,unload_s,polygon}`,
`vehicles{plows[],loaders[],trucks[]}`. Полная схема — `data/README.md`.

### 7.2 `plan.json` (`plan.build_plan`) 
`meta{name,input,shift_s,algorithm,dump,load_points,skipped_edges}`, `unreachable[]`,
`road_events[]` (вали/проходы/погрузки), `windrows[]`, `leftovers[]`, `loads[]`,
`vehicles[]` (plow/loader/truck c таймлайнами), `metrics{total,plows,loaders?}`.
При нескольких погрузчиках добавляется `metrics.loaders` (T3.1); при одном —
ключ отсутствует, чтобы план оставался **побайтово прежним** (важный инвариант).

### 7.3 Snapshot (`--snapshot`)
`shiftplan-snapshot-store/1`: `zone/graph/versions[]` с версиями плана, шагами,
границами шкалы UTC. Повторная выдача дописывает версию.

### 7.4 GPS и трекеры
CSV `tracker_id,timestamp,lat,lon` (+ опции); реестр трекеров в
`trackers_minimal.csv`. Импорт в SQLite, матчинг к рёбрам, сравнение с планом.

### 7.5 Подрядчики (`data/contractors.json`)
3 записи (MUP, DOR, IP): имя, district bbox, парк, snow/ways по умолчанию.

## 8. Алгоритмы

- **SWGI** (`domain/plows.py`): детерминированная эвристика маршрутизации,
  работает без C++ и является дефолтом API.
- **HGS** (`native/hgs` + `engines/hgs_cpp.py`): Hybrid Genetic Search,
  компактные матрицы времени, детерминизм по seed; бинарник разрешается
  `--hgs` → `SHIFTPLAN_HGS` → `SNEGOPLAN_HGS_BIN` → `PATH` → `native/hgs/build`.
- **Loading** (`domain/loading.py`): валы после проходов, погрузчики (теперь
  **поддержаны несколько**), самосвалы, полигон, таймлайны; `make_windrows`.
- **Passes/скорость** (`domain/model.py`): число проходов по ширине, габариты,
  светофоры, скорости.
- **District demo** (`services/hgs_district.py`): компактное ядро по bbox/радиусу
  (≤160 узлов), чтобы HGS-демо не «висело» на полном графе.
- **Analytics** (`analytics/`): импорт GPS, пространственный матчинг, сравнение,
  протокол нарушений, калибровка/политика рёбер.

## 9. CLI (`python -m shiftplan.cli ...`)

- `serve [--host --port --engine {swgi,hgs,lns} --token --reload]` — FastAPI+SPA.
  С `--reload` настройки пробрасываются через `SNEGOPLAN_*` и используется
  factory `shiftplan.api.app:create_app`.
- `INPUT OUTPUT [--engine {hgs,swgi} (по умолчанию hgs)] [--hgs PATH]
  [--hgs-time-limit S] [--hgs-seed N] [--snapshot PATH] [--issued-at-utc ISO]`
  — расчёт плана; `--snapshot` пишет/дописывает snapshot атомарно.

## 10. Frontend (`web/`)

- `App.tsx` — вкладки «Планирование»/«Анализ».
- `PlannerPanel` — импорт Excel, выбор движка (swgi/hgs), сборка демо-плана,
  таймлайн, KPI, экспорт.
- `AnalyticsPanel` — импорт GPS, отклонения; при `analytics: null` скрывается.
- `MapView` — MapLibre, bbox-срез городского графа (`fetchGraphBbox`).
- `api.ts` — клиент `/api/*` с таймаутами и AbortController (включая Excel).
- Типы — `src/api/generated.ts`, генерируются из `docs/openapi.json`.
- Скрипты: `npm run dev|build|test|lint|gen:api`.

## 11. Сборка, запуск, тесты (проверено)

Окружение Windows + Git Bash. Python — `.venv/Scripts/python.exe`.

```bat
:: зависимости (если нужно)
.venv\Scripts\python.exe -m pip install -e ".[dev]"

:: сервер
set PYTHONPATH=src
.venv\Scripts\python.exe -m shiftplan.cli serve --port 8080
:: http://127.0.0.1:8080/  и  /api/docs

:: тесты (НЕ через uv run в этом окружении)
set PYTHONPATH=src
.venv\Scripts\python.exe -m pytest -q

:: покрытие
set PYTHONPATH=src
.venv\Scripts\python.exe -m pytest --cov=shiftplan --cov-report=term-missing -q -m "not requires_hgs"

:: тесты SPA + сборка
.venv\Scripts\python.exe scripts/web_check.py

:: e2e (нужен Edge)
node tests/e2e/browser_scenarios.cjs
```

HGS собирается `python scripts/build_hgs.py` (MSYS2 UCRT64 g++), проверка
`python scripts/hgs_check.py`; локально бинарник уже есть.

## 12. QA-гейты и текущий результат (проверено в этой волне)

| Гейт | Команда | Результат |
|---|---|---|
| Ruff | `ruff check .` | ok |
| Format | `ruff format --check .` | 169 files |
| Mypy | `mypy src` | Success, 47 files |
| Dead code | `vulture src vulture_whitelist.py` | exit 0 (min_confidence=90) |
| Unit+integration | `pytest -q` | **253 passed** |
| Coverage | `-m "not requires_hgs"` | 238 passed, **67.26 %** ≥ 64 |
| OpenAPI | `scripts/openapi_check.py` | OK (`docs/openapi.json`) |
| Docs refs | `scripts/check_docs_refs.py` | no dangling |
| Secrets | `scripts/secrets_check.py` | clean (gitleaks не установлен) |
| SPA | `scripts/web_check.py` | OK (tsc+eslint+vitest 36+build) |
| SPA types | `scripts/web_types_check.py` | OK |
| Browser e2e | `node tests/e2e/browser_scenarios.cjs` | **14/14** |

Живой сервер (проверено): `/api/health`→200, `/`→200 text/html,
`POST /api/plans/build {"contractor_id":"mup","snow_cm":8}`→200 (~672 КБ).

CI (`.github/workflows/ci.yml`) запускает только `uv run poe ...`: `check`
(lint+typecheck+test), `hgs-build`, `hgs-check`, `test-all`, `web-check`,
`openapi-check`, `docs-check`, `secrets-check`, `e2e`. **`poe cov` и
`poe deadcode` в CI не входят.**

## 13. Статус прежних находок (F-01…F-46)

Старый обзор (`PROJECT_REVIEW.md` до этой ревизии) содержал 46 находок; ниже —
их актуальный статус после W5. Перепроверять при работе.

- **Исправлено/неактуально:** F-02 (loaders=0→400), F-04 (движок в UI),
  F-11 (500 без утечки), F-15 (`options.hgs` ограничен репозиторием),
  F-22 (таймауты/abort в SPA), F-26 (legacy-UI убран; 503 без dist),
  F-30 (openpyxl в базовых зависимостях), F-33 (docs-check зелёный),
  F-38 (dev-группа), F-43 (test_version), F-44 (в issues.csv есть `status`),
  F-01/F-03 (multi-loader и параметры — реализованы/отклоняются явно).
- **Частично:** F-17 (глобальный lock → семафор на 2, но `plan_concurrency`
  не подключён), F-18 (nearest-node всё ещё O(N) на запрос),
  F-19 (кэш графа теперь version-keyed, но один слот), F-40 (нет coverage/
  deadcode в CI; e2e в CI может падать без браузера).
- **Открыто:** F-08 (имя Excel-файла из тела кладётся в `os.path.join` без
  `basename` → обход `../`), F-09 (временные каталоги Excel/HGS не удаляются),
  F-14 (нет лимитов на распаковку XLSX — zip-bomb), F-10 (нет auth/rate-limit;
  `--token` не работает), F-13 (CORS доверяет любому localhost-порту),
  F-28 (дашборд — монолит), F-45 (доки частично во внешнем Obsidian).

## 14. Актуальный техдолг и дефекты (по важности)

1. **F-08 (S2, безопасность):** в `services/api_logic._input_from_excel`
   `filename` из запроса пишется как `os.path.join(tmpdir, filename)`. Нужно
   `os.path.basename(...)` и отклонение имён с разделителями.
2. **F-09 (S3):** `tempfile.mkdtemp` для Excel не удаляется (утечка диска и
   данных). Нужен `try/finally: shutil.rmtree`.
3. **F-14 (S3):** XLSX распаковывается без лимитов (zip-bomb DoS). Нужны
   ограничения размера/числа записей.
4. **Auth/config:** `Settings.token`/`--token` не enforced; `plan_concurrency`,
   `tiles_proxy`, `tiles_cache_max_mb`, `analytics_db` — мёртвые настройки.
   Либо реализовать (семафор из `plan_concurrency`, bearer-token для POST),
   либо удалить, чтобы не вводить в заблуждение.
5. **F-18/F-19 (производительность):** `_nearest_node` — O(N) по ~80k узлов;
   кэш графа — один слот. Пространственный индекс (grid/R-tree) и кэш по
   (bbox, radius) дадут заметное ускорение district-демо и `/api/maps`.
6. **Аналитический дашборд** (`analytics/web.py`) — stdlib `http.server`,
   монолит; по плану T4.5 переводится на FastAPI (сейчас зафиксировано как
   отклонение B-09).
7. **Покрытие:** 67.26 % при `fail_under=64`; цели 80 % для `engines`/`services`
   не достигнуты (`hgs_district.py` ~23 %, `simulator` ~19 %).
8. **CI:** добавить `poe cov` (гейт покрытия) и `poe deadcode`; сделать e2e
   надёжным в CI (или явно помечать skip без браузера).
9. **README.md** в корне содержит битый/устаревший текст (старые пути
   `backend/shiftplan`, `backend/api/server.py`, ссылка на внешний Obsidian).
   Это пользовательский файл — править осторожно, но привести к текущему
   состоянию нужно (единая команда запуска).
10. **Vulture 60 %-бакет:** реально мёртвые `_plan_variant_metrics`,
    `GPS_TRUCK_SPEED_MPS`, `TEXT_FIELDS` (0 ссылок) — удалить или использовать
    (задача WEB-11).

## 15. Продуктовый бэклог (`docs/product/issues.csv`)

- 36 задач, **22 open / 14 done**. Колонки: `title,description,labels,milestone,
  status,task`. Метки: `track::{map,algorithm,web,infra}`, `prio::`, `stage::`,
  `type::`.
- Все P0 закрыты, кроме **WEB-04** (репозиторий/метки/milestones/доска).
- Открытые по трекам:
  - **map:** MAP-01, MAP-02, MAP-05, MAP-06, MAP-07, MAP-08, MAP-09, MAP-10.
  - **algorithm:** ALG-01, ALG-02, ALG-05, ALG-06, ALG-07, ALG-12.
  - **web:** WEB-01, WEB-02, WEB-03, WEB-05, WEB-06, WEB-14.
  - **infra:** WEB-04, WEB-13.
- `docs/product/ROADMAP.md`, `BACKLOG.md`, `PRODUCT.md`, `RELEASE.md` — контекст
  по этапам и критериям готовности.

## 16. Инварианты и «минное поле» (важно для агента)

- **Не перегенерировать golden-данные без причины:** `data/examples/*` участвуют
  в байтовых сравнениях; `demo_plan_city.json`/`demo_gps_city.json` — общий
  источник (`poe demo-regen`). План с одним погрузчиком должен оставаться
  побайтово прежним (нет `metrics.loaders`).
- **`data/maps/graph_city_data.js`** ~51 МБ под LFS (>8 МиБ → тест 413 для
  `?full=1`). Не коммитить как обычный текст.
- **HGS:** бинарник `native/hgs/build/hgs.exe`; план на `input.json` ~10 с.
  Без бинарника `engine=hgs` → 422. `_hgs_district_plan` (старый некомпактный)
  удалён — не возвращать.
- **Oкружение:** тесты запускать через `.venv/Scripts/python.exe` с
  `PYTHONPATH=src`, **не** через `uv run` (сеть/отдельный venv). `.venv.stale`
  заблокирован чужим процессом — не трогать.
- **`README.md`** — пользовательский файл, исторически его нельзя было
  stage/restore; менять только осознанно.
- **`docs-check`** сканирует исходники (не `.md`), только пути с расширениями
  md/json/yaml/toml. Markdown-ссылки он не проверяет.
- **FastAPI `app.routes`** может показывать `_IncludedRouter` (ленивое
  включение) — это нормально; проверяйте через `TestClient`/OpenAPI.
- **Конверт ошибок** обязателен: любой `ApiError` из `services.api_logic`
  обрабатывается глобальным хендлером; не оборачивайте ручки в try/except
  вокруг него без нужды.
- **Ручки — синхронные `def`** (threadpool). Не делать тяжёлые вычисления
  в async без `run_in_threadpool`.
- **Порядок middleware:** `WriteGuard` (внутренний) → `MethodGuard` → `CORS` →
  `BodyLimit` → `RequestId` (внешний). Роутеры включаются до catch-all и
  `StaticFiles`.
- **Генерация типов SPA:** после изменения API — `npm run gen:api`
  (`web/src/api/generated.ts`), иначе `web_types_check` падает.

## 17. Предлагаемый план для следующего агента

Порядок — по соотношению «риск/польза». Каждый пункт завершать прогоном
раздела 11 и обновлением `docs/`/`docs/BLOCKERS.md`.

### Фаза 0. Гигиена (полдня)
1. Починить `README.md` под текущую структуру (одна команда запуска, ссылки
   на `docs/`), не ломая остальное.
2. Решить судьбу мёртвых настроек: либо подключить (`plan_concurrency` →
   `PLAN_SEMAPHORE`, `token` → проверка `Authorization` для POST), либо удалить
   из `Settings`/CLI и из `docs/API.md`.
3. Добавить в CI `poe cov` и `poe deadcode`; e2e — с явным условием наличия
   браузера.

### Фаза 1. Безопасность и надёжность (1–2 дня)
4. F-08: `os.path.basename` + отклонение разделителей в `_input_from_excel`;
   регрессионный тест на `../../x`.
5. F-09: гарантированная очистка временных каталогов (`try/finally`).
6. F-14: лимиты на XLSX (размер/кол-во записей) с понятной 400.
7. Тесты на всё перечисленное (pytest, без сети).

### Фаза 2. Производительность (1–2 дня)
8. F-18: пространственный индекс для `_nearest_node` (сетка по ячейкам).
9. F-19: кэш графа и district-ядра по (bbox, radius) с ограничением памяти.
10. Замеры до/после (`scripts/bench_engines.py`, ручной тайминг `/api/maps`,
    `/api/plans/build`), зафиксировать в `docs/algorithms/bench-results.md`.

### Фаза 3. Бэклог продукта
11. Взять открытые задачи по трекам, начиная с `map` (MAP-05/06/07/08/10) и
    `algorithm` (ALG-02/05/06/07), сверяясь с `ROADMAP.md`.
12. Закрыть WEB-03 (контракт API зафиксирован — уже есть `docs/openapi.json`;
    проверить, что задача отражает реальность) и WEB-04 (доска/метки).

### Фаза 4. Качество
13. Довести покрытие `engines`/`services` к 80 % (HGS-тесты включать в общий
    замер или маркировать недостижимые ветки `# pragma: no cover`).
14. WEB-11: удалить реально мёртвый код, поднять `min_confidence` при
    необходимости, расширить `vulture_whitelist.py`.
15. T4.5: перевести `analytics/web.py` на FastAPI (после продуктовых задач).

### Критерий приёмки плана
- `pytest -q` — 0 failed; покрытие ≥ 64 % (цель 70 %+).
- `ruff`, `mypy`, `vulture`, `openapi-check`, `docs-check`, `secrets-check`,
  `web-check`, `web-types-check`, `e2e` — зелёные.
- Живой сервер поднимается и `POST /api/plans/build` возвращает 200.
- `README.md`, `docs/API.md`, `docs/ARCHITECTURE.md`, `docs/BLOCKERS.md`
  соответствуют коду.

## 18. Приложение — проверенные факты окружения

- Python 3.12 в `.venv`; `pytest --collect-only -q` → **253 tests**.
- `.coverage` присутствует; последний прогон `-m "not requires_hgs"` →
  238 passed, 15 deselected, **67.26 %**.
- HGS: `native/hgs/build/hgs.exe` есть; `/api/health` показывает
  `hgs.available=true` с git-sha.
- SPA: `web/dist` собран; `node tests/e2e/browser_scenarios.cjs` → 14/14.
- Живой сервер (uvicorn): `/api/health` 200, `/` 200, `/api/plans/build` 200.
- `plan_concurrency`, `tiles_proxy`, `tiles_cache_max_mb`, `analytics_db` —
  0 использований вне `core/config.py`; `token` не проверяется.
- `docs/product/issues.csv`: 36 строк, 22 open / 14 done.

## 19. Executive summary (один абзац)

Проект представляет собой рабочий локальный пилот: единый пакет
`src/shiftplan` с FastAPI-API и React SPA, детерминированный SWGI по умолчанию
и C++ HGS по требованию, моделирование погрузки/вывоза и GPS-аналитику. После
W5 удалён весь legacy (`legacy_server.py`, `backend/`, `frontend/`), все гейты
зелёные (253 теста, покрытие 67 %, e2e 14/14, OpenAPI/доки/секреты/SPA OK),
приложение реально запускается и считает план. Оставшийся фокус — безопасность
путей/временных файлов (F-08/F-09/F-14), нереализованный auth/мёртвые настройки,
производительность графа (F-18/F-19), покрытие engines/services и закрытие
продуктового бэклога (22 открытых задачи).
