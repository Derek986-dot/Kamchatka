# frontend/ — статический интерфейс

Пользовательские сценарии диспетчера и оператора разбора описаны в
[`../docs/PRODUCT.md`](../docs/PRODUCT.md#4-сценарии-as-is--to-be); этот файл —
про то, как устроен UI.

Без сборки и CDN: HTML + CSS + обычный JS. Два экрана:

| Файл | Что это |
|---|---|
| `index.html` | диспетчерская панель: планирование + анализ GPS |
| `city-map.html` | canvas-просмотрщик городского графа |
| `js/util.js` | форматирование, CSV, цвета, парсинг времени |
| `js/gps.js` | импорт GPS CSV/JSON, split треков |
| `js/map.js` | SVG-карта: pan/zoom, слои, подсветка |
| `js/api.js` | клиент `/api/*` backend'а |
| `js/plan.js` | импорт input/plan, таймлайны, диагностика, маршрутный лист |
| `js/analytics.js` | GPS-факт vs план, пометки в `localStorage` |
| `js/app.js` | инициализация, вкладки, статус backend |
| `js/data-demo.js` | встроенный демо-вход/план (большой generated-файл) |
| `test/` | Node smoke/dom-тесты без зависимостей |

## Запуск

### С backend (рекомендуется)

```bat
python backend/api/server.py --port 8080
:: открыть http://127.0.0.1:8080/
```

Frontend получает статику от backend, а кнопка «Построить маршруты» вызывает
`POST /api/plan` и рисует реальный `plan.json`.

### Без backend (просмотрщик)

Открыть `frontend/index.html` через `file://`:

- работают демо-данные, импорт `input.json`/`plan.json`, GPS, пометки;
- `js/api.js` уходит в offline (fetch недоступен), расчёт на сервере не
  предлагается;
- `city-map.html` читает `../data/maps/*.js` (при `file://` путь работает).

## Контракт входа/выхода UI

### Вход, который импортирует пользователь

| Файл | Тип | Что проверяется |
|---|---|---|
| `input.json` | object | `meta/nodes/edges/dump/vehicles`, `priority_weights`, координаты, `length_m>0` |
| `plan.json` | object | `meta/unreachable/road_events/windrows/leftovers/loads/vehicles/metrics`, `start_s<=end_s`, геометрии |
| GPS CSV | CSV | машина, время, `lat/lon`; разделитель `,` или `;` |
| GPS JSON | array / `{points}` / `{tracks}` | те же поля |

`input.json`/`plan.json` типы — `data/README.md` и `backend/README.md`.
Импорт невалидного файла не затирает текущие данные и показывает ошибку.

### Выход в backend

`js/api.js` отправляет:

```json
{
  "input": { "...": "input.json" },
  "engine": "swgi",
  "options": {"time_limit_s": 10, "seed": 1}
}
```

Ожидает:

```json
{
  "ok": true,
  "engine": "swgi",
  "metrics": {"windrows": 64, "loads": 146, "makespan_s": 28955.2},
  "plan": { "...": "plan.json" }
}
```

Ошибка: `{"ok":false,"error":{"message":"..."}}`; UI показывает сообщение и
предлагает проверить, что backend запущен.

### Выход в браузер

- `plan.json` -> таймлайны, карта, диагностика, маршрутный лист (CSV/печать).
- `localStorage` -> пометки оператора (ключ `snegoplan.notes.<input>.<date>`).

## Поток «Построить маршруты»

```text
input imported (S.input)
  -> SP.api.plan(S.input)
  -> POST /api/plan
  -> plan.json
  -> SP.plan.importPlanJson(...)
  -> renderAll(): карта, таймлайны, KPI
```

Если backend offline:

- для демо-входа подставляется встроенный `SP.DEMO_PLAN`;
- иначе показывается подсказка запустить `python backend/api/server.py`.

## Тесты

```bat
cd frontend
node test/smoke.js       :: чистые функции, GPS, демо, CSV
node test/api-smoke.js   :: клиент /api/* (online/offline, тело запроса)
node test/dom-static.js  :: id из JS есть в index.html, порядок скриптов
node test/dom-smoke.js   :: мини-DOM: демо, смена/сдвиг, импорт, лист, пометки
```

## Ограничения

- SVG-карта рисует все рёбра; городской граф (81k) может подвесить вкладку
  (F-14). Для города используйте `city-map.html` (canvas) или bbox.
- Пометки живут в `localStorage` и не синхронизируются.
- Excel в браузере не разбирается; конвертация — backend (`xlsx_io.py`).
- UI не заменяет backend-валидацию: это только клиентская проверка.
- backend не аутентифицирует запросы; не выставлять в интернет.

## Как добавить экран

1. Создать `frontend/<page>.html` с подключением `js/util.js` (и `js/api.js`,
   если нужен backend).
2. Добавить ссылку в шапку `index.html`.
3. Для новых ручек — сначала `docs/API.md` и `backend/api/server.py`, затем
   метод в `js/api.js`.
