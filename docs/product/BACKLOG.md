# BACKLOG — мастер-доска задач

> Источник правды по задачам. Сгруппировано по трём предметам:
> **Карта (MAP)**, **Алгоритм (ALG)**, **Сайт (WEB)**.
> Путь продукта: Discovery → Проектирование → MVP → Данные → Производительность →
> Безопасность → Релиз → Поддержка (этапы M0…M7, см. `ROADMAP.md`).

Обозначения: `Pri` — P0 блокер / P1 важно / P2 улучшение;
`Статус` — `todo` / `ready` / `in-progress` / `review` / `done` / `blocked`;
`Findings` — ссылка на дефект в `docs/PROJECT_ANALYSIS.md`.

## 1. Сводная таблица

| ID | Предмет | Этап | Pri | Статус | Задача | Зависит | Findings |
|---|---|---|---|---|---|---|---|
| MAP-01 | Карта | M0 | P1 | todo | Инвентаризация источников карты | — | — |
| MAP-02 | Карта | M1 | P1 | todo | JSON-схема и валидатор городского графа | MAP-01 | F-09 |
| MAP-03 | Карта | M2 | P0 | todo | Канонический city_map с JS-обёрткой | MAP-02 | T-02, F-02, F-06 |
| MAP-04 | Карта | M3 | P0 | todo | City → snapshot: meta + атомарная запись | MAP-03 | T-05, F-05, F-20 |
| MAP-05 | Карта | M3 | P1 | todo | Polyline-геометрия рёбер end-to-end | MAP-03 | T-08, F-09 |
| MAP-06 | Карта | M3 | P1 | todo | Snapshot хранит geometry и версию схемы | MAP-04, MAP-05 | F-09 |
| MAP-07 | Карта | M4 | P1 | todo | Пространственный индекс GPS-матчера | MAP-05 | T-09, F-10 |
| MAP-08 | Карта | M4 | P2 | todo | Светофоры signals_osm/ksodd в роутере | MAP-02 | — |
| MAP-09 | Карта | M6 | P2 | todo | 52 МБ граф: LFS/артефакт/генератор | — | T-19, F-19 |
| MAP-10 | Карта | M5 | P1 | todo | Regression-тесты карты и GPS | MAP-03,04,05,07 | F-23 |
| ALG-01 | Алгоритм | M0 | P1 | todo | Модель задачи, KPI и ограничения | — | — |
| ALG-02 | Алгоритм | M1 | P2 | todo | Семантика `truck.shift_end_s` | ALG-01 | T-17, F-21 |
| ALG-03 | Алгоритм | M2 | P0 | todo | Тесты без HGS (fixture/marker/swgi) | — | T-03, F-03 |
| ALG-04 | Алгоритм | M2 | P0 | todo | Совместимость Python 3.10 (`Z`-время) | — | T-04, F-04 |
| ALG-05 | Алгоритм | M3 | P1 | todo | Excel roundtrip сохраняет калибровку | ALG-03 | T-06, F-07 |
| ALG-06 | Алгоритм | M3 | P1 | todo | Параметризовать target edges в simulate | ALG-01 | T-07, F-08 |
| ALG-07 | Алгоритм | M3 | P1 | todo | Идентичность заданий в compare/audit | ALG-03 | T-10, F-11 |
| ALG-08 | Алгоритм | M4 | P1 | todo | HGS и не-ASCII пути Windows | ALG-03 | T-11, F-12 |
| ALG-09 | Алгоритм | M4 | P1 | todo | Валидация HGS: таймауты, ошибки, качество | ALG-03, ALG-08 | F-20 |
| ALG-10 | Алгоритм | M5 | P2 | todo | Упаковка: pyproject, extras, lock | ALG-03 | T-18, F-22 |
| ALG-11 | Алгоритм | M5 | P2 | todo | Развести пакеты `analytics` | — | T-20, F-15 |
| ALG-12 | Алгоритм | M5 | P1 | todo | Приёмочные и нагрузочные тесты алгоритма | ALG-06, ALG-09 | F-23 |
| WEB-01 | Сайт | M0 | P1 | todo | Пользовательские сценарии, роли, приёмка | — | — |
| WEB-02 | Сайт | M1 | P1 | todo | UX/дизайн диспетчерской и city-map | WEB-01 | — |
| WEB-03 | Сайт | M1 | P1 | todo | Зафиксировать HTTP API контракт | WEB-01 | — |
| WEB-04 | Инфра | M0 | P0 | in-progress | Репозиторий, метки, milestones, доска | — | — |
| WEB-05 | Сайт | M4 | P1 | todo | Большой граф в UI: canvas/LOD/culling | WEB-02 | T-13, F-14 |
| WEB-06 | Сайт | M4 | P2 | todo | Frontend-аналитика: без XSS/CSV-инъекций | WEB-03 | F-13 |
| WEB-07 | Инфра | M5 | P0 | todo | Отозвать ключ Polza, убрать секрет | — | T-01, F-01 |
| WEB-08 | Сайт | M5 | P1 | todo | Web API hardening (SQLite/XSS/GPS) | WEB-03 | T-12, F-13 |
| WEB-09 | Сайт | M5 | P2 | todo | Docs source of truth по entry points | — | T-14, F-16 |
| WEB-10 | Инфра | M6 | P2 | todo | CI: web/city/lint/python-matrix | ALG-03, MAP-03 | T-16, F-18 |
| WEB-11 | Инфра | M6 | P2 | todo | Cleanup: мёртвый код, ruff/vulture | ALG-11 | T-15, F-17 |
| WEB-12 | Инфра | M6 | P1 | todo | Релиз: версия, запуск, чеклист | WEB-10, MAP-04, ALG-10 | — |
| WEB-13 | Инфра | M7 | P2 | todo | Post-release: мониторинг и поддержка | WEB-12 | — |
| WEB-14 | Инфра | M1 | P2 | todo | Onboarding, CONTRIBUTING, шаблоны | WEB-04 | — |

