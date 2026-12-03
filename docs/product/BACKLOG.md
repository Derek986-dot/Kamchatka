# BACKLOG — мастер-доска задач

> Источник правды по задачам. Сгруппировано по трём предметам:
> **Карта (MAP)**, **Алгоритм (ALG)**, **Сайт (WEB)**.
> Путь продукта: Discovery → Проектирование → MVP → Данные → Производительность →
> Безопасность → Релиз → Поддержка (этапы M0…M7, см. `ROADMAP.md`).

Обозначения: `Pri` — P0 блокер / P1 важно / P2 улучшение;
`Статус` — `todo` / `ready` / `in-progress` / `review` / `done` / `blocked`;
`Findings` — ссылка на дефект в `docs/PROJECT_ANALYSIS.md`.

## 1. Сводная таблица


> Источник правды по статусам — GitHub issues и Project-доска. Таблица ниже
> синхронизирована на 2026-11-24 (после влития карты и релиза 0.1.0).
| ID | Предмет | Этап | Pri | Статус | Задача | Зависит | Findings |
|---|---|---|---|---|---|---|---|
| MAP-01 | Карта | M0 | P1 | done | Инвентаризация источников карты | — | — |
| MAP-02 | Карта | M1 | P1 | done | JSON-схема и валидатор городского графа | MAP-01 | F-09 |
| MAP-03 | Карта | M2 | P0 | done | Канонический city_map с JS-обёрткой | MAP-02 | T-02, F-02, F-06 |
| MAP-04 | Карта | M3 | P0 | done | City → snapshot: meta + атомарная запись | MAP-03 | T-05, F-05, F-20 |
| MAP-05 | Карта | M3 | P1 | done | Polyline-геометрия рёбер end-to-end | MAP-03 | T-08, F-09 |
| MAP-06 | Карта | M3 | P1 | done | Snapshot хранит geometry и версию схемы | MAP-04, MAP-05 | F-09 |
| MAP-07 | Карта | M4 | P1 | done | Пространственный индекс GPS-матчера | MAP-05 | T-09, F-10 |
| MAP-08 | Карта | M4 | P2 | done | Светофоры signals_osm/ksodd в роутере | MAP-02 | — |
| MAP-09 | Карта | M6 | P2 | done | 52 МБ граф: LFS/артефакт/генератор | — | T-19, F-19 |
| MAP-10 | Карта | M5 | P1 | done | Regression-тесты карты и GPS | MAP-03,04,05,07 | F-23 |
| ALG-01 | Алгоритм | M0 | P1 | done | Модель задачи, KPI и ограничения | — | — |
| ALG-02 | Алгоритм | M1 | P2 | done | Семантика `truck.shift_end_s` | ALG-01 | T-17, F-21 |
| ALG-03 | Алгоритм | M2 | P0 | done | Тесты без HGS (fixture/marker/greedy helper) | — | T-03, F-03 |
| ALG-04 | Алгоритм | M2 | P0 | done | Совместимость Python 3.10 (`Z`-время) | — | T-04, F-04 |
| ALG-05 | Алгоритм | M3 | P1 | done | Excel roundtrip сохраняет калибровку | ALG-03 | T-06, F-07 |
| ALG-06 | Алгоритм | M3 | P1 | done | Параметризовать target edges в simulate | ALG-01 | T-07, F-08 |
| ALG-07 | Алгоритм | M3 | P1 | done | Идентичность заданий в compare/audit | ALG-03 | T-10, F-11 |
| ALG-08 | Алгоритм | M4 | P1 | done | HGS и не-ASCII пути Windows | ALG-03 | T-11, F-12 |
| ALG-09 | Алгоритм | M4 | P1 | done | Валидация HGS: таймауты, ошибки, качество | ALG-03, ALG-08 | F-20 |
| ALG-10 | Алгоритм | M5 | P2 | done | Упаковка: pyproject, extras, lock | ALG-03 | T-18, F-22 |
| ALG-11 | Алгоритм | M5 | P2 | done | Развести пакеты `analytics` | — | T-20, F-15 |
| ALG-12 | Алгоритм | M5 | P1 | done | Приёмочные и нагрузочные тесты алгоритма | ALG-06, ALG-09 | F-23 |
| ALG-13 | Алгоритм | M4 | P1 | done | Контракт операторского цикла «разбор → калибровка» | — | F-23 |
| ALG-14 | Алгоритм | M4 | P1 | done | Хранилище наблюдений и решений оператора | ALG-13 | F-23 |
| ALG-15 | Алгоритм | M4 | P1 | done | Покрытие смены: missing/extra/repeat по (edge, pass) | ALG-14 | F-23 |
| ALG-16 | Алгоритм | M5 | P1 | done | Кандидат калибровки: сформировать/одобрить/откатить | ALG-14, ALG-15 | F-23 |
| ALG-17 | Алгоритм | M4 | P1 | done | CLI и API операторского цикла end-to-end | ALG-13…16 | F-23 |
| ALG-18 | Алгоритм | M4 | P1 | done | Edge policy: веса, скипы и формат | ALG-17 | F-23 |
| ALG-19 | Алгоритм | M4 | P1 | done | Router/HGS: cost vs duration и веса задач | ALG-18 | F-23 |
| ALG-20 | Алгоритм | M5 | P1 | done | Обучение edge policy по подтверждённым событиям | ALG-18, ALG-19 | F-23 |
| WEB-01 | Сайт | M0 | P1 | done | Пользовательские сценарии, роли, приёмка | — | — |
| WEB-02 | Сайт | M1 | P1 | todo | UX/дизайн диспетчерской и city-map | WEB-01 | — |
| WEB-03 | Сайт | M1 | P1 | done | Зафиксировать HTTP API контракт | WEB-01 | — |
| WEB-04 | Инфра | M0 | P0 | in-progress | Репозиторий, метки, milestones, доска | — | — |
| WEB-05 | Сайт | M4 | P1 | todo | Большой граф в UI: canvas/LOD/culling | WEB-02 | T-13, F-14 |
| WEB-06 | Сайт | M4 | P2 | todo | Frontend-аналитика: без XSS/CSV-инъекций | WEB-03 | F-13 |
| WEB-07 | Инфра | M5 | P0 | todo | Отозвать ключ Polza, убрать секрет | — | T-01, F-01 |
| WEB-08 | Сайт | M5 | P1 | todo | Web API hardening (SQLite/XSS/GPS) | WEB-03 | T-12, F-13 |
| WEB-09 | Сайт | M5 | P2 | todo | Docs source of truth по entry points | — | T-14, F-16 |
| WEB-10 | Инфра | M6 | P2 | todo | CI: web/city/lint/python-matrix | ALG-03, MAP-03 | T-16, F-18 |
| WEB-11 | Инфра | M6 | P2 | todo | Cleanup: мёртвый код, ruff/vulture | ALG-11 | T-15, F-17 |
| WEB-12 | Инфра | M6 | P1 | done | Релиз: версия, запуск, чеклист | WEB-10, MAP-04, ALG-10 | — |
| WEB-13 | Инфра | M7 | P2 | todo | Post-release: мониторинг и поддержка | WEB-12 | — |
| WEB-14 | Инфра | M1 | P2 | done | Onboarding, CONTRIBUTING, шаблоны | WEB-04 | — |
| WEB-15 | Сайт | M6 | P2 | todo | Operator dashboard v1: очередь, решения, калибровка | WEB-12 | F-13 |
| WEB-16 | Сайт | M6 | P2 | todo | UI: политика рёбер и объяснение изменений | WEB-15 | F-13 |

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

