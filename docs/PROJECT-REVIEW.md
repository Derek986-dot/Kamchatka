# Kamchatka — полный обзор кода и ревью

Документ описывает весь проект «без преуменьшений»: карту модулей, поток
данных, **все** слои валидации, связи кода, контракт фронтенда с бэкендом и
список найденных проблем/рисков. Всё, что здесь написано, сверено с реальным
исходником `src/kamchatka/**`; строки-ссылки даны по функциям/классам, а не по
абсолютным номерам, чтобы не устаревать.

> Статус ревью: часть находок сформулирована независимо моделью Qwen по
> компактным пакетам кода. Каждая такая находка помечена `[Qwen]` и
> **проверена вручную**; неверные/выдуманные находки отклонены и не включены.
> Ключевые архитектурные факты проверены чтением кода.

---

## 1. Назначение

Пакет `kamchatka` — детерминированное ядро для планирования маршрутов уборки и
вывоза снега по дорожной сети, заданной снимком карты (GeoJSON). Пакет не
зависит от внешних библиотек «в рантайме» (кроме опционального `pyvrp` для
некоторых решателей) и работает с одной версионированной картой
`data/input/khabarovsk.geojson`.

Два режима:

- **Режим A — маршрутизация техники по графу** (open route A→Б, точный поиск,
  а также флот уборочных машин через HGS/PyVRP).
- **Режим B — вывоз снега**: кучу делят на порции по вместимости самого
  маленького самосвала, порции пакуют в рейсы, рейсы ведут к полигону.

Поверх ядра — HTTP API (стандартная библиотека) и два фронтенда:

- `src/kamchatka/web/*` — ванильный SPA MVP (canvas-карта), реально подключён к
  API и вызывается из `api.main`.
- `frontend/*` — React + Vite + MapLibre фронтенд (частично готов, см. §13).

---

## 2. Карта модулей

| Файл | Ключевые сущности | Роль |
|------|-------------------|------|
| `model.py` | `Coordinate`, `NodeId`, `Direction`, `TravelMode`, `Severity`, `EdgeKey`, `SpanRef`, `VertexRef`, `Way`, `Node`, `Edge`, `Diagnostic(s)`, `Signal*`, `Restriction*`, `MapData` | Иммутабельные value-объекты карты |
| `errors.py` | `KamchatkaError` + ~30 подтипов (`MapLoadError`, `InvalidSpanError`, `SpanProblem`, `UnavailableReason`, `SolverError`, `RunFormatError`, …) | Иерархия доменных ошибок |
| `geometry.py` | `haversine_m`, `length_m`, `EARTH_RADIUS_M`, `is_finite_coordinate` | Геометрия |
| `config.py` | `RoadPropertyMapping`, `MapImportConfig` | Маппинг ключей GeoJSON и дефолты импорта |
| `fields.py` | `Field` (полигон, priority≥1, snow_depth_cm≥0) | Полигоны полей (не импортируются, см. §17) |
| `loader.py` | `_Loader` (парсинг/валидация), `load_map`, `_restriction_kind` | Импорт GeoJSON → `MapData` |
| `graph.py` | `Span`, `RoadGraph` (`resolve_span`, `validate_path`, `new_scenario`, `get_*`, `incoming/outgoing`, `allowed_next`), `load_graph` | Индексы графа поверх `MapData` |
| `turns.py` | `TurnState`, `AllowedNext`, `TurnRules` (`allowed_next`, `blocking_relation`, `_compile_via`, `_check_strict`) | Запреты/разрешения поворотов |
| `scenario.py` | `EdgeOverride`, `EdgePatch`, `EdgeCost`, `Scenario` (`cost`, `effective_speed_kmh`, `with_override`, …) | Иммутабельные наложения на карту (скорости/закрытия/ширина) |
| `exact.py` | `Task`, `SolveLimits`, `SolveStatus`, `ExactResult`, `solve_exact`, `OpenRoute`, `solve_open_route`, `verify_*`, `quantize_mm/us` | Точный поиск (Дейкстра по состояниям) |
| `hgs.py` | `HgsBudget`, `FleetPlanStatus`, `VehiclePlan`, `FleetPlan`, `plan_fleet` | Флот уборочных машин через PyVRP (бинарный поиск makespan) |
| `removal.py` | `Portion`, `DumpPoint`, `Trip`, `TripPlan`, `snow_volume_m3`, `split_pile`, `choose_dump`, `plan_trips` | Режим B: нарезка куч и упаковка рейсов |
| `haul.py` | `Pile`, `DumpSite`, `HaulTruck`, `HaulTrip`, `HaulPlan`, `plan_haul` | Режим B: план вывоза через PyVRP reload |
| `fleet.py` | `VehicleType`, `VehicleCapability`, `FleetVehicle`, `Fleet`, `load_fleet` | Каталог машин (plow/haul) |
| `export/` | `to_geojson_text`, `to_csv_text`, `to_gpx_text`, `write_*` | Экспорт маршрутов |
| `run.py` | `RunDocument`, `RunScenario`, `RunResult`, `build_run_document`, `write_run`, `read_run`, `SCHEMA_VERSION` | Формат прогона (reproducible run) |
| `jobs.py` | `JobStatus`, `Runner`, `ProcessRunner`, `JobManager`, `Job` | Очередь задач (фоновые расчёты) |
| `cluster.py` | `kmeans`, `partition_tasks`, `allocate_vehicles`, `solve_by_cluster`, … | Кластеризация (НЕ подключена к API, см. §15) |
| `api.py` | `RouteService`, `RouteService.fleet_plan/haul_plan/route/export/…`, `ApiServer`, `create_server`, `main` | HTTP API и отдача SPA |

