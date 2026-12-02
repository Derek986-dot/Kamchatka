# BLOCKERS и отклонения от ТЗ

Журнал ограничений окружения и сознательных отклонений. Обновляется по мере
изменения статуса. Каждая запись: что, почему, что сделано, что осталось.

## B-01. HGS собирается не через CMake/MSVC, а MSYS2 UCRT64 g++

- **Статус:** принято (не блокер).
- **Причина:** в окружении нет CMake, Ninja, MSVC и `vswhere`. Есть MSYS2
  UCRT64 `g++ 16.2.0` (`C:\msys64\ucrt64\bin\g++.exe`).
- **Сделано:** статическая сборка (`-static -static-libgcc -static-libstdc++`)
  в `native/hgs/build/hgs.exe`; бинарник запускается без MSYS2 DLL в PATH.
- **Проверка:** `native/hgs/tests/run_tests.py --quick` → ALL TESTS PASSED;
  `uv run pytest -q -m requires_hgs` → все тесты проходят, без skip.
- **Осталось:** при желании добавить CMake-путь для CI; локально он не нужен.

## B-02. PYPI: `files.pythonhosted.org` недоступен

- **Статус:** обход найден.
- **Причина:** прямые загрузки с `files.pythonhosted.org` таймаутят.
- **Сделано:** для установок используется зеркало
  `UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple/`.
- **Осталось:** в CI использовать стандартный index; локально — зеркало.

## B-03. Старый `.venv.stale`

- **Статус:** игнорируется.
- **Причина:** это чужое виртуальное окружение (Python 3.15.2), часть файлов
  заблокирована запущенными процессами `python.exe`.
- **Сделано:** не трогаем; активное окружение — `.venv` (Python 3.12).
- **Осталось:** удалить после завершения чужих процессов.

## B-04. Остатки `backend/` и `frontend/`

- **Статус:** закрыт (W5c).
- **Причина:** `backend/api/`, `backend/city_map.py`,
  `backend/shiftplan/*`, а также старый статический `frontend/` и
  `src/shiftplan/legacy_server.py` дублировали уже перенесённый код.
- **Сделано:** рабочие пути перенесены в `src/` и `native/`; в W5c удалены
  `backend/`, `frontend/` и `src/shiftplan/legacy_server.py`. HTTP-слой —
  FastAPI (`src/shiftplan/api/`), логика без HTTP —
  `src/shiftplan/services/api_logic.py`.
- **Проверка:** `grep -rn "legacy_server\|make_server\|PLAN_LOCK" src tests
  scripts` пуст; `pytest`, покрытие, `openapi-check` и `e2e` зелёные.
- **Осталось:** —

## B-05. Poe-задачи ссылаются на ещё не созданные скрипты

- **Статус:** ожидаемо.
- **Причина:** `build_hgs.py`, `hgs_check.py`, `web_build.py`, `web_check.py`,
  `web_types_check.py`, `openapi_check.py`, `secrets_check.py` появятся в
  следующих workstream'ах.
- **Сделано:** `scripts/check_docs_refs.py` (T0.4) уже есть.
- **Осталось:** реализовать остальные скрипты в соответствующих WP.

## B-06. mypy strict для engines/services отложен

- **Статус:** сознательное отклонение от T1.4 (permissive initial config).
- **Причина:** legacy-модули `domain`, `engines`, `services`, `analytics`,
  `simulator`, `plan`, `cli` пока не типизированы; включение strict сразу даёт
  сотни ошибок. ТЗ разрешает «initial config is permissive».
- **Сделано:** strict для `shiftplan.core.*` и `shiftplan.api.*` (новый код);
  остальные — `ignore_errors` с планом ratchet.
- **Осталось:** `docs/typing-ratchet.md`, снятие по одному override за PR.

## B-07. Инвентаризация `scripts/` (T7.6, F-37)

- **Статус:** инвентаризация сделана; два скрипта без покрытия.
- **Покрыты poe-задачами** (значит, исполняются в CI, т.к. `ci.yml` вызывает
  только `uv run poe ...`):
  `build_hgs.py` (`hgs-build`), `hgs_check.py` (`hgs-check`),
  `bench_engines.py` (`bench`), `web_build.py` (`web-build`),
  `web_check.py` (`web-check`), `web_types_check.py` (`web-types-check`),
  `openapi_check.py` (`openapi-check`), `check_docs_refs.py` (`docs-check`),
  `secrets_check.py` (`secrets-check`).
- **Покрыты тестами:** `make_demo_routes.py` — тонкий back-compat-алиас на
  `shiftplan.services.demo`; его импортирует
  `tests/integration/test_scenarios.py`.
- **Вспомогательный:** `_console.py` — UTF-8 stdio, импортируется восьмью
  скриптами (`build_hgs`, `hgs_check`, `bench_engines`, `openapi_check`,
  `secrets_check`, `web_build`, `web_check`, `web_types_check`).
- **Не покрыты ни poe, ни тестами:** `fetch_tiles.py`, `fetch_city_map.py`
  (сетевые скрипты; тесты отсутствуют, сеть не замокана). По T7.6 каждый
  скрипт должен иметь smoke-тест с моком сети **или** быть удалён.
- **Сделано:** ничего в `scripts/**` не менялось (вне write-scope, кроме
  `check_docs_refs.py`; он проходит и не требует правок).
- **Осталось:**
  1. `fetch_tiles.py` / `fetch_city_map.py` — добавить smoke-тест с моками
     `urllib`/`httpx` или удалить (решает оркестратор).
  2. `poe deadcode = vulture src vulture_whitelist.py` — **сделано:**
     `vulture_whitelist.py` создан, гейт идёт с `min_confidence = 90`
     (`[tool.vulture]`), два 100%-ложных срабатывания
     (`full_path`, `fmt`) занесены в whitelist. Шумный 60%-бакет
     (FastAPI-ручки, pydantic-поля/валидаторы, `http.server`-overrides)
     ниже порога; глубокая зачистка — WEB-11.

## B-09. `analytics/web.py` по-прежнему на stdlib `http.server`

- **Статус:** сознательное отклонение (вне W5c).
- **Причина:** операторский аналитический дашборд (T4.5) — отдельный
  workstream; его `ThreadingHTTPServer` не относится к продуктовому API.
- **Сделано:** продуктовый HTTP-слой (`src/shiftplan/api/`) полностью на
  FastAPI; `legacy_server.py` удалён.
- **Осталось:** перевести дашборд на FastAPI в рамках T4.5. До этого
  `grep -rn "http.server" src` находит только `analytics/web.py`.

## B-08. Демо-артефакты: нужен перенос в «generate + gitignore»

- **Статус:** решение принято (ADR-0006), ждёт правки общих файлов.
- **Причина:** `data/examples/demo_plan_city.json` (801 КиБ) и
  `demo_gps_city.json` (45 КиБ) воспроизводятся `poe demo-regen` за ~4.1 с и
  сейчас лежат в git; по правилу T7.4 их место — `.gitignore` + генерация.
- **Сделано:** `docs/adr/0006-large-data.md` фиксирует правило и текущее
  состояние `data/`.
- **Осталось:** оркестратору — добавить оба файла в `.gitignore`, сделать
  `git rm --cached`, предусмотреть `poe demo-regen` в setup/CI и сделать
  `generated_at` воспроизводимым. `graph_city_data.js` не трогать.