### ALG-03 — Тесты без HGS (fixture/marker/greedy helper)
- **Этап:** M2 · **Pri:** P0 · **Статус:** todo · **Зависит:** —
- **Findings:** T-03, F-03
- **Файлы:** `tests/conftest.py`, `test_shiftplan.py`,
  `test_hgs_engine.py`, `test_snapshot.py`, `tests/support/greedy_planner.py`
- **Цель:** проект проверяется «из коробки» без C++ бинарника.
- **Шаги:** session-fixture `hgs_binary` (skip с сообщением); маркер `requires_hgs`;
  инвариантные тесты через тестовый `build_greedy_plan` (не продакшен-движок) поддержка
  сравнения без HGS.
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
  `HgsValidationError`; benchmark качества HGS на фикстуре.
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

## 5. Развёрнутые карточки открытых задач

Формат: **что сделать → как сделать → краткий пример → чеклист → проверка**.
Актуальные статусы и обсуждение — в GitHub issues (этот раздел синхронизирован с их body).
Закрытые `ALG-13…ALG-20` описаны только в issues/`backend/README.md`.

### MAP-02 — JSON-схема и валидатор городского графа

**Этап:** M1 · P1 · закрывает F-23 · зависит от MAP-01 (закрыт)
**Файлы:** `backend/city_map.py`, `backend/shiftplan/shiftplan/city_map.py`, `data/README.md`, `backend/shiftplan/tests/test_city_map.py`

### Что сделать
- Формально описать схему городского графа: `nodes[{id,lon,lat}]`, `edges[{id,u,v,length_m,width_m,...}]`, необязательная `geometry`.
- Сделать валидатор, который возвращает адресные ошибки («edges[i].u не найден», «geometry < 2 точек»), а не падает трейсбеком.
- Прогнать `graph_city_data.js` через валидатор в тесте и в CI.

### Как сделать
1. Описать поля и типы в `data/README.md` §1 (обязательность, единицы, `geometry` — полилиния WGS84).
2. Добавить чистую функцию `validate_city_graph(graph) -> list[str]` без I/O; покрыть: уникальность `nodes.id`, `edges.u/v` существуют, `length_m > 0`, `geometry >= 2` точек, допустимые `lanes/oneway`.
3. Вызвать валидатор в `load_city_graph` до `build_shiftplan_input`; при непустом списке — `CityMapError` с перечнем.
4. Тесты: валидный граф проходит; граф без `u`, с `length_m=0`, с `geometry=[1 точка]` даёт сообщение с `edge.id`.
5. Синхронизировать пакетную копию (или закрыть её через MAP-03).

### Краткий пример
```bat
python backend\city_map.py data\maps\graph_city_data.js ^
  data\examples\city_map_scenario_smoke.json out\input_city.json --diag out\diag.json
:: ожидаемо: без ошибок, diag.required_selected = 24
```

### Чеклист
- [ ] Схема и правила описаны в `data/README.md`.
- [ ] `validate_city_graph` используется загрузчиком, а не только тестами.
- [ ] Ошибка указывает конкретный `edges[i].id` и поле.
- [ ] Тест с `window.GRAPH_DATA={...};` проходит.
- [ ] CI зелёный (city job).

### Проверка
`pytest backend/shiftplan/tests/test_city_map.py -q` + ручной прогон команды выше.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-03 — Канонический city_map с JS-обёрткой