## 2. Карта (MAP)

### MAP-01 — Инвентаризация источников карты
- **Этап:** M0 · **Pri:** P1 · **Статус:** todo · **Зависит:** —
- **Файлы:** `data/maps/*`, `data/README.md`, `docs/PROJECT_ANALYSIS.md`
- **Цель:** понять, откуда берутся граф и светофоры, в каком формате, кто владелец
  и какие ограничения (лицензия, размер, частота обновления).
- **Шаги:** перечислить `graph_city_data.js`, `signals_osm.js`, `signals_ksodd.js`;
  зафиксировать происхождение, лицензию, дату снимка, единицы координат/скоростей;
  отметить синтетические данные.
- **Acceptance:** таблица источников с владельцем/лицензией/форматом в `data/README.md`.
- **Проверка:** новый участник по документу может объяснить, откуда взялся граф.

### MAP-02 — JSON-схема и валидатор городского графа
- **Этап:** M1 · **Pri:** P1 · **Статус:** todo · **Зависит:** MAP-01
- **Файлы:** `data/README.md`, `backend/shiftplan/shiftplan/city_map.py`, `docs/legacy/CONTRACT.md`
- **Цель:** формально описать узлы/дуги/геометрию/oneway/скорость/габариты и ловить
  битые данные до расчёта.
- **Шаги:** описать поля `nodes`/`edges`/`geometry`; добавить валидатор
  (уникальные id, ссылки на узлы, длина полилинии ≥ 2, единицы); понятные ошибки.
- **Acceptance:** схема в docs; валидатор отклоняет битый граф с адресной ошибкой;
  валидный `graph_city_data.js` проходит.
- **Проверка:** тест на граф с дугой в несуществующий узел → ошибка.

### MAP-03 — Канонический city_map с JS-обёрткой
- **Этап:** M2 · **Pri:** P0 · **Статус:** todo · **Зависит:** MAP-02
- **Findings:** T-02, F-02, F-06
- **Файлы:** `backend/city_map.py`, `backend/shiftplan/shiftplan/city_map.py`,
  `backend/shiftplan/tests/test_city_map.py`, `docs/legacy/CITY_MAP.md`
- **Цель:** одна реализация `load_city_graph`, которая читает и чистый JSON, и
  `window.GRAPH_DATA=...;`.
- **Шаги:** вынести `load_city_graph` в один модуль; использовать в CLI и тестах;
  корневой скрипт — тонкий wrapper или удалить; добавить тест с JS-обёрткой и `--diag`.
