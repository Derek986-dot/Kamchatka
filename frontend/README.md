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

## Экраны и состояния (WEB-02)

Макет согласован до добавления новых экранов: у каждого экрана есть явные
состояния `loading`, `empty`, `error`, и все они показываются одним компонентом
сообщения. Классы состояний — `.is-loading`, `.is-empty`, `.is-error` (плюс
`.is-ok`, `.is-warn`, `.is-info`) — работают и на `.msg`, и на контейнерах
(`#tlBox`, `#anTl`, `#notesList`, `#sheetBox`, `#status`).

| Экран | loading | empty | error |
|---|---|---|---|
| Планирование (`index.html#tab-plan`) | чтение импортируемого файла и расчёт на backend: `#planMsg.is-loading`, `#btnBuild[aria-busy=true]` | нет входа/плана — `#planMsg.is-empty`; нет таймлайнов — `#tlBox.is-empty`; нет маршрутного листа — `#sheetBox.is-empty`; нет диагностики — `#diagBox.is-empty` | отказ импорта и ошибка backend — `#planMsg.is-error` (role=alert, aria-live=assertive) |
| Анализ (`index.html#tab-analytics`) | чтение GPS-файла — `#anMsg.is-loading` | нет GPS — `#anMsg.is-empty`, `#anTl.is-empty`; нет пометок — `#notesList.is-empty` | ошибка импорта GPS / localStorage — `#anMsg.is-error` |
| Карта города (`city-map.html`) | загрузка встроенного графа и файла — `#status.is-loading` | граф не пришёл — `#status.is-empty` + оверлей `#empty.is-empty` | битый JSON/GeoJSON — `#status.is-error` |

Общий компонент — `SP.ui.message(el, state, html)` и `SP.ui.emptyBlock(title, hint)`
в `js/util.js`: один класс `.msg.is-<state>`, один `aria-live`-контракт, один
вид. Новые статусы добавляются через `SP.ui.STATES`, а не собственной разметкой.

### Доступность

- **Клавиатура.** Первый `Tab` — ссылка «Перейти к содержимому» (`#tab-plan`).
  Вкладки — ARIA tabs: `role="tablist"`, `aria-selected`, стрелки ←/→, Home/End.
  Файловый импорт — `input.sr-only` внутри `label.btn` (фокусируется, открывается
  Enter/Space). Карта города: `canvas[tabindex=0]`, стрелки — сдвиг, `+`/`−` —
  масштаб, `0` — вся карта.
- **Фокус.** Видимое кольцо `:focus-visible` (3 px `#1d4ed8`, offset 2 px) на
  кнопках, вкладках, полях, `summary`, ссылках и карте.
- **Статусы.** `#planMsg`, `#anMsg`, `#graphNote`, `#apiStatus`, `#shiftInfo`,
  `#anInfo`, `#status`, `#signalStatus` — `role="status"` + `aria-live="polite"`;
  ошибки объявляются как `role="alert"` + `aria-live="assertive"`.
- **Подписи.** У каждого `input`/`select`/`textarea` есть `label` (обёртка или
  `for`); у иконочных кнопок (`−`, `+`) — `aria-label`.
- **Контраст.** Текст — не ниже WCAG AA 4.5:1 на светлом фоне (проверяется
  `test/a11y-static.js`); базовые линии графа — не ниже 3:1 как графика.
- **Мобильная ширина 360 px.** `@media (max-width: 420px)` в `css/style.css` и в
  `city-map.html`: без горизонтального скролла, карта 300 px, подписи таймлайна
  не обрезаются.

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
node test/dom-static.js  :: id из JS, aria-live/подписи/фокус, состояния loading|empty|error
node test/a11y-static.js :: контраст WCAG AA, подписи city-map, 360 px, клавиатура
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
