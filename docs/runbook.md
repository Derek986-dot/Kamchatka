# Runbook: локальный запуск и проверки

Практическое руководство для машины разработчика/оператора. Все команды
выполняются из корня репозитория, если не указано иное.

## 1. Требования

| Компонент | Версия / примечание |
|---|---|
| Python | 3.10+ (в CI матрица 3.10 и 3.12) |
| uv | менеджер окружения и запуск `poe`-задач |
| Node.js / npm | 22.x — для `web/` и e2e |
| C++17 компилятор | MSVC `cl` или MSYS2 UCRT64 `g++`; на Linux/macOS — `g++` |
| Git LFS | для `data/maps/graph_city_data.js` |

На Windows без MSVC используется MSYS2 UCRT64
(`C:\msys64\ucrt64\bin\g++.exe`), сборка статическая — см.
[`adr/0005-hgs-toolchain.md`](adr/0005-hgs-toolchain.md).

## 2. Установка

```bat
uv sync --all-extras
```

Это же делает задача `poe setup`. Если окружение `.venv` уже создано,
достаточно `uv run` перед задачами.

## 3. Задачи `poe`

Все задачи объявлены в `pyproject.toml`, блок `[tool.poe.tasks]`.

| Задача | Что делает |
|---|---|
| `setup` | `uv sync --all-extras` |
| `run` | `python -m shiftplan.cli serve` |
| `dev` | `serve --reload` (флаг принимается, внешний watcher — отдельно) |
| `lint-ruff` | `ruff check .` |
| `lint-format` | `ruff format --check .` |
| `lint` | `lint-ruff` + `lint-format` |
| `typecheck` | `mypy src` |
| `test` | `pytest -m "not requires_hgs"` |
| `test-all` | полный `pytest` |
| `cov` | покрытие без `requires_hgs` |
| `check` | `lint` + `typecheck` + `test` |
| `hgs-build` | собрать `native/hgs/build/hgs[.exe]` |
| `hgs-check` | harness `--quick` + тесты `requires_hgs` |
| `bench` | `scripts/bench_engines.py` |
| `web-build` | `npm ci` + `npm run build` в `web/` |
| `web-check` | `tsc --noEmit`, unit-тесты, production build |
| `web-types-check` | проверка типов SPA |
| `openapi-check` | снимок/проверка OpenAPI |
| `docs-check` | висячие ссылки на файлы (`scripts/check_docs_refs.py`) |
| `secrets-check` | проверка секретов |
| `e2e` | `node tests/e2e/browser_scenarios.cjs` |
| `demo-regen` | перегенерация демо-данных |
| `deadcode` | `vulture` |
| `hooks` | `pre-commit install` |

Все перечисленные скрипты реализованы в `scripts/`. `openapi-check`
сравнивает живой OpenAPI с `docs/openapi.json`, `docs-check` ищет висячие
ссылки на файлы, `secrets-check` — секреты.

## 4. Ежедневный цикл

```bat
uv run poe check
uv run poe test-all
```

`check` не требует HGS: тесты с маркером `requires_hgs` пропускаются.
Полный прогон с HGS:

```bat
uv run poe hgs-build
uv run poe hgs-check
uv run poe test-all
```

`hgs-build` ищет компилятор в порядке MSVC → MSYS2 UCRT64 → `g++`.
Результат — `native/hgs/build/hgs[.exe]` и `BUILD_INFO.json`.

Если HGS не собран, `engine=hgs` в API возвращает `422`, а CLI — понятную
ошибку; молчаливого отката на SWGI нет. Для локального расчёта без HGS
явно выбирайте `--engine swgi`.

## 5. HTTP API и SPA

```bat
uv run poe run
:: или
python -m shiftplan.cli serve --host 127.0.0.1 --port 8080 --engine swgi
```

- API: `http://127.0.0.1:8080/api/health` (контракт — [`api.md`](api.md)).
- Собранная SPA: `http://127.0.0.1:8080/` (сервер отдаёт `web/dist`;
  если SPA не собрана — `503` с подсказкой).
- Движок по умолчанию — `swgi`; `SNEGOPLAN_DEFAULT_ENGINE` переопределяет.
- Сервер слушает только localhost; наружу не выставлять
  (см. [`adr/0003-localhost-deployment.md`](adr/0003-localhost-deployment.md)).

Разработка SPA:

```bat
cd web
npm install
npm run dev
:: http://127.0.0.1:5173, /api и /data проксируются на 127.0.0.1:8080
```

## 6. GPS-аналитика

```bat
python -m shiftplan.analytics.cli import data/examples/gps_minimal.csv ^
  --db out/analytics.sqlite ^
  --shift-id "kamchatka-demo/2026-11-23" ^
  --trackers data/examples/trackers_minimal.csv
python -m shiftplan.analytics.cli report IMP-... --db out/analytics.sqlite
python -m shiftplan.analytics.cli points IMP-... --db out/analytics.sqlite --state accepted
```

Формат — [`gps-csv.md`](gps-csv.md). Опция `--snapshot` сверяет `shift_id` и
машины справочника со снимком плана.

## 7. E2E