- **Acceptance:** обе команды (`python backend/city_map.py ...` и
  `python -m shiftplan.city_map ...`) читают `graph_city_data.js`; тест в CI.
- **Проверка:** `39 023 / 81 508 / 24` на smoke-сценарии.

### MAP-04 — City → snapshot: meta + атомарная запись
- **Этап:** M3 · **Pri:** P0 · **Статус:** todo · **Зависит:** MAP-03
- **Findings:** T-05, F-05, F-20
- **Файлы:** `backend/shiftplan/shiftplan/city_map.py`, `snapshot.py`, `cli.py`,
  `data/examples/city_map_scenario_smoke.json`
- **Цель:** городской сценарий должен выпускать валидный snapshot без ручной правки JSON.
- **Шаги:** пробросить `zone/tz/scale_start_utc` из сценария в `meta`; валидировать
  до записи; писать план после успешного snapshot (temp + rename) или по флагу.
- **Acceptance:** city input со `scale_start_utc` → `--snapshot` успешен; без поля —
  понятная ошибка до записи плана.
- **Проверка:** city smoke + `--snapshot` → `snapshot written`, `validate_store=True`.

### MAP-05 — Polyline-геометрия рёбер end-to-end
- **Этап:** M3 · **Pri:** P1 · **Статус:** todo · **Зависит:** MAP-03
- **Findings:** T-08, F-09
- **Файлы:** `backend/shiftplan/shiftplan/model.py`, `plows.py`, `loading.py`,
  `snapshot.py`, `analytics/match.py`
- **Цель:** план, валы и матчинг идут по реальным изогнутым дорогам, а не по прямым.
- **Шаги:** `edge_geometry` → полная полилиния (fallback 2 узла); `offset_right`
  для полилиний; сохранять `edge_ids`; matcher использует полилинию; тест на 3+ точки.
- **Acceptance:** `plan.vehicles[].timeline[].geometry.coordinates.length > 2`;
  визуально совпадает с графом; матчер не хуже на прямых.
- **Проверка:** city-ребро с `geometry` в плане/снимке.

### MAP-06 — Snapshot хранит geometry и версию схемы
- **Этап:** M3 · **Pri:** P1 · **Статус:** todo · **Зависит:** MAP-04, MAP-05
- **Findings:** F-09
- **Файлы:** `backend/shiftplan/shiftplan/snapshot.py`, `docs/legacy/CONTRACT.md`
- **Цель:** снимок самодостаточен для аудита и повторного матчинга.
- **Шаги:** добавить `geometry` в `_GRAPH_FIELDS` (или отдельный флаг); хранить
  `graph_schema_version`; обратная совместимость со старыми снимками.
- **Acceptance:** snapshot содержит геометрию/версию; старый снимок читается.
- **Проверка:** roundtrip snapshot → validate → match.

### MAP-07 — Пространственный индекс GPS-матчера
- **Этап:** M4 · **Pri:** P1 · **Статус:** todo · **Зависит:** MAP-05
- **Findings:** T-09, F-10
- **Файлы:** `backend/shiftplan/shiftplan/analytics/match.py`, `tests/`
- **Цель:** матчинг смены не занимает десятки минут на городском графе.
- **Шаги:** grid по bbox (~100–200 м) или R-tree; кандидаты только в радиусе
  `match_radius_m`; benchmark 81k рёбер / 100 точек; порог в тесте.
- **Acceptance:** 100 точек < 0.5–1 с; качество на demo не падает; память приемлема.
- **Проверка:** benchmark повторяется в CI или отдельном perf-job.

### MAP-08 — Светофоры signals_osm/ksodd в роутере
- **Этап:** M4 · **Pri:** P2 · **Статус:** todo · **Зависит:** MAP-02
- **Файлы:** `data/maps/signals_osm.js`, `signals_ksodd.js`,
  `backend/shiftplan/shiftplan/router.py`, `data/README.md`
- **Цель:** светофоры влияют на время проезда и не теряются при импорте.
- **Шаги:** описать формат сигналов; нормализовать точки/адреса; связать с рёбрами;
  тест на задержку у светофора.
