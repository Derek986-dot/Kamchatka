# HTTP API Снегоплана

Сервер: `backend/api/server.py`  
База: `http://127.0.0.1:8080` (по умолчанию)  
Формат: JSON UTF-8, кроме статики и файлов данных.

Запуск:

```bat
python backend/api/server.py --port 8080 --engine swgi
```

`--engine` задаёт движок по умолчанию для `/api/plan` (`swgi` или `hgs`).
Переменная окружения: `SHIFTPLAN_API_ENGINE`.

CORS: `Access-Control-Allow-Origin: *` (локальная разработка). Auth нет —
не выставлять в интернет.

## Правила контракта (Frontend ↔ Backend)

1. **Только `/api/*`.** Frontend не читает файловые пути и не подставляет
   `data/...` в запросы: карты, примеры и расчёт доступны исключительно через
   ручки из этого документа (`frontend/js/api.js`).
2. **Исключение — статика просмотрщика.** `city-map.html` вправе получать
   `/data/*` и `/js/*`/`/css/*` как статику; это чтение, а не вызов логики.
3. **Коды ошибок стабильны.** Набор `400/404/413/422/500/502` не меняется без
   версии API; клиент опирается на HTTP-код, а `error.message` показывает
   человеку.
4. **Версия API.** `GET /api/health` возвращает `api_version`; ломающее
   изменение контракта = повышение версии + запись в этом файле.
5. **Никаких файловых путей из браузера.** `input_path` — имя файла из
   `data/examples/`, а не абсолютный путь; выход за пределы каталога запрещён.
6. **Один источник правды.** Меняешь ручку — меняешь `docs/API.md`, тесты
   `frontend/test/api-smoke.js` и клиент `frontend/js/api.js` в одном PR.

## Типы в схемах

- `string`, `number`, `integer`, `boolean`, `object`, `array<T>`, `null`.
- Время — секунды (`number`) от начала смены, если не указано `_utc`.
- Координаты — `[lon, lat]` WGS84, `number`.

## Ошибки

Все ошибки API:

```json
{
  "ok": false,
  "error": {
    "message": "человекочитаемое сообщение",
    "details": null
  }
}
```

| Код | Значение |
|---|---|
| 200 | успех |
| 204 | preflight |
| 400 | невалидный JSON/поля/сценарий/данные |
| 404 | endpoint или файл не найдены |
| 413 | тело больше 64 MiB |
| 422 | запрошен HGS, но бинарник не найден; ошибка валидации движка |
| 502 | HGS вернул ошибку |
| 500 | внутренняя ошибка |

---

## `GET /api/health`

Проверка живости и доступности движков.

Ответ `200`:

```json
{
  "status": "ok",
  "api_version": "0.1.0",
  "default_engine": "swgi",
  "engines": ["swgi", "hgs"],
  "hgs": {"available": false, "path": null},
  "max_body_mb": 64
}
```

| Поле | Тип | Описание |
|---|---|---|
| `status` | string | `ok` |
| `api_version` | string | версия API |
| `default_engine` | string | `swgi` / `hgs` |
| `engines` | array<string> | допустимые движки |
| `hgs.available` | boolean | найден ли бинарник |
| `hgs.path` | string \| null | путь к бинарнику |
| `max_body_mb` | integer | лимит тела |

---

## `GET /api/maps`

Список карт из `data/maps/`.

Ответ `200`:

```json
{
  "ok": true,
  "maps": [
    {"name": "graph_city_data.js", "kind": "graph-js", "size_bytes": 52894291},
    {"name": "signals_osm.js", "kind": "signals-js", "size_bytes": 12443}
  ]
}
```

| Поле | Тип |
|---|---|
| `name` | string |
| `kind` | `"graph-js"` \| `"signals-js"` \| `"json"` |
| `size_bytes` | integer |

---

## `GET /api/maps/{name}`

Загружает карту через канонический `backend/city_map.py` (JS-обёртка
`window.GRAPH_DATA=` поддерживается).

Query:

| Параметр | Тип | Описание |
|---|---|---|
| `summary` | `"1"` | вернуть только счётчики, без полного графа |

`GET /api/maps/graph_city_data.js?summary=1` -> `200`:

```json
{
  "ok": true,
  "name": "graph_city_data.js",
  "nodes": 39023,
  "edges": 81510,
  "meta": {"name": "...", "bbox": [158.45, 52.88, 158.83, 53.17]}
}
```

Без `summary` -> `200`:

```json
{"ok": true, "name": "graph_city_data.js", "graph": {"meta": {}, "nodes": [], "edges": []}}
```

`404` если файла нет; `400` если JSON не разобран.

---

## `GET /api/examples`

Список файлов в `data/examples/`.

```json
{
  "ok": true,
  "examples": [
    {"name": "input.json", "size_bytes": 9407},
    {"name": "demo_input.xlsx", "size_bytes": 11680}
  ]
}
```

