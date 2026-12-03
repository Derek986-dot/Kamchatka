# Снегоплан

Планирование смены снегоуборки: городской дорожный граф и сценарий смены →
план колонны машин, GPS-факт против плана, причины отклонений оператора →
веса рёбер → следующий, более точный план.

Проект состоит из Python-бэкенда (FastAPI + расчётное ядро HGS на C++17) и SPA
на React + TypeScript + MapLibre. Бэкенд раздаёт и API, и собранный фронтенд.

---

## Возможности

- **План смены** по реальному дорожному графу: маршруты машин, таймлайны,
  загрузки/разгрузки, светофоры, покрытие улиц.
- **Единственный движок — HGS** (Hybrid Genetic Search, C++17). Детерминизм по
  `seed` + `time_limit_s`. Без собранного бинарника планирование возвращает
  честную ошибку `422` с инструкцией по сборке — молчаливого отката нет.
- **Аналитика GPS**: импорт треков, сравнение факта с планом (опоздания,
  пропуски, лишние проезды), причины отклонений.
- **Причины → веса рёбер**: оператор помечает отклонения (`wrong_street`,
  `traffic`, `closure`, `snow`, `equipment_fault`, …), система показывает
  «до/после» весов рёбер с объяснением и применяет утверждённую политику к
  следующему плану.
- **Единый HTTP-контракт** (OpenAPI), генерируемые TypeScript-типы, браузерный
  e2e-прогон.

---

## Быстрый старт (Windows)

Требуется Python ≥ 3.10, [uv](https://docs.astral.sh/uv/), Node.js ≥ 22 и
компилятор C++ (MSVC или MSYS2 UCRT64 `g++`).

```bat
uv sync --all-extras
uv run poe hgs-build     :: собрать C++-ядро HGS (обязательно для планирования)
uv run poe web-build     :: собрать SPA в web/dist
uv run poe run           :: API + SPA на http://127.0.0.1:8080/
```

Открыть <http://127.0.0.1:8080/>. Разработка фронтенда с горячей перезагрузкой:

```bat
cd web
npm ci
npm run dev              :: Vite на http://127.0.0.1:5173 (проксирует /api и /data)
```

Проверки перед PR:

```bat
uv run poe verify        :: lint, типы, тесты, покрытие, deadcode, openapi, docs, secrets, web
uv run poe verify-full   :: verify + браузерный e2e (нужен Edge/Chrome)
```

---

## Структура

```text
src/shiftplan/
  domain/      граф города, модель задачи, снимки плана, валидация
  engines/     обёртка над C++-ядром HGS
  services/    логика API, импорт Excel, район HGS
  analytics/   импорт GPS, сравнение план/факт, причины → веса рёбер
  simulator/   генерация GPS-треков и демо-данных
  api/         FastAPI-приложение, роутеры, шаблоны
  core/        конфиг, утилиты времени
  plan.py      сборка плана
  cli.py       CLI: входной JSON/XLSX → план/snapshot
native/hgs/    C++17-ядро HGS (сборка через poe hgs-build)
web/           React + TypeScript + Vite SPA (web/public/demo — данные для GitHub Pages)
data/          граф города (Git LFS), тайлы, примеры и сценарии
tests/         pytest (unit/integration) и e2e
scripts/       сборка HGS, гейты качества, генераторы данных
docs/          только машинный контракт openapi.json
```

---

## HTTP API

Основные маршруты (полный контракт — `docs/openapi.json`, живая схема —
`/openapi.json` на запущенном сервере):

| Метод | Путь | Назначение |
|---|---|---|
| GET  | `/api/health` | Статус сервиса и доступность движка HGS |
| GET  | `/api/contractors` | Подрядчики и их районы |
| GET  | `/api/maps` | Подграф дорожной сети по bbox (GeoJSON) |
| GET  | `/api/tiles/{z}/{x}/{y}.png` | Подложка OSM через кэш тайлов |
| GET  | `/api/plans/demo` | Готовый демонстрационный план |
| POST | `/api/plans/build` | Построить план по параметрам смены |
| POST | `/api/plan` | Расчёт плана по входному JSON/XLSX |
| GET  | `/api/analytics/demo` | Демо-данные аналитики (план/факт/отклонения) |
| GET  | `/api/analytics/reasons` | Таксономия причин отклонений |
| POST | `/api/analytics/policy/preview` | «До/после» весов рёбер по причинам |

---

## Аналитика: причины → веса рёбер

1. Оператор отмечает отклонения факта от плана и указывает причину.
2. `POST /api/analytics/policy/preview` агрегирует причины, показывает
   изменения весов рёбер (`travel`, `priority`, `skip_service`) и объяснения.
3. Утверждённая политика (`status=approved`) применяется к следующему
   `/api/plans/build` или `/api/plan`.

Воспроизводимый пример «самосвал поехал по другой дороге» —
`data/examples/analytics_truck_detour.json`.

---

## Движок HGS

HGS — единственный движок планирования. Бинарник ищется явно (`--hgs PATH`),
через переменную `SHIFTPLAN_HGS`, в `PATH` или в стандартном месте сборки.
Собрать:

```bat
uv run poe hgs-build
uv run poe hgs-check
```

---

## Данные

- `data/maps/graph_city_data.js` — городской граф (хранится в Git LFS).
- `data/maps/signals_osm.js`, `signals_ksodd.js` — светофоры.
- `data/examples/` — сценарии, входы, GPS и ожидаемые планы для тестов.
- `data/tiles/` — локальный кэш OSM-тайлов (генерируется, в git не входит).

Клонирование с графом: `git lfs install && git lfs pull`.

---

## Качество

Гейты собраны в `poe`-задачах:

| Задача | Что проверяет |
|---|---|
| `poe lint` | ruff (lint + format) |
| `poe typecheck` | mypy |
| `poe test` | pytest без HGS-тестов |
| `poe test-all` | весь pytest, включая HGS |
| `poe cov` | покрытие (порог в `pyproject.toml`) |
| `poe deadcode` | vulture |
| `poe openapi-check` | актуальность `docs/openapi.json` |
| `poe docs-check` | висячие ссылки на файлы в коде |
| `poe secrets-check` | утечки секретов |
| `poe web-check` | tsc, eslint, vitest, сборка SPA |
| `poe web-types-check` | актуальность типов из OpenAPI |
| `poe e2e` | браузерный сценарий (Playwright/Chrome) |

---

## Деплой

- **Локально / на сервере**: `poe run` — FastAPI раздаёт `web/dist` и API на
  одном порту (`127.0.0.1:8080` по умолчанию).
- **GitHub Pages**: статическая сборка SPA с демо-данными публикуется
  workflow `.github/workflows/pages.yml` при пуше в `main`. Бэкенд на Pages не
  запускается, поэтому интерактивное построение плана доступно только в
  локальном режиме; демо-план и аналитика берутся из предрасчитанных файлов.

Чтобы включить публикацию, в настройках репозитория откройте
**Settings → Pages → Build and deployment → Source: GitHub Actions** и
запушьте в `main`. Сайт будет доступен по адресу
`https://<user>.github.io/<repo>/`.

---

## Лицензия

Все права защищены (placeholder; см. `pyproject.toml`).