- **Acceptance:** маршрут учитывает светофоры; несвязанные сигналы логируются.
- **Проверка:** тест с одним светофором на пути.

### MAP-09 — 52 МБ граф: LFS/артефакт/генератор
- **Этап:** M6 · **Pri:** P2 · **Статус:** todo · **Зависит:** —
- **Findings:** T-19, F-19
- **Файлы:** `.gitattributes`, `data/maps/graph_city_data.js`, `frontend/index.html`,
  `data/README.md`
- **Цель:** быстрый clone и адекватный размер репозитория.
- **Шаги:** выбрать Git LFS / release-артефакт / генератор; убрать синхронную
  загрузку 52 МБ из `index.html`; документировать получение данных.
- **Acceptance:** repo/checkout быстрый; приложение работает без изменения UX.
- **Проверка:** свежий clone + запуск по README.

### MAP-10 — Regression-тесты карты и GPS
- **Этап:** M5 · **Pri:** P1 · **Статус:** todo · **Зависит:** MAP-03, MAP-04, MAP-05, MAP-07
- **Findings:** F-23
- **Файлы:** `backend/shiftplan/tests/`, `frontend/test/`
- **Цель:** закрыть дефекты карты тестами, чтобы они не вернулись.
- **Шаги:** тесты на JS-обёртку, city→snapshot, кривую геометрию, benchmark
  матчера, root `city_map.py`.
- **Acceptance:** каждый F-xx по карте имеет тест или решение «не будем».
- **Проверка:** CI ловит поломку JS-обёртки/city→snapshot.

## 3. Алгоритм (ALG)

### ALG-01 — Модель задачи, KPI и ограничения
- **Этап:** M0 · **Pri:** P1 · **Статус:** todo · **Зависит:** —
- **Файлы:** `docs/ARCHITECTURE.md`, `docs/legacy/CONTRACT.md`, `docs/legacy/ANALYTICS.md`
- **Цель:** договориться, что оптимизируем и по каким метрикам считаем успех.
- **Шаги:** описать плуги/погрузчик/самосвалы, смены, проходы, KPI (время, пробег,
  простои, покрытие), ограничения; отметить синтетику.
- **Acceptance:** раздел «Модель и KPI» в архитектуре; KPI используются в приёмке.
- **Проверка:** приёмочный тест ссылается на KPI.

### ALG-02 — Семантика `truck.shift_end_s`
- **Этап:** M1 · **Pri:** P2 · **Статус:** todo · **Зависит:** ALG-01
- **Findings:** T-17, F-21
- **Файлы:** `backend/shiftplan/shiftplan/loading.py`, `make_input.py`,
  `docs/legacy/CONTRACT.md`
- **Цель:** убрать двусмысленность: либо учитываем конец смены самосвала, либо
  удаляем поле из контракта.
- **Шаги:** решить судьбу поля; реализовать учёт в цикле погрузки и метриках или
  удалить; обновить примеры/доки; тест.
- **Acceptance:** самосвал с ранним `shift_end_s` не получает рейсы после конца
  смены (или поле удалено и задокументировано).
- **Проверка:** тест на ранний конец смены.

### ALG-03 — Тесты без HGS (fixture/marker/swgi)
- **Этап:** M2 · **Pri:** P0 · **Статус:** todo · **Зависит:** —
- **Findings:** T-03, F-03
- **Файлы:** `backend/shiftplan/tests/conftest.py`, `test_shiftplan.py`,
  `test_hgs_engine.py`, `test_snapshot.py`
- **Цель:** проект проверяется «из коробки» без C++ бинарника.
- **Шаги:** session-fixture `hgs_binary` (skip с сообщением); маркер `requires_hgs`;
  инвариантные тесты на `engine="swgi"`; `test_default_engine_is_hgs` — skip без бинарника.
- **Acceptance:** без HGS `pytest -q` → 0 failed/errors; с HGS → зелёный;
  `-m "not requires_hgs"` зелёный.
- **Проверка:** прогон в окружении без `backend/hgs/core/build/hgs[.exe]`.

### ALG-04 — Совместимость Python 3.10 (`Z`-время)
- **Этап:** M2 · **Pri:** P0 · **Статус:** todo · **Зависит:** —
- **Findings:** T-04, F-04
- **Файлы:** `backend/shiftplan/shiftplan/analytics/gps.py`, `snapshot.py`,
  `match.py`, `README.md`, `.github/workflows/ci.yml`