Экспортируемый публичный API (`kamchatka/__init__.py`, `__all__`): `exact`,
`fleet`, `graph`, `loader`, `model`, `run`, `scenario`, `turns`, `errors`,
`geometry`. **Не** экспортируются: `removal`, `haul`, `cluster`, `api`, `jobs`,
`export` — они доступны только как подмодули.

---

## 3. Поток данных

```mermaid
graph TD
    A[GeoJSON] -->|loader.load_map| B[MapData]
    B -->|graph.load_graph| C[RoadGraph + TurnRules]
    C -->|new_scenario| D[Scenario]
    D -->|solve_open_route / solve_exact| E[Режим A: маршрут A→Б]
    D -->|plan_fleet (PyVRP)| F[Режим A: флот уборки]
    D -->|split_pile / plan_trips| G[Режим B: рейсы самосвалов]
    D -->|plan_haul (PyVRP reload)| H[Режим B: план вывоза]
    E --> I[api.RouteService]
    F --> I
    H --> I
    G --> I
    I -->|JSON| J[web/app.js / frontend]
    E --> K[export: GeoJSON/CSV/GPX]
    F --> L[run.write_run]
```

Инварианты:

- Карта (`MapData`/`RoadGraph`) неизменна на всё время работы сервера.
- Любая настройка прогона (скорости, закрытия, ширина) живёт в `Scenario`,
  который создаётся заново на каждый запрос из профиля транспорта.
- Все value-объекты `frozen`/`slots`; операции возвращают новые объекты.

---

## 4. Модель данных и ошибки

`model.py`:

- `Coordinate = tuple[float, float]`, `NodeId = int`.
- `Direction{BOTH, FORWARD, REVERSE, UNKNOWN}` — направленность дороги.
- `TravelMode{SERVICE, TRANSIT}` — обслуживание (уборка) vs транзит.
- `EdgeKey(way_id, from_vertex, to_vertex)` — стабильный ключ направленного
  атомарного ребра.
- `SpanRef(way_id, from_vertex, to_vertex)` — ссылка на участок дороги
  (задача уборки); `VertexRef(way_id, vertex_index)` — точка на дороге.
- `MapData(source_path, sha256, ways, nodes, edges, signals, restrictions,
  diagnostics)` — снимок карты.

