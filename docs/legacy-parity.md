# Legacy frontend parity (T6.5, D2, F-26)

Таблица соответствия между статическим фронтендом `frontend/` и React SPA в
`web/`. **Статус:** `frontend/` удалён в W5c; таблица сохранена как
историческая запись решения. `web/` — единственный фронтенд
(см. [ADR-0002](adr/0002-drop-legacy-frontend.md)).

Легенда: **KEPT** — перенесено как есть/адаптировано; **PARTIAL** — часть
поведения перенесена, остальное осознанно убрано; **DROPPED** — возможность
не переносится.

## Легаси API

| Легаси-вызов | Где в `frontend/` | Эквивалент в SPA | Статус / причина |
| --- | --- | --- | --- |
| `GET /api/health` | `js/app.js:107` (`SP.api.health`) — статус backend в шапке | `fetchHealth()` в `web/src/api.ts` (таймаут 5 с); индикатор backend и селектор движков в `PlannerPanel`. Тип ответа генерируется из `docs/openapi.json` (`npm run gen:api`). | **KEPT** |
| `GET /api/maps` (список файлов карт) | `js/api.js:85` (`SP.api.maps`) — UI списка не использовал | Нет. SPA фиксирует имя графа `CITY_GRAPH = "graph_city_data.js"` в `MapView`. | **DROPPED** — список карт не нужен, город один |
| `GET /api/maps/{name}` (`?format=geojson&bbox=…`) | `city-map.html` грузит `data/maps/graph_city_data.js` напрямую; серверный geojson-срез был доступен | `fetchGraphBbox()` в `web/src/api.ts` (таймаут 30 с), который рисует базовый дорожный граф в `MapView`. | **KEPT** (адаптировано: только bbox-срез) |
| `GET /api/maps/{name}?summary=1` | UI не использовал | — | **DROPPED** — метаданные графа в UI не показывались |
| `GET /api/maps/{name}?full=1` (полный граф ~50 МБ) | UI не использовал (city-map читал локальный файл/скрипт) | — | **DROPPED** — полный граф в браузер не грузим, только geojson-срез |
| `GET /api/examples` (список примеров) | `js/api.js:86` (`SP.api.examples`) — UI список не использовал | — | **DROPPED** — список не отображался |
| `GET /api/examples/{name}` (скачать файл) | — (legacy читал `data/examples/input.json` как статику) | Кнопка «Шаблон» в `PlannerPanel` открывает `/api/examples/demo_input.xlsx`. | **KEPT** (только `demo_input.xlsx`) |
| `POST /api/plan` (JSON-вход → план) | `js/plan.js:241` (`SP.api.plan`) — импорт `input.json` + `plan.json` | `buildPlanFromExcel()` в `web/src/api.ts` (таймаут 180 с) — импорт Excel (`.xlsx`) через `/api/plan`; отдаёт `plan`, `metrics`, `engine`. | **KEPT** (адаптировано: Excel вместо JSON-входа) |
| `POST /api/city/adapt` (адаптация городского графа) | `js/api.js:93` (`SP.api.adaptCity`) — **вызовов в UI нет** (мёртвый код) | — | **DROPPED** — возможность не использовалась на практике (см. ADR-0002) |

> Эндпоинты `GET /api/plans/demo`, `GET /api/analytics/demo`, `GET /api/contractors`
> и `POST /api/plans/build` — новые, их в legacy не было; в таблицу не включены.

## Легаси-страницы и UI

| Легаси-возможность | Где в `frontend/` | Эквивалент в SPA | Статус / причина |
| --- | --- | --- | --- |
| Диспетчерская панель (`index.html`): вкладки «Планирование»/«Анализ», карта, таймлайн, легенда, маршрутный лист | `index.html`, `js/*` | `web/src/App.tsx` + `PlannerPanel`, `AnalyticsPanel`, `MapView`, `Timeline`, `KpiBar`. | **KEPT** (переписано на React) |
| Просмотр городской карты (`city-map.html`): отдельная страница, canvas, подгрузка `graph_city_data.js`, слой светофоров, выбор локального файла | `city-map.html`, `city-map-worker.js`, `js/*` | Дорожный граф рисуется в `MapView` (maplibre) через `fetchGraphBbox`. Отдельной страницы, слоя светофоров, загрузки локального файла и фонового воркера нет. | **PARTIAL** — просмотр графа перенесён; остальное **DROPPED** |
| Слой/статус светофоров (`signals_ksodd.js`, `signals_osm.js`) | `city-map.html:39-40` | — | **DROPPED** — не входит в MVP SPA |
| Локальный выбор файла графа (`.json`/`.js`) | `city-map.html` | — | **DROPPED** — SPA всегда берёт граф с сервера |
| Импорт `input.json` / `plan.json` | `index.html` (`#fileInput`, `#filePlan`) | Импорт Excel в `PlannerPanel` (`.xlsx`). | **DROPPED** (заменено на Excel-импорт) |
| Демо-вход + демо-план (кнопки `btnDemoInput`, `btnDemoPlan`) | `index.html` | Сборка демо-плана в `PlannerPanel` (`buildDemoPlan` → `POST /api/plans/build`); «Шаблон» для Excel. | **KEPT** (адаптировано) |
| Импорт GPS (CSV/JSON), демотреки, нарушения | `index.html` вкладка «Анализ» | `AnalyticsPanel` (импорт GPS, отклонения). При `analytics: null` панель скрывается с пояснением. | **KEPT** |
| Статические ассеты `frontend/css`, `frontend/js`, `frontend/node_modules`, `frontend/test` | `frontend/` | `web/src/styles.css`, компоненты SPA, Vitest-тесты в `web/src`. | **DROPPED** (удаляются вместе с `frontend/` в W5c) |

## Итог

Все используемые на практике legacy-возможности перенесены в SPA. Не
перенесены только те, что либо не использовались (`/api/city/adapt`, списки
`/api/maps` и `/api/examples`), либо являются частью отдельной страницы
`city-map.html` (светофоры, локальная загрузка файла). Эти пункты явно помечены
**DROPPED** выше и в [ADR-0002](adr/0002-drop-legacy-frontend.md).
