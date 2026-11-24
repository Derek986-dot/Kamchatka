# Снегоплан — рабочая сборка

Планирование смены снегоуборки, аналитика GPS и просмотр городского графа.

Проект разложен на четыре зоны:

| Папка | Что внутри | Кто читает |
|---|---|---|
| `data/` | карты, сценарии, примеры входов/выходов | backend, frontend, человек |
| `backend/` | Python-конвейер, C++ HGS, city-адаптер, HTTP API | frontend, CLI |
| `frontend/` | статический HTML/CSS/JS (диспетчерская + карта) | браузер |
| `web/` | новый SPA: React + TS + Gravity UI + MapLibre | браузер |
| `docs/` | архитектура, API, исторический анализ, продуктовый бэклог | человек/агент |

Что это за продукт и какой кейс он закрывает: [`docs/PRODUCT.md`](docs/PRODUCT.md).
Технические подробности: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md),
[`docs/API.md`](docs/API.md), README каждой папки.

Задачи команды — в [`docs/product/`](docs/product/README.md): бэклог по предметам
**Карта / Алгоритм / Сайт**, roadmap M0…M7 и CSV для импорта в GitLab.

## Быстрый старт (Windows / Linux)

Нужен Python 3.10+ (рекомендуется 3.12; суффикс `...Z` поддержан на 3.10,
ALG-04). Зависимости тестов/Excel: `pip install -e "backend/shiftplan[test]"`
из корня репозитория. HGS не обязателен: API по умолчанию считает
детерминированным SWGI. Если в Windows алиас `python` не работает, используйте
`py -3.12` вместо `python`.

```bat
:: 1. запустить backend + frontend на одном порту
python backend/api/server.py --port 8080

:: 2. открыть в браузере
::    http://127.0.0.1:8080/
```

В интерфейсе:

1. «Загрузить демовход» или «Импорт входа (input.json)»;
2. «Построить маршруты» — фронтенд отправит вход в `POST /api/plan`, backend
   вернёт `plan.json`, интерфейс отрисует таймлайны;
3. «Анализ» — импорт GPS CSV/JSON (локально, без backend-ручки);
4. «Карта города» — отдельный просмотрщик графа (`frontend/city-map.html`).

## Новый интерфейс (`web/`)

SPA на React + TypeScript + Gravity UI + MapLibre: два таба (планировщик и
аналитика), карта на всю ширину, таймлайн с машинами и синхронизацией выбора.
Дизайн и решения — [`docs/WEB_DESIGN.md`](docs/WEB_DESIGN.md).

```bat
cd web
npm ci
npm run dev
:: http://127.0.0.1:5173, /api проксируется на http://127.0.0.1:8080
```

Сборка: `npm run build` → `web/dist`. Пока это скелет на демо-данных: ручки
подрядчиков, планов, GPS и девиаций — следующие этапы (W2–W4).

## CLI без фронтенда

```bat
cd backend\shiftplan
python -m shiftplan.cli ..\..\data\examples\input.json out\plan.json --engine swgi
python -m shiftplan.cli ..\..\data\examples\demo_input.xlsx out\plan.json --engine swgi
python -m pytest tests -q
```

HGS (если собран):

```bat
cd backend\shiftplan
python -m shiftplan.cli ..\..\data\examples\input.json out\plan.json
:: или явно: --hgs ..\hgs\core\build\hgs.exe
```

Сборка HGS:

```bat
cmake -S backend/hgs/core -B backend/hgs/core/build -DCMAKE_BUILD_TYPE=Release
cmake --build backend/hgs/core/build --config Release
```

## City-адаптер

```bat
git lfs install
git lfs pull --include="data/maps/graph_city_data.js"
cd backend/shiftplan
python -m shiftplan.city_map ../../data/maps/graph_city_data.js ^
  ../../data/examples/city_map_scenario_smoke.json out/input_city.json ^
  --signals ../../data/maps/signals_osm.js ^
  --signals ../../data/maps/signals_ksodd.js --diag out/diag.json
python -m shiftplan.cli out/input_city.json out/plan_city.json ^
  --engine swgi --snapshot out/snapshot_city.json
```

Если Git LFS не установлен, скачайте граф с проверкой SHA-256 командой
`python scripts/fetch_city_map.py --dest data/maps/graph_city_data.js` (нужен
`gh auth login` или `GH_TOKEN`). Граф обрабатывается одним загрузчиком для JSON и
`window.GRAPH_DATA=...;`; есть проверки схемы, геометрии и адресные ошибки.
Светофоры привязываются к ближайшему узлу, а несопоставленные точки видны в
`diag.signals`.

Просмотрщик `frontend/city-map.html` не загружает 50 МБ при открытии страницы.
Откройте его через локальный сервер (`python -m http.server 8000` из корня),
затем нажмите «Загрузить карту города»; загрузка и JSON-разбор идут в Web
Worker. Можно выбрать локальный файл вручную.

## Проверки

```bat
cd backend\shiftplan && python -m pytest tests -q
cd ..\..\frontend && node test/smoke.js && node test/api-smoke.js && node test/dom-static.js && node test/dom-smoke.js
```

Без собранного HGS тесты зелёные: `requires_hgs`-кейсы пропускаются
(`ALG-03`), остальные проверяют SWGI и детерминированный конвейер.

## Релиз

Версия, чеклист выпуска и заметки к `v0.1.0` — в [`docs/RELEASE.md`](docs/RELEASE.md).
Версия живёт в `backend/shiftplan/pyproject.toml` и `shiftplan.__version__`
(синхронность проверяет тест), `GET /api/health` отдаёт её как `api_version`.

## Ограничения текущей сборки

- API — локальный пилот без auth; не выставлять в интернет.
- Городской граф (~50 МБ) хранится в Git LFS; в обычных CI jobs LFS не скачивается.
- Excel пока не сохраняет `calibration_profile` (F-07).
- City-пайплайн передаёт `zone/tz/scale_start_utc`; для snapshot поле
  `scale_start_utc` обязательно и проверяется до расчёта.
- Старый анализ и подробный контракт данных — в `docs/PROJECT_ANALYSIS.md` и
  `docs/legacy/`.