`errors.py`: база `KamchatkaError`. Подтипы, важные для API:
`SpanProblem{UNKNOWN_WAY, VERTEX_OUT_OF_RANGE, SAME_VERTEX, FORBIDDEN_DIRECTION}`,
`InvalidSpanError`, `UnavailableReason{CLOSED, UNKNOWN_DIRECTION, MISSING_SPEED}`,
`EdgeUnavailableError`, `PathProblem`, `PathValidationError`,
`InvalidSolverInputError`, `DuplicateTaskError`, `InvalidDepotError`,
`StateLimitExceeded`, `InconclusiveSearchError`, `SolutionVerificationError`,
`UnsupportedShiftLimitError`, `RunFormatError`, `FleetCatalogError`.

---

## 5. Импорт карты (`loader.py`) и валидации

`load_map(path, config)` строит `MapData` из GeoJSON. Внутренний `_Loader`:

- `_load_way` → `_parse_coordinates` (пары конечных чисел), `_parse_direction`
  (BOTH/FORWARD/REVERSE, иначе `UNKNOWN` с диагностикой), `_parse_width`,
  `_parse_slope`, `_resolve_nodes`.
- `_add_edges` — создаёт направленные рёбра согласно `Direction`; для `BOTH`
  добавляет оба направления, для `UNKNOWN` поведение помечается диагностикой
  (ребро непригодно к движению → `UnavailableReason.UNKNOWN_DIRECTION`).
- `_load_signal`, `_load_restriction` (`_restriction_kind`, `_resolve_members`,
  `_bind`) — светофоры и ограничения поворотов; неизвестные типы →
  `UnsupportedRestrictionError`.
- Полигональные объекты → диагностика `unsupported_geometry` (поля не
  импортируются, `fields.py` — только value-слой).
- Все проблемы накапливаются в `diagnostics`, а не бросаются, чтобы один битый
  объект не ронял импорт; критичные структурные ошибки → `MapLoadError`.

Дефолты (`config.py`): `default_direction=BOTH`, `default_width_m=3.5`.

---

## 6. Граф и повороты (`graph.py`, `turns.py`)

`RoadGraph` хранит `MapData`, `map_sha256`, `strict_restrictions` и индексы
(узлы/рёбра/дороги/светофоры, входящие/исходящие).

- `resolve_span(way_id, from_vertex, to_vertex)` — проверяет, что дорога
  существует (`UnknownWayError` → `SpanProblem.UNKNOWN_WAY`), индексы в
  диапазоне (`VERTEX_OUT_OF_RANGE`), `from != to` (`SAME_VERTEX`) и что
  направление допустимо (`FORBIDDEN_DIRECTION`). Возвращает `Span`.
- `validate_path(spans, scenario)` — проверяет, что путь действительно
  проходим по правилам дорог/поворотов, иначе `PathValidationError`.
- `allowed_next(edge, state)` — делегирует в `TurnRules`.
- `new_scenario(...)` — создаёт базовый `Scenario` без наложений (опционально
  со скоростями).
- `incoming/outgoing/get_node/get_edge/get_way/get_signal`.

`TurnRules` (`turns.py`):

- `TurnState` — состояние для запрета разворота/поворота (входящее ребро).
- `allowed_next(edge, state)` → `AllowedNext`; внутри `blocking_relation`,
  `_compile_via`, `_check_strict`. При `strict_restrictions=True` (сервер
  включает это) ограничения, которые невозможно доказать, трактуются
  консервативно (`_Unproven`/`_Blocker`/`_OnlyAllow`), что даёт статус
  `inconclusive_search` вместо сомнительного маршрута.

---

## 7. Сценарий (`scenario.py`) и валидации

`Scenario` — иммутабельный слой поверх неизменных рёбер:

- `EdgeOverride(closed, service_speed_kmh, transit_speed_kmh, width_m)` —
  эффективные настройки ребра; `None` = «наследовать значение карты».
- `EdgePatch` — частичное обновление (`None` сохраняет текущее; ширину нельзя
  «сбросить в None» патчем — для этого `without_override`).
- Валидаторы `_validate_speed` / `_validate_width`: значение `None` допустимо;
  иначе число должно быть конечным и **строго > 0**; `bool` отвергается.
  `closed` обязан быть `bool`.