- **Цель:** заявленный Python 3.10+ реально работает с `...Z`.
- **Шаги:** helper `parse_iso8601` с `replace("Z","+00:00")`; использовать в
  `gps.parse_timestamp` и `snapshot._parse_utc`; тест с `Z`; матрица CI 3.10/3.12
  (или поднять минимум до 3.11 и обновить доки).
- **Acceptance:** tracker/GPS с `Z` работают на 3.10; CI matrix зелёный.
- **Проверка:** `python3.10 -m pytest tests -q`.

### ALG-05 — Excel roundtrip сохраняет калибровку
- **Этап:** M3 · **Pri:** P1 · **Статус:** todo · **Зависит:** ALG-03
- **Findings:** T-06, F-07
- **Файлы:** `backend/shiftplan/xlsx_io.py`, `tests/`, `docs/legacy/CONTRACT.md`
- **Цель:** утверждённый профиль калибровки не теряется при обмене через Excel.
- **Шаги:** экспорт/импорт `calibration_profile` (лист `meta`,
  `calibration_profile_json`); решить судьбу `geometry`; тест roundtrip.
- **Acceptance:** `cost_profile_fingerprint` до/после roundtrip совпадает;
  `cost_profile_version` стабилен; доки обновлены.
- **Проверка:** roundtrip с approved-профилем сохраняет поле.

### ALG-06 — Параметризовать target edges в simulate
- **Этап:** M3 · **Pri:** P1 · **Статус:** todo · **Зависит:** ALG-01
- **Findings:** T-07, F-08
- **Файлы:** `backend/shiftplan/analytics/simulate.py`, `demo.py`,
  `docs/legacy/ANALYTICS.md`
- **Цель:** генератор смен работает на любом графе, а не только на demo `E1/E2/I1/I2`.
- **Шаги:** `--target-edge-ids` / `meta.target_edges`; дефолт demo только для demo;
  при отсутствии целевых — предупреждение и `target_group_obs=0`.
- **Acceptance:** generic `--map` не молчит; demo воспроизводится; калибровка не
  получает фиктивную выборку.
- **Проверка:** запуск на графе без demo-ID.

### ALG-07 — Идентичность заданий в compare/audit
- **Этап:** M3 · **Pri:** P1 · **Статус:** todo · **Зависит:** ALG-03
- **Findings:** T-10, F-11
- **Файлы:** `backend/shiftplan/shiftplan/analytics/compare.py`,
  `tests/test_compare_regressions.py`
- **Цель:** перевыдача задания не даёт ложных `missing_pass`/`late`.
- **Шаги:** ключ использования `(plan_version_id, task_id)` (или
  `(vehicle_id, task_id, start_utc)`); учитывать `effective_from_utc`.
- **Acceptance:** нет ложных событий после перевыдачи; старые версии не переписываются.
- **Проверка:** regression-тест с коллизией ordinal.

### ALG-08 — HGS и не-ASCII пути Windows
- **Этап:** M4 · **Pri:** P1 · **Статус:** todo · **Зависит:** ALG-03
- **Findings:** T-11, F-12
- **Файлы:** `backend/shiftplan/shiftplan/hgs_plows.py`, `backend/hgs/core/README.md`,
  `tests/test_hgs_engine.py`
- **Цель:** HGS работает на типичной русской Windows-машине.
- **Шаги:** режим `subprocess.run([binary,"-","-"], input=..., capture_output=True)`;
  fallback на ASCII-short temp; понятная ошибка; тест с кириллическим `%TEMP%`.
- **Acceptance:** HGS работает при не-ASCII `TEMP`; таймауты/ошибки понятны.
- **Проверка:** `SHIFTPLAN_HGS` + `TEMP=C:\Users\Иван\Temp` → план.