```bat
uv run poe e2e
```

Сценарий `tests/e2e/browser_scenarios.cjs` сам поднимает headless Chromium/Edge
(через DevTools Protocol; Selenium/Playwright не нужны) и, если не задан
`APP_URL`, запускает `python -m shiftplan.cli serve` на свободном порту, ждёт
`GET /api/health` 200 (до 60 с) и гасит процесс в `finally`.

- Браузер ищется в стандартных путях MS Edge / Google Chrome; если не найден —
  скрипт печатает инструкцию и выходит с кодом 1 (это не skip).
- Нужен собранный SPA: `web/dist/index.html` (backend раздаёт именно его).
- `BROWSER_BIN` переопределяет путь к браузеру, `APP_URL` — адрес уже
  запущенного приложения (тогда backend поднимать отдельно).

Проверки: загрузка `.app` и бренда, `canvas.maplibregl-canvas` и слой
`routes-line`, список подрядчиков из `/api/contractors`, селектор движков
`swgi`/`hgs`, пустой старт, успешная сборка (`.timeline-row` > 0), отрисованные
маршруты, активный плейбек, отсутствие `console.error`. Скрипт печатает
`PASS/FAIL` по каждому пункту и итог `N/M checks passed`.

## 8. Pre-commit

```bat
uv run poe hooks
```

Хуки: `ruff` + `ruff-format`, `gitleaks`, а также
`check-added-large-files --maxkb=1500`, `end-of-file-fixer`,
`trailing-whitespace`, `check-merge-conflict`
(`.pre-commit-config.yaml`).

## 9. Диагностика

| Симптом | Что проверить |
|---|---|
| `422 HGS не собран` | `poe hgs-build`, затем `poe hgs-check`; путь к бинарнику |
| `docs-check: N dangling reference(s)` | путь в коде/конфиге существует; обновить ссылку или файл |
| `web-check: FAILED` | `npm ci` в `web/`, затем `poe web-check` |
| E2E: `browser not found` | задать `BROWSER_BIN` |
| Кириллица в консоли Windows | `shiftplan.console.configure_stdio()` уже вызывается CLI; при необходимости `chcp 65001` |
| Vite не стартует на 5173 | порт занят (`strictPort`); освободить или задать `VITE_API_TARGET` |

## 10. CI

`.github/workflows/ci.yml` выполняет на Python 3.10 и 3.12 только
`uv run poe <task>`: `check`, `hgs-build`, `hgs-check`, `test-all`,
`web-check`, `openapi-check`, `docs-check`, `secrets-check`, `e2e`.
Локально те же задачи — достаточная проверка перед PR.

## 11. Тесты

```text
tests/
├── unit/          # быстрые юнит-тесты домена/движков/сервисов
├── integration/   # HTTP API через TestClient, сборка планов
├── golden/        # эталонные примеры и бенчмарки
└── e2e/           # browser_scenarios.cjs (headless Chromium/Edge)
```

Юнит-тесты SPA лежат рядом с исходниками (`web/src/*.test.ts`), их подхватывает
Vitest без отдельной конфигурации.

Быстрый запуск:

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe -m pytest -q
cd web && npm test && npm run build
node tests/e2e/browser_scenarios.cjs
```

Маркеры: `requires_hgs` (пропускается без бинарника), `slow` (долгие),
`e2e`. Тесты не требуют сторонних пакетов кроме dev-группы. E2E не входит в
`verify`; он в `verify-full` и требует Edge/Chrome.

## 12. Ограничения окружения и отклонения

Сознательные отклонения, влияющие на локальную работу:

- **HGS собрается MSYS2 UCRT64 `g++`**, если нет CMake/MSVC (статическая
  линковка; `ucrt64\bin` не нужен в `PATH`). CI может использовать CMake —
  см. [`adr/0005-hgs-toolchain.md`](adr/0005-hgs-toolchain.md).
- **PyPI:** если `files.pythonhosted.org` недоступен, для установок
  используется зеркало (`UV_DEFAULT_INDEX=...`); в CI — стандартный index.
- **`.venv.stale`** — чужое окружение (Python 3.15); не трогать. Рабочее —
  `.venv` (Python 3.12).
- **mypy strict** включён для `core.*` и `api.*`; legacy-модули (`domain`,
  `engines`, `services`, `analytics`, `simulator`, `plan`, `cli`) пока с
  `ignore_errors` (ratchet).
- **`analytics/web.py`** (операторский дашборд) — отдельный пилот на stdlib
  `http.server`; продуктовый API — FastAPI в `src/shiftplan/api/`.
- **Демо-артефакты** `data/examples/demo_plan_city.json` и
  `demo_gps_city.json` воспроизводятся `poe demo-regen`; см.
  [`data.md`](data.md) §7 и [`adr/0006-large-data.md`](adr/0006-large-data.md).
- **`fetch_tiles.py` / `fetch_city_map.py`** — сетевые скрипты без
  smoke-тестов (сеть не замокана); запускать осознанно.
- **Семафор расчётов** жёстко равен 2 (`services/api_logic.PLAN_SEMAPHORE`);
  отдельной настройки больше нет.