- `__post_init__` проверяет, что каждый ключ `overrides` существует в `edges`,
  и оборачивает словарь в `MappingProxyType` (иммутабельность).
- `cost(edge_key, mode)`:
  1. неизвестное ребро → `UnknownEdgeError`;
  2. `closed` → `EdgeUnavailableError(CLOSED)`;
  3. `Direction.UNKNOWN` → `EdgeUnavailableError(UNKNOWN_DIRECTION)`;
  4. скорость не задана (ни на ребре, ни в сценарии) →
     `EdgeUnavailableError(MISSING_SPEED)`;
  5. иначе `EdgeCost(distance_m, duration_s = length_m / (speed_kmh/3.6))`.
- `with_override`/`without_override` возвращают новый `Scenario` (через
  `replace`), исходный не мутируется.

> Проверено: скорость не может быть нулевой (`<= 0` отвергается), поэтому
> деления на ноль в `cost` нет. Ширина не участвует в делении времени.

---

## 8. Режим A: точный поиск (`exact.py`)

- `quantize_mm` / `quantize_us` — перевод в целые миллиметры/микросекунды для
  детерминизма и отсутствия ошибок округления.
- `Task(task_id, span)`, `SolveLimits(max_tasks, max_states)`.
- `SolveStatus`, `UnservedReason`, `ExactResult`, `SearchStats`,
  `TripCost/Totals/SolutionStep/UnservedTask`.
- `solve_exact(graph, scenario, depot, tasks, limits)` — Дейкстра по
  состояниям `(узел, TurnState, маска обслуженных задач)`; ограничения
  `max_tasks`/`max_states` → `TaskLimitExceeded`/`StateLimitExceeded`;
  дубликаты `task_id` → `DuplicateTaskError` (см. L657).
- `solve_open_route(...)` → `OpenRoute` — маршрут A→Б (используется в
  `/api/route`).
- `verify_solution` / `verify_no_route` / `verify_no_route_binding` —
  верификация результата (бросают `SolutionVerificationError`).

---

## 9. Режим A: флот (`hgs.py`)

- `HgsBudget(max_iterations)`, `FleetPlanStatus{COMPLETE, NO_PLAN}`.
- `plan_fleet(graph, vehicles, depot, tasks, *, budget, seed)`:
  - `_shortest` — Дейкстра для матрицы расстояний/времени;
  - внутренний `probe` — решает PyVRP при заданном лимите смены (makespan),
    затем бинарным поиском подбирается минимальный достижимый makespan;
  - `unit_distance_cost=0`, `unit_duration_cost=1`, `shift_duration=cap` —
    то есть оптимизируется именно время смены.
- `VehiclePlan`/`VehiclePlanStep`/`FleetPlan`, `_vehicle_arcs`, `_expand_route`.
- Нет PyVRP → `HgsUnavailableError` (API → 501).

---

## 10. Режим B: вывоз (`removal.py`, `haul.py`)

### 10.1 `removal.py` (нарезка и упаковка)

- `Portion(portion_id, pile_id, index, volume_ml)` — объём в **целых
  миллилитрах** (точность); `volume_m3` — свойство-обёртка.
- `split_pile(pile_id, volume_m3, min_capacity_m3)` — режет кучу на порции не
  больше вместимости **самого маленького** самосвала; `50` при ёмкости `20` →
  `20,20,10`; сумма порций точно равна исходному объёму (миллилитры).
- `choose_dump(dump_points, travel_time)` — полигон с минимальной стоимостью
  проезда; ничьи → первый по порядку.
- `plan_trips(portions, capacity_m3, dump_points, travel_time, unload_seconds)`:
  - порции берутся в заданном порядке, пакуются жадно (first-fit);
  - **один** полигон на весь план (`choose_dump` вызывается один раз);
  - каждый рейс получает `Trip` с `load_ml`, `unload_point`,
    `service_seconds`; пустой вход → пустой `TripPlan` без обращения к
    полигонам.