### ALG-09 — Валидация HGS: таймауты, ошибки, качество
- **Этап:** M4 · **Pri:** P1 · **Статус:** todo · **Зависит:** ALG-03, ALG-08
- **Findings:** F-20
- **Файлы:** `backend/hgs/core/hgs.cpp`, `hgs_plows.py`, `tests/test_hgs_engine.py`
- **Цель:** HGS не возвращает «успех» с пустыми маршрутами и не падает `KeyError`.
- **Шаги:** валидировать `time_limit_s > 0`; оборачивать `svc_by_tid` в
  `HgsValidationError`; benchmark качества HGS vs SWGI на фикстуре.
- **Acceptance:** negative-тест `--hgs-time-limit 0` даёт понятную ошибку; decode
  не бросает `KeyError`; отчёт сравнения движков.
- **Проверка:** тесты на нулевой лимит и битый выход.

### ALG-10 — Упаковка: pyproject, extras, lock
- **Этап:** M5 · **Pri:** P2 · **Статус:** todo · **Зависит:** ALG-03
- **Findings:** T-18, F-22
- **Файлы:** `pyproject.toml` (новый), `README.md`, `.github/workflows/ci.yml`
- **Цель:** воспроизводимая установка одной командой.
- **Шаги:** `pyproject.toml` с `requires-python`, extras `test/excel`,
  `[tool.pytest.ini_options]`, constraints/lock; CI использует lock.
- **Acceptance:** чистая установка по README; CI не ломается от нового pytest/openpyxl.
- **Проверка:** `pip install -e .[test,excel]` в чистом venv.

### ALG-11 — Развести пакеты `analytics`
- **Этап:** M5 · **Pri:** P2 · **Статус:** todo · **Зависит:** —
- **Findings:** T-20, F-15
- **Файлы:** `backend/shiftplan/analytics/`, `backend/shiftplan/shiftplan/analytics/`,
  `demo.py`, `simulate.py`
- **Цель:** убрать путаницу «генератор vs библиотека» и `sys.path` hack.
- **Шаги:** переименовать верхний пакет в `shiftplan/simulator` (или `tools/`);
  убрать `sys.path`; обновить импорты/доки/тесты.
- **Acceptance:** `python -m shiftplan.simulator --help` из корня; тесты без PYTHONPATH.
- **Проверка:** grep по старым импортам пуст.

### ALG-12 — Приёмочные и нагрузочные тесты алгоритма
- **Этап:** M5 · **Pri:** P1 · **Статус:** todo · **Зависит:** ALG-06, ALG-09
- **Findings:** F-23
- **Файлы:** `backend/shiftplan/tests/`, `data/examples/`
- **Цель:** доказать, что план корректен и масштабируется на городском входе.
- **Шаги:** синтетический city-вход; инварианты (каждая задача ровно раз,
  достижимость, габариты); время расчёта; KPI из ALG-01.
- **Acceptance:** приёмочный набор зелёный; бюджет времени зафиксирован.
- **Проверка:** CI/perf-job на city-входе.

## 4. Сайт и инфраструктура (WEB)

### WEB-01 — Пользовательские сценарии, роли, приёмка
- **Этап:** M0 · **Pri:** P1 · **Статус:** todo · **Зависит:** —
- **Файлы:** `docs/product/ROADMAP.md`, `frontend/README.md`
- **Цель:** понять, кто и как пользуется продуктом, и что считаем «готово».
- **Шаги:** сценарии диспетчера и аналитика; экраны; роли; приёмочные критерии
  продукта (не только кода).
- **Acceptance:** сценарии + критерии приёмки в ROADMAP/README.
- **Проверка:** демо проходит по сценариям.

### WEB-02 — UX/дизайн диспетчерской и city-map
- **Этап:** M1 · **Pri:** P1 · **Статус:** todo · **Зависит:** WEB-01
- **Файлы:** `frontend/index.html`, `frontend/city-map.html`, `frontend/css/style.css`
- **Цель:** понятные экраны «Планирование», «Анализ», «Карта города»; состояния
  загрузки/пусто/ошибка; доступность.
- **Шаги:** прототип/макет; единые состояния; клавиатурная доступность; тексты ошибок.
- **Acceptance:** макет согласован; состояния покрыты; a11y-базовый чеклист.
- **Проверка:** DOM-тест на состояния + ручной smoke.