## `GET /api/examples/{name}`

- `.json` -> `200 {"ok":true,"name":"...","data":{...}}`
- остальные (`.csv`, `.xlsx`) -> файл как есть (`Content-Type` по расширению).

`404` если нет; выход за пределы `data/examples` запрещён.

---

## `POST /api/plan`

Главная ручка: считает план смены.

Тело запроса:

```json
{
  "input": { "...": "input.json по контракту" },
  "engine": "swgi",
  "options": {
    "time_limit_s": 10,
    "seed": 1,
    "hgs": "C:/path/to/hgs.exe"
  }
}
```

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `input` | object | да* | входной JSON (см. `data/README.md`) |
| `input_path` | string | да* | альтернатива: имя файла из `data/examples/` |
| `engine` | `"swgi"` \| `"hgs"` | нет | по умолчанию серверный |
| `options.time_limit_s` | number | нет | лимит HGS, сек |
| `options.seed` | integer | нет | seed HGS |
| `options.hgs` | string | нет | явный путь к HGS |

\* нужен ровно один из `input` / `input_path`.

Ответ `200`:

```json
{
  "ok": true,
  "engine": "swgi",
  "hgs": {"available": false, "path": null},
  "metrics": {
    "windrow_volume_m3": 3264.0,
    "loaded_m3": 1971.8,
    "leftover_m3": 1292.2,
    "loads": 146,
    "windrows": 64,
    "unreachable": 2,
    "makespan_s": 28955.2
  },
  "plan": { "...": "plan.json по контракту" }
}
```

`errors`:

- `400` — `input` не объект, невалидный `input.json`, ошибка данных;
- `422` — `engine=hgs`, но бинарник не найден (в `details.hgs`);
- `502` — HGS вернул ошибку.

Пример:

```powershell
$body = @{ input_path = "input.json"; engine = "swgi" } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8080/api/plan -Method Post `
  -ContentType "application/json" -Body $body
```

---

## `POST /api/city/adapt`

Преобразует городской граф + сценарий в `input.json` (без расчёта плана).

Тело:

```json
{
  "graph": {"nodes": [], "edges": []},
  "scenario": {"meta": {}, "vehicles": {}, "dump": {}, "required": {}},
  "snow_cm": 8
}
```

| Поле | Тип | Обяз. | Описание |
|---|---|---|---|
| `graph` | object | да | `{nodes, edges}` road_graph_project |
| `scenario` | object | да | сценарий смены (см. `data/README.md`) |
| `snow_cm` | number | нет | перекрывает `scenario.meta.snow_cm` |

Ответ `200`:

```json
{
  "ok": true,
  "input": {"meta": {}, "nodes": [], "edges": [], "vehicles": {}},
  "diagnostics": {
    "dropped_zero_length": [],
    "width": {"oneway": 0, "share": 0, "shared": 0},
    "shared_pairs": {"kept_by_reach": 0, "kept_by_id": 0, "transit_only": 0},
    "required_selected": 0
  }
}
```

`400` — `CityMapError` (нет снега/required, несуществующие узлы, пустые
`priority_weights` и т.п.).

---

## `GET /api/tiles/{z}/{x}/{y}.png`

Растровая подложка OSM через локальный кэш `data/tiles/<z>/<x>/<y>.png`.

- первый запрос к тайлу скачивает его с `tile.openstreetmap.org`
  (адрес переопределяется `SNEGOPLAN_TILE_URL`) и кладёт в кэш;
- повторные запросы отдаются с диска с `Cache-Control: public, max-age=86400`;
- `400` — `z` вне `0..19` или `x/y` вне диапазона зума; `502` — tile-сервер
  недоступен;
- атрибуция «© OpenStreetMap contributors» показывается на карте; для
  публичного сервиса нужен свой tile-сервер (OSM tile usage policy).

Предзагрузка региона (скачать один раз):

```bat
python scripts/fetch_tiles.py --zoom-min 11 --zoom-max 14 --yes
```

Кэш не коммитится (`/data/tiles/` в `.gitignore`).

## Статика

| Путь | Источник |
|---|---|
| `/` | `frontend/index.html` |
| `/city-map.html` | `frontend/city-map.html` |
| `/js/*`, `/css/*` | `frontend/` |
| `/data/*` | `data/` (нужно для `city-map.html`) |

HTML/JS отдаются с `Cache-Control: no-cache`; выход за пределы папок
заблокирован.

---

## Пример полного сценария

```bat
:: терминал 1
python backend/api/server.py --port 8080 --engine swgi

:: терминал 2
curl -s http://127.0.0.1:8080/api/health
curl -s -X POST http://127.0.0.1:8080/api/plan ^
  -H "Content-Type: application/json" ^
  -d "{\"input_path\":\"input.json\",\"engine\":\"swgi\"}"
```

Ожидаемо: `health.status=ok`, `plan.ok=true`, `plan.metrics.windrows>0`.