- `assert_within_capacity(trips, capacity_m3)` — пост-условие.
- `snow_volume_m3(area, depth_cm, compaction_factor=0.6)`.

### 10.2 `haul.py` (PyVRP reload)

- `Pile(pile_id, ref, volume_m3)`, `DumpSite(dump_id, ref, unload_seconds)`,
  `HaulTruck(truck_id, transit_speed_kmh, capacity_m3, num_available)`.
- `plan_haul(graph, trucks, depot, piles, dumps, *, budget, seed, max_reloads)`:
  - валидирует типы и **уникальность** `pile_id`/`dump_id` (L404–419);
  - `split_pile` по минимальной вместимости среди машин;
  - строит PyVRP-модель: home-депо, pickup-клиенты для каждой порции,
    dump-депо как `reload_depots`, `max_reloads` ограничивает число разгрузок
    на рейс; `unit_distance_cost=0`, `unit_duration_cost=1`;
  - декодирует решение обратно по именам `__home__` / `__portion__:` /
    `__dump__:`; ближайший полигон выбирается по времени (`candidate[0]`);
  - `_shortest` возвращает `(duration_us, distance_mm)`, `_arc_value`
    переворачивает порядок под PyVRP — согласовано.
- Нет PyVRP → `HgsUnavailableError` (API → 501).

---

## 11. HTTP API (`api.py`)

`RouteService` не зависит от транспорта; `handle_request` возвращает
`(status, payload)`, а `handle_http` дополнительно отдаёт статику/карту/экспорт.

### 11.1 Эндпоинты

| Метод | Путь | Тело | Ответ |
|------|------|------|-------|
| GET | `/health` | — | `{status:"ok"}` |
| GET | `/`, `/index.html`, `/static/app.css`, `/static/app.js` | — | SPA-статика |
| GET | `/api/map` | — | `{center, ways:[{way_id,vertices}], map_sha256, …}` |
| GET | `/api/profiles` | — | `[{id,name,service_speed_kmh,transit_speed_kmh}]` |
| POST | `/api/route` | `{profile_id, start, finish}` | `{status:"complete", coordinates, distance_m, duration_s}` \| `{status:"no_route"}` |
| POST | `/api/fleet/plan` | `{map_sha256, depot, tasks:[…]}` | см. §11.3 |
| POST | `/api/haul` | `{map_sha256, depot, piles, dumps, trucks, seed?, max_reloads?}` | см. §11.4 |
| POST | `/api/jobs` | тело как у `/api/route` | `{job_id, status:"queued"}` |
| GET | `/api/jobs/{id}` | — | снимок задачи |
| POST | `/api/jobs/{id}/cancel` | — | снимок задачи |
| POST | `/api/export` | `{profile_id, start, finish, format}` | файл (geojson/gpx/csv) |

Демо-профили (`DEMO_PROFILES`): `snowplow` (18/36 км/ч), `rapid` (24/50 км/ч).
`MAX_MANUAL_TASKS = 5`, `_PLAN_BUDGET = HgsBudget(max_iterations=80)`,
`_PLAN_SEED = 42`.

### 11.2 Диспетчеризация и ошибки

- `handle_http` обслуживает `/health`, статику, `/api/map`, `/api/export`
  (сырые байты), остальное делегирует `handle_request`.
- Оба ловят `ApiError` → `error.status`, и любой `Exception` → 500
  `internal_error` (без утечки трейсбека).
- `_read_body` читает `Content-Length` байт; отсутствие/невалид → `b""`.
- `log_message` намеренно заглушён.

Коды ошибок (`ApiError`): `invalid_json`, `invalid_request`,
`invalid_reference`, `invalid_plan_request`, `invalid_haul_request`,
`invalid_format`, `unknown_profile`, `map_mismatch` (409),
`inconclusive_search` (422), `state_limit_exceeded` (422), `hgs_unavailable`
(501), `method_not_allowed` (405), `not_found` (404), `internal_error` (500).

### 11.3 Валидации `/api/fleet/plan` (дословно по коду)