### WEB-03 — Зафиксировать HTTP API контракт
- **Этап:** M1 · **Pri:** P1 · **Статус:** todo · **Зависит:** WEB-01
- **Файлы:** `docs/API.md`, `backend/api/server.py`, `frontend/js/api.js`
- **Цель:** один контракт Frontend ↔ Backend, стабильные коды ошибок.
- **Шаги:** описать `/api/health`, `/api/maps`, `/api/examples`, `/api/plan`,
  `/api/city/adapt`; схемы запросов/ответов; ошибки; версионирование.
- **Acceptance:** контракт полный; frontend не ходит по файловым путям.
- **Проверка:** контрактные тесты API.

### WEB-04 — Репозиторий, метки, milestones, доска
- **Этап:** M0 · **Pri:** P0 · **Статус:** in-progress · **Зависит:** —
- **Файлы:** `.gitignore`, `docs/product/*`, GitLab/GitHub настройки
- **Цель:** командная работа в одном месте (GitLab или аналог).
- **Шаги:** `git init`, первый коммит; создать проект; milestones `M0…M7`;
  метки из `labels.md`; доска; защита `main`; настройка секретов.
- **Acceptance:** репозиторий запушен; доска и метки созданы; `main` защищён.
- **Проверка:** новый участник клонирует и видит доску.
- **Примечание:** локальный git инициализируется в этой задаче; удалённый проект
  создаётся после `gh auth login` или вручную в GitLab.

### WEB-05 — Большой граф в UI: canvas/LOD/culling
- **Этап:** M4 · **Pri:** P1 · **Статус:** todo · **Зависит:** WEB-02
- **Findings:** T-13, F-14
- **Файлы:** `frontend/js/map.js`, `frontend/js/plan.js`, `frontend/test/`
- **Цель:** городской граф 81k рёбер не вешает вкладку.
- **Шаги:** canvas-слой для базового графа; culling по viewport; LOD; предупреждение
  при > N рёбер; тест с синтетическим 50k графом.
- **Acceptance:** city input не вешает вкладку; интерактивность сохранена; demo без
  регрессий.
- **Проверка:** node-тест `setBaseGraph` на 50k рёбер + ручной smoke.

### WEB-06 — Frontend-аналитика: без XSS/CSV-инъекций
- **Этап:** M4 · **Pri:** P2 · **Статус:** todo · **Зависит:** WEB-03
- **Findings:** F-13
- **Файлы:** `frontend/js/analytics.js`, `frontend/js/gps.js`, `frontend/test/`
- **Цель:** импорт GPS и отчёты безопасны и не ломают таблицу.
- **Шаги:** экранирование HTML; нейтрализация CSV-инъекций; понятные ошибки импорта;
  DOM-тесты.
- **Acceptance:** `<script>`/`=cmd` в данных не исполняются; ошибки видны.
- **Проверка:** DOM-тест с вредоносными значениями.

### WEB-07 — Отозвать ключ Polza, убрать секрет
- **Этап:** M5 · **Pri:** P0 · **Статус:** todo · **Зависит:** —
- **Findings:** T-01, F-01
- **Файлы:** `opencode.json` (вне репозитория), `.gitignore`, env
- **Цель:** секрет не лежит открытым текстом.
- **Шаги:** отозвать ключ в Polza; заменить на `{env:POLZA_API_KEY}`; проверить
  историю/архивы; при необходимости очистить историю.
- **Acceptance:** в файлах нет значения ключа (только env-переменная); приложение
  стартует с env-ключом; ключ отозван.
- **Проверка:** поиск по префиксу ключа → 0 совпадений в репозитории.

### WEB-08 — Web API hardening (SQLite/XSS/GPS)
- **Этап:** M5 · **Pri:** P1 · **Статус:** todo · **Зависит:** WEB-03
- **Findings:** T-12, F-13
- **Файлы:** `backend/shiftplan/shiftplan/analytics/web.py`, `protocol.py`, `tests/`
- **Цель:** локальный пилот не теряет данные и не исполняет чужой HTML.
- **Шаги:** lock вокруг `ProtocolStore` или connection-per-request; escape `shift_id`;
  `unquote` пути; `/gps-imports` → реальный импорт или 501; тест на XSS и параллель.
- **Acceptance:** нет `database is locked` при двух потоках; `<script>` в shift_id
  не исполняется; API не врёт.