**Этап:** M2 · P0 · закрывает F-02/F-06 · зависит от MAP-02 (#4)
**Файлы:** `backend/city_map.py`, `backend/shiftplan/shiftplan/city_map.py`, `backend/shiftplan/tests/test_city_map.py`, `docs/legacy/CITY_MAP.md`

### Что сделать
- Оставить одну реализацию `load_city_graph`, которая читает и чистый JSON, и `window.GRAPH_DATA={...};`.
- Убрать расхождение: сейчас корневой `backend/city_map.py` умеет JS-обёртку, а `shiftplan/city_map.py` — только `json.load`.
- Обе документированные команды должны давать одинаковый результат.

### Как сделать
1. Вынести реализацию в пакет: `backend/shiftplan/shiftplan/city_graph.py` (`load_city_graph`, `build_shiftplan_input`, `CityMapError`).
2. `backend/city_map.py` сделать тонким CLI-адаптером (`main()` + импорт из пакета или `sys.path` один раз).
3. `shiftplan/city_map.py` — re-export публичных имён для обратной совместимости тестов/импортов.
4. Тест-параметризация: один и тот же сценарий читает `.js` и `.json`; на выходе 39 023 узла, 81 508 дуг (2 нулевой длины отброшены из 81 510), `required_selected=24`.
5. Обновить `docs/legacy/CITY_MAP.md` и `backend/README.md`: одна команда, один модуль.

### Краткий пример
```bat
:: обе команды должны работать
python backend\city_map.py data\maps\graph_city_data.js data\examples\city_map_scenario_smoke.json out\a.json
cd backend\shiftplan
python -m shiftplan.city_map ..\..\data\maps\graph_city_data.js ..\..\data\examples\city_map_scenario_smoke.json ..\..\out\b.json
:: a.json и b.json совпадают по meta/nodes/edges/vehicles
```

### Чеклист
- [ ] `grep -R "def load_city_graph" backend` находит одну реализацию.
- [ ] JS-обёртка читается обеими командами.
- [ ] Есть тест на `.js`-обёртку в CI.
- [ ] Документация ссылается на один вход.

### Проверка
`pytest backend/shiftplan/tests/test_city_map.py -q` и сравнение `a.json`/`b.json`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-04 — City → snapshot: meta + атомарная запись

**Этап:** M3 · P0 · закрывает F-05/F-20 · зависит от MAP-03 (#5)
**Файлы:** `backend/city_map.py`, `backend/shiftplan/shiftplan/cli.py`, `backend/shiftplan/shiftplan/snapshot.py`, `data/examples/city_map_scenario_smoke.json`

### Что сделать
- Пробрасывать `zone`, `tz`, `scale_start_utc` из сценария/CLI в `meta` входного JSON.
- Не выпускать частичный результат: либо план и snapshot, либо понятная ошибка без файлов.
- Проверять предусловия snapshot до записи плана.

### Как сделать
1. В `build_shiftplan_input` переносить `meta.zone/tz/scale_start_utc` из сценария без потерь.
2. Добавить CLI-флаги `--zone`, `--tz`, `--scale-start-utc` и проброс в `meta`.
3. В `cli.py`: сначала собрать snapshot во временный файл (`out/snap.json.tmp`), затем атомарно `os.replace` план и snapshot; при ошибке удалить `.tmp`.
4. Валидировать `scale_start_utc` до расчёта: без него — ошибка «meta.scale_start_utc обязателен для --snapshot».
5. Тест: city-сценарий + `--snapshot` → `validate_store(store)==True`; без поля → код 2 и нет `out/plan.json`.

### Краткий пример
```bat
cd backend\shiftplan
python -m shiftplan.cli ..\..\out\input_city.json out\plan.json ^
  --snapshot out\snap.json --engine hgs
:: ожидаемо: plan.json и snap.json, validate_store ok
```

### Чеклист
- [ ] Сценарий с `scale_start_utc` даёт валидный snapshot.
- [ ] Без `scale_start_utc` — ошибка до записи плана.
- [ ] Нет файлов-полуфабрикатов при сбое.
- [ ] Тест city→snapshot в CI (расширение city job).

### Проверка
`pytest backend/shiftplan/tests/test_city_map.py backend/shiftplan/tests/test_snapshot.py -q`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-05 — Polyline-геометрия рёбер end-to-end

**Этап:** M3 · P1 · закрывает F-09 · зависит от MAP-03 (#5)
**Файлы:** `backend/shiftplan/shiftplan/model.py`, `plows.py`, `loading.py`, `snapshot.py`, `analytics/match.py`

### Что сделать
- Использовать реальную `geometry` ребра (полилинию), а не отрезок `from_node → to_node`.
- Сдвиг вала (`offset_right`) должен работать для полилинии, а не только для двух точек.
- Проверить, что план/валы/матчер не ломаются на прямых рёбрах.

### Как сделать
1. `Problem.edge_geometry(edge)` возвращает `edge["geometry"]`, если точек ≥ 2, иначе fallback на два узла.
2. Переписать `offset_right(line, dist_m)` для N точек: сдвиг каждого сегмента + соединение соседних (miter/средний вектор), не создавать самопересечений на 180°.
3. Проверить потребителей: `plows` (проходы), `loading` (валы), `snapshot.steps_from_plan`, `match` (кандидаты/проекция).
4. Тест: ребро из 3+ точек → в `plan.vehicles[].timeline[].geometry.coordinates` больше 2 точек; на прямом ребре результат совпадает с прежним.
5. Визуально сверить с `city-map.html` на изогнутой улице.

### Краткий пример
```python
# проверка после расчёта
plan = json.load(open("out/plan_city.json", encoding="utf-8"))
for v in plan["vehicles"]:
    for step in v["timeline"]:
        c = (step.get("geometry") or {}).get("coordinates") or []
        if len(c) > 2:
            print("polyline ok:", v["id"], len(c))
            break
```

### Чеклист
- [ ] Геометрия берётся из полилинии, fallback сохранён.
- [ ] Валы не «уезжают» на изогнутых участках.
- [ ] Snapshot хранит ту же геометрию (см. MAP-06).
- [ ] Есть тест на кривое ребро и на прямое.

### Проверка
`pytest backend/shiftplan/tests -q` + сравнение плана на city-сценарии до/после.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-06 — Snapshot хранит geometry и версию схемы

**Этап:** M3 · P1 · закрывает F-09 · зависит от MAP-04, MAP-05
**Файлы:** `backend/shiftplan/shiftplan/snapshot.py`, `backend/shiftplan/tests/test_snapshot.py`, `docs/legacy/CONTRACT.md`

### Что сделать
- Снимок должен быть самодостаточным: геометрия рёбер и версия схемы графа внутри.
- Старые снимки без новых полей должны читаться (обратная совместимость).

### Как сделать
1. Добавить `geometry` в `_GRAPH_FIELDS` (сжатое и полное представление) и `graph_schema_version` в `graph`.
2. Повысить `store_schema`/`schema_version` только если формат несовместим; иначе — новые опциональные поля.
3. Читатель: отсутствие `geometry` — не ошибка; `validate_store` принимает обе версии.
4. Тест: новый снимок содержит полилинии; старый `snapshot_minimal.json` читается без изменений.

### Краткий пример
```json
{"store_schema":"shiftplan-snapshot-store/1",
 "graph":{"version":"<hex>","schema_version":"city-graph/1","nodes":[],"edges":[]},
 "versions":[{"...":"..."}]}
```

### Чеклист
- [ ] `geometry` есть в `graph.edges` снимка.
- [ ] `graph_schema_version` фиксируется.
- [ ] Старый снимок проходит `validate_store`.
- [ ] Контракт `CONTRACT.md` обновлён.

### Проверка
`pytest backend/shiftplan/tests/test_snapshot.py -q`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-07 — Пространственный индекс GPS-матчера

**Этап:** M4 · P1 · закрывает F-10 · зависит от MAP-05
**Файлы:** `backend/shiftplan/shiftplan/analytics/match.py`, `backend/shiftplan/tests/`

### Что сделать
- Убрать перебор всех рёбер для каждой GPS-точки (`O(points × edges)`).
- Уложить матчинг смены в интерактив: 100 точек на 81k рёбер — меньше секунды.
- Не ухудшить качество на demo.

### Как сделать
1. Построить грид по bbox: клетка 100–200 м, в каждой — id рёбер, пересекающих клетку (по bbox ребра).
2. В `_edge_candidates` брать только клетки в радиусе `profile.match_radius_m` + запас на клетку; проверять расстояние как сейчас.
3. Кэшировать индекс на граф (собирать один раз на прогон).
4. Benchmark-скрипт: 81k рёбер / 100 точек; результат и порог зафиксировать в тесте (например, < 1 с, с запасом на CI).
5. Проверить память и качество на `gps_minimal.csv` и demo-смене.

### Краткий пример
```python
from shiftplan.analytics.match import EdgeSpatialIndex

idx = EdgeSpatialIndex(edges, nodes, cell_m=150)
cand = idx.near(lat, lon, radius_m=40.0)  # вместо перебора edges
```

### Чеклист
- [ ] Нет полного перебора рёбер на точку.
- [ ] 100 точек < 0.5–1 с на 81k рёбер.
- [ ] Качество demo не падает (события те же).
- [ ] Параметры индекса задокументированы.

### Проверка
`python -m pytest tests -q` + benchmark-прогон из `docs/PROJECT_ANALYSIS.md` §6.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-08 — Светофоры signals_osm/ksodd в роутере

**Этап:** M4 · P2 · зависит от MAP-02 (#4)
**Файлы:** `data/maps/signals_osm.js`, `data/maps/signals_ksodd.js`, `backend/city_map.py`, `backend/shiftplan/shiftplan/router.py`, `data/README.md`

### Что сделать
- Светофоры должны влиять на время маршрута, а не лежать отдельным файлом.
- OSM-точки привязать к узлам графа; перечень КСОДД без координат — логировать, не терять молча.

### Как сделать
1. Загрузчик JS-массивов `window.OSM_SIGNALS_DATA` / `window.KSODD_SIGNALS` (тот же приём среза префикса).
2. Привязка: ближайший узел в радиусе 20–30 м; дубликаты по узлу схлопывать.
3. Сценарий/CLI `--signals` → в `traffic_lights[]` писать `node`, `avg_delay_s` (по умолчанию 20 с или `cycle_s/2` из КСОДД, если есть).
4. Диагностика: `signals.matched`, `signals.unmatched`, `signals.duplicates`.
5. Тест: ребро с сигналом даёт время больше, чем без; сигнал без узла попадает в `unmatched`.

### Краткий пример
```bat
python backend\city_map.py data\maps\graph_city_data.js ^
  data\examples\city_map_scenario_smoke.json out\input_city.json ^
  --signals data\maps\signals_osm.js --diag out\diag.json
cd backend\shiftplan
python -m shiftplan.cli ..\..\out\input_city.json out\plan.json --engine hgs
```

### Чеклист
- [ ] Светофоры попадают в `traffic_lights` и учитываются роутером.
- [ ] Несвязанные сигналы видны в диагностике.
- [ ] КСОДД без координат обработан явно.
- [ ] `data/README.md` описывает формат и ограничения.

### Проверка
Сравнить `metrics.makespan_s`/время проезда с сигналами и без; `pytest tests -q`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-09 — 52 МБ граф: LFS/артефакт/генератор

**Этап:** M6 · P2 · закрывает F-19
**Файлы:** `data/maps/graph_city_data.js`, `.gitattributes`, `README.md`, `scripts/`, `frontend/index.html`

### Что сделать
- Убрать 50 МБ из обычного git-объекта: LFS, артефакт релиза или генерация по команде.
- Свежий clone + инструкция должны давать рабочий продукт.
- Не грузить 52 МБ в браузер синхронно.

### Как сделать
1. Выбрать вариант (рекомендуется Git LFS): `git lfs track "data/maps/graph_city_data.js"` + перенос истории.
2. Fallback для тех, у кого нет LFS: скрипт `scripts/fetch_city_map.py` скачивает артефакт из release и проверяет sha256.
3. Добавить в README раздел «Карта города»: что скачать, куда положить, как проверить.
4. В CI не тянуть LFS на всех job: `lfs: false` там, где карта не нужна; city job — `lfs: true`.
5. Проверить, что `city-map.html` грузит карту лениво/по кнопке, а не в `index.html`.

### Краткий пример
```bash
git lfs install
git lfs track "data/maps/graph_city_data.js"
git add .gitattributes data/maps/graph_city_data.js
git commit -m "chore(data): move city graph to LFS"
# fallback
python scripts/fetch_city_map.py --dest data/maps/graph_city_data.js
```

### Чеклист
- [ ] Размер обычного clone без LFS-объектов резко меньше.
- [ ] Есть путь получить карту без LFS.
- [ ] CI city job по-прежнему проверяет city→plan.
- [ ] README описывает шаги.

### Проверка
`git clone` в чистую папку + запуск по README; `git lfs ls-files`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### MAP-10 — Regression-тесты карты и GPS

**Этап:** M5 · P1 · закрывает F-23 · зависит от MAP-03/04/05/07
**Файлы:** `backend/shiftplan/tests/`, `frontend/test/`, `.github/workflows/ci.yml`

| Дефект | Проверка в `main` |
| --- | --- |
| F-02 | `test_city_map.py`: чтение JSON и JS-обёртки одним загрузчиком |
| F-05 | `test_snapshot.py`: city→plan→snapshot, предварительная проверка времени и сохранение старого результата при ошибке |
| F-09 | `test_city_map.py`, `test_snapshot.py`, `test_match_spatial.py`: полилинии в работе, снимке и GPS |
| F-10 | `bench_match.py`: полный граф и 100 GPS-точек, поиск до 1 с после построения индекса |
| F-11 | `test_compare_regressions.py`: существующая проверка уникальности `step_id` |
| F-14/F-19 | `frontend/test/city-map-performance.js`: разбор 50 тыс. рёбер; `city-map-static.js`: отложенная загрузка; city job получает LFS |
| F-23 | `test_city_map.py`: ошибки структуры графа; city job проверяет полный городской файл и снимок |

### Что сделать
- Каждый дефект по карте/GPS закрыт тестом или явным решением «не делаем» с причиной.
- CI должен ловить поломку JS-обёртки, city→snapshot, геометрии и матчера.

### Как сделать
1. Составить матрицу: F-02 (JS-обёртка), F-05 (city→snapshot), F-09 (полилиния), F-10 (бюджет матчера), F-11 (коллизия step_id), F-14/F-19 (размер графа), F-23 (покрытие).
2. Добавить/уточнить тесты: `test_city_map.py` (js+json), `test_snapshot.py` (city+geometry), `test_compare_regressions.py`, benchmark с порогом.
3. Для UI-больших графов — node-тест с синтетическим 50k графом и лимитом времени.
4. Зафиксировать матрицу в `docs/product/BACKLOG.md` или `docs/PROJECT_ANALYSIS.md` §4.
5. В CI: city job расширить до city→snapshot; perf-порог — отдельный job или `-m perf`.

### Краткий пример
```bat
cd backend\shiftplan
python -m pytest tests -q -m "not requires_hgs"
cd ..\..\frontend
node test\dom-static.js && node test\dom-smoke.js
```

### Чеклист
- [ ] У каждого F-xx по карте есть тест или запись «не будем».
- [ ] Есть тест JS-обёртки и city→snapshot.
- [ ] Есть бюджетный тест матчера.
- [ ] CI ловит поломку хотя бы одного из сценариев.

### Проверка
`pytest -q` без HGS зелёный; намеренная поломка загрузчика `.js` валит тест.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-02 — UX/дизайн диспетчерской и city-map

**Этап:** M1 · P1 · зависит от WEB-01 (закрыт)
**Файлы:** `frontend/index.html`, `frontend/city-map.html`, `frontend/css/style.css`, `frontend/test/`

### Что сделать
- Понятные экраны: планирование и карта; состояния загрузки, пусто, ошибка.
- Базовая доступность: клавиатура, фокус, контраст, aria-live для статусов.
- Согласованный макет до кодирования новых экранов.

### Как сделать
1. Зафиксировать карту экранов и состояний (planning, analytics, city-map) — таблица «экран × состояние».
2. Ввести классы состояний: `.is-loading`, `.is-empty`, `.is-error`, общий компонент сообщения.
3. Проверить порядок табуляции, видимый фокус, `aria-live` для `#msg`, подписи у полей и кнопок.
4. Добавить в `frontend/test/dom-static.js` проверки обязательных id/aria и наличия состояний.
5. Прогнать контраст (WCAG AA) и мобильную ширину 360 px.

### Краткий пример
```html
<div id="msg" class="msg is-empty" role="status" aria-live="polite">Загрузите вход</div>
<button id="btnPlan" aria-busy="false">Построить маршруты</button>
```

### Чеклист
- [ ] Состояния loading/empty/error покрыты на обоих экранах.
- [ ] Клавиатурная навигация и фокус работают.
- [ ] Есть aria-live для статусов и подписи у полей.
- [ ] DOM-тест проверяет состояния.

### Проверка
Ручной smoke + `node frontend/test/dom-static.js`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-04 — Репозиторий, метки, milestones, доска

**Этап:** M0 · P0 · остался один пункт
**Файлы:** `.gitignore`, `docs/product/`, `CONTRIBUTING.md`, `GitHub settings`

### Что сделать
- Инфраструктура почти готова: репозиторий, 8 milestones, 34 метки, доска с 46 issues.
- Осталось: защита `main` (сейчас 403 на private free) и договорённость о процессе.

### Как сделать
1. Проверить/поддерживать доску: все issues в Project, статусы Backlog/Done совпадают с issue state.
2. Выбрать путь для защиты `main`: public-репозиторий, GitHub Pro или отложить до `WEB-12`.
3. Когда protection доступен: ruleset «PR + зелёный CI + запрет force-push», required checks — `ci`, `city`, `web`.
4. Зафиксировать решение и дату в этом issue; правило «не пушить в main» — в `CONTRIBUTING.md` (уже есть).

### Краткий пример
```bash
gh api -X PUT repos/Derek986-dot/Kamchatka/branches/main/protection \
  -H "Accept: application/vnd.github+json" \
  -f enforce_admins=true -F required_status_checks.strict=true \
  -f required_pull_request_reviews.required_approving_review_count=1
# сейчас вернёт 403 на private free — это ожидаемо
```

### Чеклист
- [ ] Репозиторий, milestones, метки, доска — готовы.
- [ ] Решение по protection записано в issue.
- [ ] При включении protection: PR + CI обязательны.
- [ ] Доска синхронизирована с issue state.

### Проверка
`gh api repos/Derek986-dot/Kamchatka/branches/main/protection` (после включения) и `gh project item-list`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-05 — Большой граф в UI: canvas/LOD/culling

**Этап:** M4 · P1 · закрывает F-14
**Файлы:** `frontend/js/map.js`, `frontend/js/plan.js`, `frontend/test/`

### Что сделать
- 81k рёбер не должны вешать вкладку: убрать 81k DOM-узлов.
- Базовый граф — canvas/WebGL; оверлеи плана можно оставить SVG.
- Culling по viewport, LOD/упрощение, предупреждение при превышении лимита.

### Как сделать
1. Разделить слои: `canvas` под базовый граф, `svg` под подсветку/маршруты.
2. В `setBaseGraph` отбрасывать рёбра вне текущего bbox; на дальнем zoom — упрощать/прореживать.
3. Порог: > N рёбер (например, 20k) — показывать предупреждение и предлагать bbox-выбор, не блокируя UI.
4. Пересчитывать видимые элементы по `transform` (pan/zoom) с троттлингом `requestAnimationFrame`.
5. Node-тест: `setBaseGraph` с 50k синтетических рёбер не создаёт 50k DOM-узлов и укладывается в бюджет.

### Краткий пример
```js
// псевдокод слоя
var visible = edges.filter(function (e) { return inViewport(e, view); });
ctx.clearRect(0, 0, w, h);
visible.forEach(function (e) { drawLine(ctx, e); });
```

### Чеклист
- [ ] Нет DOM-узла на каждое ребро.
- [ ] City-вход открывается за приемлемое время или показывает bbox-выбор.
- [ ] Pan/zoom остаются отзывчивыми.
- [ ] Demo на 28 рёбрах без регрессий.

### Проверка
`node frontend/test/dom-smoke.js` + ручной city smoke с 81k рёбер.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-06 — Frontend-аналитика: без XSS/CSV-инъекций

**Этап:** M4 · P2 · закрывает F-13 (frontend-часть)
**Файлы:** `frontend/js/analytics.js`, `frontend/js/gps.js`, `frontend/js/util.js`, `frontend/test/`

### Что сделать
- Данные из CSV/JSON (машина, комментарий, shift id) не должны исполняться как HTML.
- Экспорт CSV не должен давать формулы (`=`, `+`, `-`, `@`) в ячейках.
- Ошибки импорта видны пользователю.

### Как сделать
1. Пройти по всем `innerHTML` в analytics/gps/plan: всё, что из данных — через `esc()` или `textContent`.
2. Добавить `safeCsvCell(v)`: строки, начинающиеся с `= + - @`, префиксовать `'`; использовать во всех CSV-экспортах.
3. Валидировать импорт: обязательные поля, конечные числа, лимит размера файла; ошибка — в `#msg`, текущие данные не затирать.
4. Тесты: `<img src=x onerror=...>` в `vehicle/comment`; `=cmd` в CSV roundtrip; битый JSON не ломает состояние.

### Краткий пример
```js
function safeCsvCell(v) {
  var s = String(v == null ? '' : v);
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}
box.textContent = note.comment; // вместо innerHTML
```

### Чеклист
- [ ] Ни один пользовательский текст не идёт в `innerHTML` без escape.
- [ ] CSV-экспорт нейтрализует формулы.
- [ ] Ошибки импорта видны и не разрушают текущие данные.
- [ ] DOM-тесты на XSS/CSV-инъекцию.

### Проверка
`node frontend/test/dom-smoke.js` + ручной импорт «плохого» CSV.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-07 — Отозвать ключ Polza, убрать секрет

**Этап:** M5 · P0 · закрывает F-01
**Файлы:** `opencode.json (вне репо)`, `.gitignore`, `env`

### Что сделать
- Ключ Polza не должен лежать открытым текстом.
- Кодовая часть уже сделана: в `opencode.json` — `"apiKey": "{env:POLZA_API_KEY}"`.
- Осталось отозвать скомпрометированный ключ и настроить окружение.

### Как сделать
1. Отозвать текущий ключ в кабинете Polza (он был в открытом виде в локальном файле).
2. Выпустить новый ключ и сохранить в env: `setx POLZA_API_KEY "..."`.
3. Перезапустить opencode — конфиг читается один раз при старте.
4. Проверить историю репозитория и архивы на `pza_*`; при находке — ротация, а не «замазывание».
5. Убедиться, что `/opencode.json`, `.env*`, `*.key` в `.gitignore` (уже есть).

### Краткий пример
```bat
setx POLZA_API_KEY "новый-ключ"
:: закрыть и заново открыть opencode
findstr /S /I "pza_" * 2>nul || echo "секретов нет"
```

### Чеклист
- [ ] Старый ключ отозван.
- [ ] В конфиге только `{env:POLZA_API_KEY}`.
- [ ] Поиск по `pza_`/`sk-` в репозитории — 0.
- [ ] opencode стартует с новым ключом после перезапуска.

### Проверка
Запуск opencode после `setx`; поиск по префиксу ключа.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-08 — Web API hardening (SQLite/XSS/GPS)

**Этап:** M5 · P1 · закрывает F-13
**Файлы:** `backend/shiftplan/shiftplan/analytics/web.py`, `protocol.py`, `backend/shiftplan/tests/`

### Что сделать
- Убрать гонки SQLite и `database is locked` при двух операторах.
- Не исполнять HTML из `shift_id` (stored XSS).
- `/gps-imports` не должен врать: либо реальный импорт, либо 501.
- Корректно декодировать путь (`unquote`).

### Как сделать
1. Ввести `Lock` вокруг `ProtocolStore` (или соединение на запрос); все PATCH review — под блокировкой.
2. Валидировать `shift_id` allowlist-регэкспом `^[A-Za-z0-9._/-]+$` и экранировать при выводе (`html.escape` или `textContent`).
3. Добавить `unquote` для path-сегментов.
4. `/gps-imports`: либо вызывать существующий импорт GPS и возвращать реальный результат, либо `501` с сообщением «импорт не реализован в пилоте».
5. Тесты: 10 параллельных review без ошибок; `<script>`/`<img onerror>` в shift id не попадает в HTML; gps-imports возвращает честный код.

### Краткий пример
```python
lock = threading.Lock()
with lock:
    store.review(event_id, protocol_version=..., status='confirmed', ...)
# shift id
if not re.fullmatch(r'[A-Za-z0-9._/-]+', shift):
    raise ValueError('bad shift id')
```

### Чеклист
- [ ] Параллельные PATCH не дают `database is locked`.
- [ ] XSS через shift_id закрыт.
- [ ] `/gps-imports` не врёт.
- [ ] Пути декодируются один раз.

### Проверка
`pytest backend/shiftplan/tests/test_protocol.py -q` + нагрузочный smoke из issue.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-09 — Docs source of truth по entry points

**Этап:** M5 · P2 · закрывает F-16
**Файлы:** `README.md`, `docs/legacy/START_HERE.md`, `docs/legacy/CITY_MAP.md`, `frontend/README.md`, `backend/README.md`

### Что сделать
- Все команды документации должны работать на чистом checkout.
- Один список точек входа; legacy-документы не должны противоречить.
- Убрать битые ссылки и нерабочий пример xlsx.

### Как сделать
1. Сделать `docs/ENTRYPOINTS.md` (или оставить `backend/README.md` §1) как единственный список команд: что, откуда, вход/выход.
2. Пройти по README/START_HERE/CITY_MAP/frontend/README: заменить старые пути `.web-site-checkout/*`, поправить ветки и примеры.
3. Исправить пример Excel: `python xlsx_io.py export IN.json OUT.xlsx` / `import IN.xlsx OUT.json`.
4. Добавить `scripts/docs_smoke.py`: `--help` у CLI, roundtrip Excel, city-команда на смок-сценарии; запускать в CI (job `city`/`lint`).
5. Ссылки на legacy пометить «историческое, не источник правды».

### Краткий пример
```bat
python backend\api\server.py --help
cd backend\shiftplan
python -m shiftplan.cli --help
python xlsx_io.py export ..\..\data\examples\input.json ..\..\out\x.xlsx
python xlsx_io.py import ..\..\out\x.xlsx ..\..\out\x.json
```

### Чеклист
- [ ] Нет ссылок на несуществующие пути.
- [ ] Пример xlsx выполняется как написано.
- [ ] Один список entry points, остальные ссылаются на него.
- [ ] Docs-smoke в CI.

### Проверка
`python scripts/docs_smoke.py` на чистом clone.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-10 — CI: web/city/lint/python-matrix

**Этап:** M6 · P2 · закрывает F-18
**Файлы:** `.github/workflows/ci.yml`, `pyproject.toml`, `backend/hgs/tests/`

### Что сделать
- Регрессии карты/UI/линта должны ловиться автоматически.
- Jobs `web`, `city`, `python-compat` уже есть; не хватает `lint` и расширения `city` до city→snapshot.
- Требуемые проверки должны стать обязательными при protection.

### Как сделать
1. Добавить job `lint`: `ruff check backend frontend 2>/dev/null || ruff check backend` (после WEB-11), `python -m compileall -q backend`.
2. Расширить `city`: после city-адаптера — `--snapshot` и `validate_store` (тест MAP-04).
3. Добавить `docs-smoke` шаг (WEB-09) или включить в `lint`.
4. Кэш pip (`actions/cache`), фиксированные версии из `constraints.txt` (уже используется).
5. В настройках репозитория отметить `ci`, `web`, `city`, `lint` как required (когда включится protection).

### Краткий пример
```yaml
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install ruff
      - run: ruff check backend
```

### Чеклист
- [ ] Есть jobs web/city/lint/python-matrix.
- [ ] Поломка JS-обёртки city_map валит CI.
- [ ] city → snapshot проверяется в CI.
- [ ] Версии зависимостей зафиксированы.

### Проверка
Открыть тестовый PR с поломкой и увидеть красный job.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-11 — Cleanup: мёртвый код, ruff/vulture

**Этап:** M6 · P2 · закрывает F-17
**Файлы:** `backend/shiftplan/shiftplan/hgs_plows.py`, `plows.py`, `shiftplan/simulator/`, `xlsx_io.py`, `pyproject.toml`

### Что сделать
- Удалить мёртвый код и включить линт в CI, чтобы он не возвращался.
- Убрать ложное покрытие: неиспользуемые функции/поля.

### Как сделать
1. Включить `ruff` (line-length 100, target py310) в `pyproject.toml`; сначала `ruff check --fix`, затем добить вручную.
2. Удалить/использовать: `hgs_plows.travel_matrix`, `PlowTask.tid`, `_plan_variant_metrics`, дублирующую ветку `missing` в `xlsx_io`.
3. `vulture` с whitelist для ложных срабатываний (публичные API/тесты).
4. Добавить job `lint` (WEB-10) с `ruff check` (и опционально `vulture`).
5. Проверить, что поведение не изменилось: тесты до/после совпадают.

### Краткий пример
```toml
[tool.ruff]
line-length = 100
target-version = "py310"
[tool.ruff.lint]
select = ["E", "F", "W", "I"]
ignore = ["E501"]
```

### Чеклист
- [ ] `ruff check` без ошибок.
- [ ] Мёртвые символы удалены или используются.
- [ ] `vulture` в CI с whitelist.
- [ ] Тесты и метрики не изменились.

### Проверка
`ruff check backend`; `python -m pytest tests -q`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-12 — Релиз: версия, запуск, чеклист

**Этап:** M6 · P1
**Файлы:** `README.md`, `backend/shiftplan/pyproject.toml`, `docs/`, `git tag`

### Что сделать
- Воспроизводимый запуск одной командой и формальный релиз.
- Чеклист релиза пройден, тег стоит, `main` соответствует коду.
- Учесть, что `main` сейчас на 1 коммит впереди `algorithm` (только `.gitignore`) — нужен merge/rebase, не fast-forward.

### Как сделать
1. Версия в одном месте: `pyproject.toml` + `shiftplan/__init__.py: __version__`; `GET /api/health` берёт её оттуда.
2. Создать `docs/RELEASE.md` с чеклистом: clean venv → install → server → UI → city→plan→snapshot → tests → secrets scan → tag.
3. Собрать `algorithm` → `main`: `git checkout main && git merge algorithm` (разрешить только `.gitignore`, если конфликт), прогнать CI на `main`.
4. Поставить тег `v0.1.0` и release notes (что умеет, ограничения, как запустить).
5. Проверить smoke в чистом окружении: `pip install -e "backend/shiftplan[test]"`, `pytest -q -m "not requires_hgs"`.

### Краткий пример
```bat
git checkout main
git merge algorithm
git tag -a v0.1.0 -m "Снегоплан 0.1.0"
git push origin main --tags
python backend\api\server.py --port 8080
```

### Чеклист
- [ ] Версия одна и видна в `/api/health`.
- [ ] `main` содержит релизный код, CI на `main` зелёный.
- [ ] Тег `v0.1.0` и release notes есть.
- [ ] Чеклист `docs/RELEASE.md` пройден.

### Проверка
Clean venv + команды из `docs/RELEASE.md`; `gh release view v0.1.0`.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-13 — Post-release: мониторинг и поддержка

**Этап:** M7 · P2 · зависит от WEB-12
**Файлы:** `docs/product/ROADMAP.md`, `docs/`, `docs/RELEASE.md`

### Что сделать
- После релиза понятно, кто поддерживает продукт и куда несут баги.
- Метрики/логи снимаются регулярно, есть план v2.

### Как сделать
1. Назначить владельца поддержки и канал обратной связи (issue-шаблон `bug_report` уже есть).
2. Описать метрики пилота: время расчёта плана, число событий на смену, покрытие, время разбора.
3. Добавить в `docs/RELEASE.md` раздел «Поддержка»: как снять логи (`*.log`), где SQLite, как воспроизвести.
4. Завести шаблон плана v2: топ-3 боли из обратной связи → задачи `MAP/ALG/WEB`.
5. Проверять раз в релизный цикл, что roadmap M7 отражает реальность.

### Краткий пример
```markdown
## Поддержка
- Владелец: <роль>
- Канал: GitHub issues (bug_report)
- Метрики: plan_time_s, events_per_shift, coverage_km, review_time_min
```

### Чеклист
- [ ] Владелец и канал зафиксированы.
- [ ] Метрики и способ их снятия описаны.
- [ ] Есть шаблон плана v2.
- [ ] Roadmap M7 обновлён.

### Проверка
Ревью `docs/RELEASE.md` и issues: у каждого бага есть маршрут.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-15 — Operator dashboard v1: очередь, решения, калибровка

**Этап:** M6 · P2 · использует ALG-17 (закрыт)
**Файлы:** `backend/shiftplan/shiftplan/analytics/web.py`, `frontend/`, `backend/shiftplan/tests/`

### Что сделать
- Экран оператора: список смен, очередь событий, подтверждение/отклонение с причиной.
- Покрытие смены и карточка кандидата калибровки с before/after.
- Кнопки approve/reject/rollback и история решений.
- Полный цикл проходится мышью.

### Как сделать
1. Опираться на workflow API/CLI (ALG-13…17): `queue`, `review`, `close`, `candidate`, `approve`, `rollback`.
2. Страницы: `/` (смены), `/dashboard/<shift>` (очередь + покрытие), `/calibration` (кандидат, diff, решения).
3. Данные — JSON-ручки; HTML собирать через `textContent`/`createElement`, не `innerHTML` со строками из БД.
4. Покрытие показывать из `compare_plan.coverage` (planned/covered/missing/extra, км).
5. Карта — отдельный слой/вкладка, не блокирует список.
6. Тесты: полный цикл (review→close→candidate→approve→rollback), XSS в причине, два параллельных оператора.

### Краткий пример
```bat
python -m shiftplan.analytics.web --db analytics.sqlite --port 8090
:: открыть http://127.0.0.1:8090/
:: цикл: очередь -> подтвердить -> закрыть смену -> кандидат -> approve/rollback
```

### Чеклист
- [ ] Полный цикл проходится без CLI.
- [ ] Видно покрытие и историю решений.
- [ ] XSS и гонки закрыты (WEB-08).
- [ ] Карта не блокирует интерфейс.

### Проверка
Ручной e2e-сценарий + тесты workflow/protocol.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._


### WEB-16 — UI: политика рёбер и объяснение изменений

**Этап:** M6 · P2 · использует ALG-18/19/20 (закрыты)
**Файлы:** `frontend/`, `backend/shiftplan/shiftplan/analytics/web.py`, `backend/shiftplan/tests/`

### Что сделать
- Экран политики рёбер: текущие/предлагаемые веса, skip, evidence.
- Evidence — missing/extra/deviation по сменам.
- approve/reject/rollback и сравнение плана до/после.
- Пользователь видит, почему маршрут изменился.

### Как сделать
1. Читать кандидата `shiftplan-edge-policy/1` из workflow-кандидата (уже в `backend/README.md` §6).
2. Таблица рёбер: `edge_id`, `travel_multiplier`, `priority_multiplier`, `skip_service`, число подтверждённых событий по сменам.
3. Before/after: посчитать план с текущим и с предлагаемым профилем (`build_plan` + `meta.calibration_profile.edge_policy`), показать diff маршрутов/метрик.
4. Действия: approve/reject/rollback через workflow API с версией профиля и автором.
5. Объяснение: какие рёбра сменили путь/вес и на основании каких событий.
6. Тесты: политика применяется, reject не меняет план, rollback возвращает прежние метрики.

### Краткий пример
```json
{"schema":"shiftplan-edge-policy/1","edges":[
  {"edge_id":"E42","travel_multiplier":1.35,"priority_multiplier":1.0,"skip_service":false}
],"evidence":{"E42":{"missing_pass":3,"deviation":1,"shifts":2}}}
```

### Чеклист
- [ ] Политика видна с evidence по сменам.
- [ ] approve/reject/rollback работают.
- [ ] Есть before/after плана и объяснение изменений.
- [ ] XSS/потокобезопасность учтены.

### Проверка
e2e: кандидат → approve → план изменился → rollback → прежние метрики.

---
_Обновлено: развёрнутая карточка (что/как/пример/чеклист)._

## 6. Процесс, роли, DoR/DoD, метки

Этот раздел заменяет бывшие `docs/product/README.md` и `docs/product/labels.md`.

### Статусы и доска

Колонки Kanban: **Backlog → Ready → In Progress → Review → Done** (`Blocked`
живёт внутри In Progress с меткой `state::blocked`).

| Статус в карточке | Колонка | Смысл |
|---|---|---|
| `todo` | Backlog | задача описана, но не готова к старту |
| `ready` | Ready | пройден DoR, можно брать |
| `in-progress` | In Progress | есть исполнитель |
| `review` | Review | код/док готов, идёт ревью |
| `done` | Done | пройден DoD |
| `blocked` | In Progress | есть блокер, нужен комментарий |

Меняйте только поле `Статус:` в карточке и синхронизируйте issue. В
`issues.csv` статуса нет: импорт создаёт открытые issues, начальный статус — в
карточках.

### Роли

Роли — шаблон распределения под свою команду.

| Роль | Отвечает за | Предмет |
|---|---|---|
| Product/Lead | Discovery, приоритеты, приёмка, релиз | все |
| Map engineer | граф, геометрия, city-адаптер, GPS | Карта |
| Algorithm engineer | HGS, погрузка, калибровка, Excel | Алгоритм |
| Frontend/API engineer | UI, HTTP API, производительность UI | Сайт |
| QA | regression/perf/acceptance, CI-зелёный | все |
| DevOps | репозиторий, CI, секреты, релиз | Сайт/инфра |

### Definition of Ready (DoR)

1. цель и понятный результат;
2. затронутые файлы/модули;
3. acceptance-критерии (проверяемые);
4. зависимость/блокеры указаны;
5. оценка (S/M/L или часы) и исполнитель.

### Definition of Done (DoD)

1. код/док/данные внесены;
2. regression-тест (или явное решение «не тестируем» с причиной);
3. документация обновлена (`README`/`docs/`/контракт);
4. CI зелёный (без HGS тесты не падают);
5. ревью пройдено, issue закрыт, коммит со ссылкой на ID.

### Таксономия меток

Имена одинаковы для GitLab/GitHub, чтобы CSV и ручное создание совпадали.

Предмет (одна): `track::map`, `track::algorithm`, `track::web`, `track::infra`.

Приоритет (один): `prio::P0` (блокер/безопасность), `prio::P1` (целостность,
производительность, UX), `prio::P2` (поддерживаемость, доки, упаковка).

Этап: milestones `M0 Discovery` … `M7 Post-release` (или метки `stage::M0`…`M7`).

Тип (одна-две): `type::bug`, `type::feature`, `type::test`, `type::docs`,
`type::chore`, `type::security`.

Состояние: `state::blocked`, `state::needs-review`, `state::needs-info`.

Связь с дефектами: `finding::F-xx` (трассировка к `PROJECT_REVIEW.md`).

```bat
glab label create "track::map" --color "#1f78b4"
glab label create "prio::P0"  --color "#d62728"
```

Если `glab` нет — создайте метки в UI (**Settings → Labels → New label**).

### Где живёт проект

Рабочий remote — GitHub `Derek986-dot/Kamchatka` (private): milestones `M0…M7`,
таксономия меток, Project-доска «Kamchatka — Kanban» и issues `MAP/ALG/WEB`.
Рабочие ветки — `feat/<ID>-<slug>`, `fix/<ID>-<slug>`, `docs/<ID>-<slug>`.
Импорт в GitLab: **Issues → Import CSV** → `docs/product/issues.csv` (сначала
создайте milestones и метки).

### Секреты

`opencode.json` живёт **вне** репозитория. Ключ Polza — только в env
`POLZA_API_KEY` (в конфиге `{env:POLZA_API_KEY}`); `.env`, `*.pem`, `*.key` — в
`.gitignore`.