1. Тело — `Mapping`, иначе `invalid_plan_request`.
2. `map_sha256` — непустая строка; иначе ошибка.
3. `map_sha256 != graph.map_sha256` → **409 `map_mismatch`** (запрос собран
   для другого снимка карты).
4. `depot` через `_plan_vertex`: `Mapping`, `way_id`/`vertex_index` — `int`
   (bool запрещён), дорога существует (`get_way`), `0 ≤ vertex_index <
   vertex_count`. Иначе `invalid_plan_request`.
5. `tasks` — список, `1 ≤ len ≤ MAX_MANUAL_TASKS(5)`.
6. Каждая задача (`_plan_task`) получает позиционный id `task-{i}`; поля
   `way_id/from_vertex/to_vertex` — `int`; `resolve_span` проверяет
   существование дороги/вершин и направление (`_span_problem_text`).
7. `_run_plan` → `plan_fleet`; `HgsUnavailableError` → 501,
   `InconclusiveSearchError`/`StateLimitExceeded` → 422.

### 11.4 Валидации `/api/haul` (дословно по коду)

1. Тело — `Mapping`; `map_sha256` — непустая строка; сверка sha → 409.
2. `depot` через `_plan_vertex(code="invalid_haul_request")`.
3. `piles`, `dumps`, `trucks` — непустые списки; каждый элемент — объект.
4. `_haul_pile`: `pile_id` — непустой `int|str`; `volume_m3` — `int|float`
   (bool запрещён); ссылка через `_plan_vertex`; `Pile(...)` валидирует число
   (отрицательный/нулевой объём → `InvalidSolverInputError` → 400).
5. `_haul_dump`: `dump_id` — непустой `int|str`; `unload_seconds` — число
   (дефолт `DEFAULT_UNLOAD_SECONDS = 300`).
6. `_haul_truck`: `truck_id` — непустая строка; `transit_speed_kmh`,
   `capacity_m3` — числа; `num_available` — `int` (дефолт 1).
7. `seed` — `int` (дефолт 0); `max_reloads` — `int ≥ 0` или `null`.
8. `plan_haul` дополнительно проверяет уникальность `pile_id`/`dump_id`.
9. `HgsUnavailableError` → 501; `InvalidSolverInputError` → 400.

### 11.5 `/api/route`

`_route_inputs`: тело `Mapping`, `profile_id` — непустая строка, профиль
существует (`unknown_profile`), `start`/`finish` через `_reference`
(`invalid_reference`, те же проверки границ). Сценарий создаётся из профиля
(`service_speed_kmh`/`transit_speed_kmh`); результат — `solve_open_route`.

---

## 12. Экспорт и формат прогона

- `export/csv.py`: заголовок `vehicle,step,kind,start_time,end_time,length_m,
  edge_or_field_id`; `format_hhmm` **не** переносит сутки (время может быть
  `>24:00`-подобным; учитывать при длинных сменах — см. §16).
- `export/geojson.py`: `RouteStep`, `VehicleRoute`, `StepKind{WORK, DEADHEAD}`,
  `coerce_routes`, резолвер геометрии, `to_geojson_text`.
- `export/gpx.py`: один `trk` на машину, namespace
  `http://www.topografix.com/GPX/1/1`.
- `run.py`: `RunDocument` (`SCHEMA_VERSION`), `RunScenario`, `RunResult`,
  `RunStep`, `Unserved`, `RunTotals`, `SolverInfo`, `build_run_document`,
  `write_run`, `read_run`, `restore_scenario`, `restore_limits`. Служит для
  воспроизводимого сохранения/чтения прогона.

---

## 13. Фронтенд ↔ бэкенд

### 13.1 Ванильный SPA MVP (`src/kamchatka/web/app.js`, ~1588 строк)

Реально вызывает **4** эндпоинта:

| Вызов | Метод | Тело | Обработка ответа |
|------|-------|------|------------------|
| `/api/map` | GET | — | `center`, `ways[].vertices`, `map_sha256`; канвас-проекция |
| `/api/profiles` | GET | — | заполняет `<select id="profile">` |
| `/api/route` | POST | `{profile_id, start:{way_id,vertex_index}, finish:{…}}` | `status:"complete"` → `showRoute` (координаты/расстояние/время); `no_route` → сообщение |
| `/api/fleet/plan` | POST | `{map_sha256, depot:{way_id,vertex_index}, tasks:[{way_id,from_vertex,to_vertex}]}` | `status:"complete"` → `applyFleet` (шаги `mode: service/transit`, `makespan_s`, легенда); `no_plan` → сообщение |

Особенности:

- `runManualPlan` заранее проверяет: есть `mapSha256`, выбрана база,
  `1 ≤ tasks ≤ manual.limit` (=5, совпадает с сервером).
- `describePlanError` различает `invalid_plan_request`, `map_mismatch`,
  `hgs_unavailable`; `describeError` — `invalid_json/request`,
  `unknown_profile`, `invalid_reference`, `inconclusive_search`,
  `state_limit_exceeded`, `method_not_allowed/not_found`.
- Используется `AbortController` + guard токенов, чтобы устаревший ответ не
  перезаписал новый.
- Карта — `canvas` (не MapLibre); клики по дорогам → `way_id/vertex_index`.

### 13.2 React-фронтенд (`frontend/src`)

- `api/client.ts`: `API_BASE='/api'`; обёртки **только** `getProfiles`
  (`GET /profiles`), `getMap` (`GET /map`), `postRoute` (`POST /route`);
  `ApiError{status, code, detail}`; `requestJson` кидает
  `network_error/invalid_json/http_error/empty_response`.
- `MapView.tsx`: MapLibre, растровый OSM-basemap, `getMap()` на `load`,
  `roadPaint` по уклону, `fitBounds` по bbox.
- `Sidebar.tsx`: wizard из 6 шагов; шаги **2–6 — заглушки** (`placeholder`),
  опрос `getProfiles()` каждые 15 c.
- `store/scenario.ts`: zustand; `SolveResult` помечен как предположение —
  **эндпоинта расчёта во фронте нет**.
- `vite.config.ts`: dev `:5173`, proxy `/api → http://127.0.0.1:8000`.

**Честные пробелы React-фронта:** он **не** вызывает `/api/fleet/plan`,
`/api/haul`, `/api/jobs`, `/api/export`; шаги 2–6 не реализованы; `SolveResult`
не подтверждён бэкендом. Это статус разработки, а не баг.

---

## 14. Jobs и кластеризация

- `jobs.py`: `JobStatus`, `Runner`/`ProcessRunner` (и `_ThreadRunner` в
  `api.py`), `JobManager.submit/get/progress/result/cancel/shutdown`. API
  создаёт `JobManager(runner=_ThreadRunner())`; `_ThreadRunner` переиспользует
  граф по идентичности, потоки — daemon (см. §16).
- `cluster.py`: `kmeans`, `partition_tasks`, `allocate_vehicles`,
  `solve_by_cluster`, `merge_results`. **Не подключён** ни к `api.py`, ни к
  `__init__.py` — экспериментальный модуль.

---

## 15. Найденные проблемы и риски

Формат: **severity** — описание (источник; статус проверки).

### Реальные (подтверждено кодом)

1. **Medium (дизайн)** — `removal.plan_trips` выбирает **один** полигон на
   весь план (`choose_dump` вызывается один раз), а не ближайший на каждый
   рейс. Для неравномерной сети это может давать лишние километры. Это
   осознанное упрощение (задокументировано в docstring), но не оптимум.
   *[Qwen, подтверждено]*
2. **Low (алгоритм)** — упаковка порций в `plan_trips` жадно-последовательная
   (first-fit в порядке входа), без перестановки/балансировки. Даёт валидный,
   но не всегда минимальный по числу рейсов план. Задокументировано.
   *[Qwen, подтверждено]*
3. **Low (инфраструктура)** — `_read_body` не ограничивает `Content-Length`
   сверху: на loopback-сервере это минорный риск (тело целиком читается в
   память). Для локального инструмента приемлемо, для публичного — нет.
   *[проверено]*