- **Проверка:** `ThreadingHTTPServer` + 10 параллельных PATCH.

### WEB-09 — Docs source of truth по entry points
- **Этап:** M5 · **Pri:** P2 · **Статус:** todo · **Зависит:** —
- **Findings:** T-14, F-16
- **Файлы:** `README.md`, `docs/legacy/START_HERE.md`, `CITY_MAP.md`,
  `frontend/README.md`, `plows.py`
- **Цель:** все команды из документации реально работают на чистом checkout.
- **Шаги:** убрать `.web-site-checkout`; починить пример xlsx; синхронизировать
  entry points city_map; обновить докстринги.
- **Acceptance:** каждая документированная команда выполняется; нет битых путей.
- **Проверка:** smoke-скрипт команд из README в CI.

### WEB-10 — CI: web/city/lint/python-matrix
- **Этап:** M6 · **Pri:** P2 · **Статус:** todo · **Зависит:** ALG-03, MAP-03
- **Findings:** T-16, F-18
- **Файлы:** `.github/workflows/ci.yml`, `docs/product/README.md`
- **Цель:** регрессии карты/UI/линта ловятся автоматически.
- **Шаги:** jobs `web`, `city`, `lint`, `python-matrix`; smoke-команды из README;
  (опционально) `.gitlab-ci.yml` с теми же шагами под Linux.
- **Acceptance:** PR с поломкой city_map JS падает в CI; версии Python 3.10/3.12.
- **Проверка:** намеренно сломанный PR → красный pipeline.

### WEB-11 — Cleanup: мёртвый код, ruff/vulture
- **Этап:** M6 · **Pri:** P2 · **Статус:** todo · **Зависит:** ALG-11
- **Findings:** T-15, F-17
- **Файлы:** `backend/shiftplan/shiftplan/hgs_plows.py`, `plows.py`,
  `backend/shiftplan/analytics/demo.py`, `xlsx_io.py`
- **Цель:** меньше ложного ощущения покрытия и лишних O(N²) расчётов.
- **Шаги:** удалить/использовать `travel_matrix`, `PlowTask.tid`,
  `_plan_variant_metrics`; починить перезапись `missing`; `ruff`/`vulture` в CI.
- **Acceptance:** `ruff check` без unused; grep по именам пуст.
- **Проверка:** линт в CI.

### WEB-12 — Релиз: версия, запуск, чеклист
- **Этап:** M6 · **Pri:** P1 · **Статус:** todo · **Зависит:** WEB-10, MAP-04, ALG-10
- **Файлы:** `README.md`, `pyproject.toml`, `docs/product/ROADMAP.md`, тег
- **Цель:** воспроизводимый запуск продукта одной командой и понятный релиз.
- **Шаги:** версия/тег; инструкция запуска; чеклист релиза (данные, секреты,
  тесты, артефакты); smoke на чистой машине.
- **Acceptance:** по инструкции продукт поднимается с нуля; чеклист пройден.
- **Проверка:** чистый venv + `python backend/api/server.py --port 8080`.

### WEB-13 — Post-release: мониторинг и поддержка
- **Этап:** M7 · **Pri:** P2 · **Статус:** todo · **Зависит:** WEB-12
- **Файлы:** `docs/product/ROADMAP.md`, `docs/`
- **Цель:** продукт живёт после релиза.
- **Шаги:** логи/метрики, сбор обратной связи, SLA/ответственный, план v2.
- **Acceptance:** есть владелец поддержки и канал обратной связи; метрики снимаются.
- **Проверка:** еженедельный обзор метрик.

### WEB-14 — Onboarding, CONTRIBUTING, шаблоны
- **Этап:** M1 · **Pri:** P2 · **Статус:** todo · **Зависит:** WEB-04
- **Файлы:** `CONTRIBUTING.md` (новый), `.gitlab/issue_templates/` или
  `.github/ISSUE_TEMPLATE/`, `.gitlab/merge_request_templates/`
- **Цель:** новый участник стартует без вопросов.
- **Шаги:** правила веток/коммитов/PR; шаблоны issue/MR; быстрый старт.
- **Acceptance:** CONTRIBUTING + шаблоны в репозитории.
- **Проверка:** новый участник проходит onboarding по документу.