4. **Low (инфраструктура)** — `_ThreadRunner` использует daemon-потоки без
   join при завершении: незавершённые задачи не дождутся при остановке
   процесса. Приемлемо для MVP, но результат «в полёте» теряется.
   *[проверено]*
5. **Low (инфраструктура)** — `log_message` заглушён: диагностика запросов в
   stderr недоступна. При отладке сервера нужно временно включать.
   *[проверено]*
6. **Low (экспорт)** — `csv.format_hhmm` не переносит сутки: длинные смены
   (`> 24 ч`) отображаются как `HH:MM` без признака смены суток. Для текущих
   лимитов не проявляется, но при росте смен — риск неверной интерпретации.
   *[проверено]*

### Отклонённые находки Qwen (проверено — не являются проблемами)

- «`slots=True` не поддерживается» — **неверно**: поддержано с Python 3.10;
  проект на 3.12/3.15.
- «`cost()` делит на ноль при `speed==0`» — **неверно**: `_validate_speed`
  отвергает `≤ 0`, скорость `0` невозможна.
- «`effective_width` даёт деление на ноль» — **неверно**: ширина не участвует
  в делении времени.
- «`with_override`/`without_override` мутируют состояние» — **неверно**: они
  копируют словарь и возвращают новый `Scenario` через `replace`.
- «Нет проверки дубликатов задач» — **частично неверно**: `solve_exact` бросает
  `DuplicateTaskError` по `task_id`; API раздаёт позиционные id, поэтому
  дубликаты невозможны; одинаковые *участки* разрешены намеренно.
- «Нет проверки дубликатов `pile_id`/`dump_id`» — **неверно**: `plan_haul`
  проверяет уникальность (L404–419).
- «`describePlanError` не определён» / «нет проверки `mapSha256`» —
  **неверно**: обе проверки есть в `app.js`.
- «Пустые списки должны допускаться» — **неверно**: по контракту нужен хотя бы
  один элемент каждого списка.

> Вывод по Qwen 9B: модель уверенно выдаёт правдоподобные, но ложные
> «critical» при чтении даже компактных пакетов. Все её находки требуют
> построчной сверки; в документацию включены только подтверждённые.

---

## 16. Сознательные ограничения / незакрытые места

- `cluster.py` не подключён к API и не экспортируется.
- React-фронт: шаги 2–6 — заглушки; `/fleet/plan`, `/haul`, `/jobs`,
  `/export` не вызываются; `SolveResult` в store не подтверждён API.
- Ванильный MVP не вызывает `/api/haul`, `/api/jobs`, `/api/export`.
- `/api/route` отдаёт только маршрут A→Б (не флот).
- Полигоны полей (`fields.py`) не импортируются из GeoJSON.
- `_PLAN_BUDGET` (80 итераций) и `_PLAN_SEED` (42) зашиты в сервисе — не
  настраиваются запросом.
- `max_reloads` принимается, но сверху не ограничен (полагается на бюджет
  PyVRP).

---

## 17. Тесты и запуск

- Тестовый набор: `tests/*.py` (~9.8k строк).
  - `.venv` (Python 3.15, без PyVRP): **515 passed, 23 skipped**.
  - temp-env (Python 3.12, pyvrp 0.12.2): **535 passed, 3 skipped**.
  - `ruff check src/kamchatka/haul.py src/kamchatka/api.py` — чисто.
- Запуск тестов: `.venv/Scripts/python.exe -m pytest -q`
  (или Python из pyvrp-env для тестов с PyVRP).
- Запуск сервера: `python -m kamchatka.api --map data/input/khabarovsk.geojson`
  (с `PYTHONPATH=src`), затем открыть `http://127.0.0.1:8000/`.
- `pytest` config: `testpaths=["tests"]`, `pythonpath=["src"]`,
  `addopts="-ra"`.

---

## 18. Как читать это ревью

1. §2–§10 — фактическая карта кода (можно использовать как архитектурную
   справку).
2. §11–§13 — рабочий контракт API и обоих фронтендов.
3. §15 — только подтверждённые проблемы; §16 — известные ограничения, которые
   не являются багами.
