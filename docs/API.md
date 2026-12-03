# HTTP API Снегоплана

Текущая реализация — FastAPI (`src/shiftplan/api/`) под uvicorn; логика без
HTTP — `src/shiftplan/services/api_logic.py`. Схема OpenAPI отдаётся по
`/api/openapi.json` и `/api/docs`; снимок `docs/openapi.json` проверяется
`poe openapi-check` (см. [`adr/0004-fastapi.md`](adr/0004-fastapi.md)).

База: `http://127.0.0.1:8080` (по умолчанию). Формат — JSON UTF-8, кроме
статики, картинок и файлов данных.

## Запуск

```bat
python -m shiftplan.cli serve --host 127.0.0.1 --port 8080 --engine swgi
```

`--engine` задаёт движок по умолчанию для `/api/plan`
(`swgi` или `hgs`). Переменная окружения — `SNEGOPLAN_DEFAULT_ENGINE`.
`swgi` работает без внешних зависимостей; `hgs` требует собранный бинарник
(см. [`runbook.md`](runbook.md) и [`algorithms/hgs.md`](algorithms/hgs.md)).

## Общие правила

- Только `/api/*` — логика; `/data/*` и файлы SPA — статика.
- CORS отдаётся только локальным origin (`http://127.0.0.1:<port>`,
  `http://localhost:<port>`, `http://[::1]:<port>`). Заголовок
  `Access-Control-Allow-Origin: *` не используется.
- POST с чужим `Origin` — `403`; POST без
  `Content-Type: application/json` — `415`.
- Тело запроса ограничено 32 MiB по умолчанию (`SNEGOPLAN_MAX_BODY_MB`);
  пустое тело и неверный `Content-Length` — `400`, превышение — `413`.
- Аутентификации нет; сервер предназначен только для localhost
  (см. [`adr/0003-localhost-deployment.md`](adr/0003-localhost-deployment.md)).
- Методы: `GET`, `HEAD`, `POST`, `OPTIONS`. Прочие — `405` с заголовком
  `Allow`.

Формат ошибки:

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
| `400` | неверный формат/тип/диапазон запроса |
| `403` | POST с нелокального `Origin` |
| `404` | неизвестный эндпоинт или файл не найден |
| `405` | метод не поддерживается |
| `413` | тело запроса или полный граф слишком велики |
| `415` | POST без `application/json` |
| `422` | запрос валиден, но не выполним (например, HGS не собран) |
| `500` | внутренняя ошибка |
| `502` | ошибка внешнего движка HGS |

## Эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/api/health` | статус, версия API, движки, наличие HGS |
| GET | `/api/contractors` | список подрядчиков из `data/contractors.json` |
| GET | `/api/plans/demo` | готовый демо-план `data/examples/demo_plan_city.json` |
| GET | `/api/analytics/demo` | демо-GPS `data/examples/demo_gps_city.json` |
| GET | `/api/tiles/{z}/{x}/{y}.png` | тайл карты (локальный кэш/прокси OSM) |
| GET | `/api/maps` | список карт в `data/maps/` |
| GET | `/api/maps/{name}` | граф или его GeoJSON-срез |
| GET | `/api/examples` | список файлов `data/examples/` |
| GET | `/api/examples/{name}` | JSON-пример или файл как есть |
| POST | `/api/plan` | расчёт плана по `input.json` / Excel |
| POST | `/api/city/adapt` | city-граф + сценарий → `input.json` |
| POST | `/api/plans/build` | демо-план района для подрядчика |
| GET | `/api/analytics/reasons` | канонические коды причин для UI |
| POST | `/api/analytics/policy/preview` | причины оператора → кандидат edge policy (до/после) |

### `GET /api/health`

```json
{
  "status": "ok",
  "api_version": "1",
  "version": "0.1.0",
  "default_engine": "swgi",
  "engines": [
    {"name": "swgi", "available": true},
    {"name": "hgs", "available": false}
  ],
  "excel": true,
  "ui": true,
  "graph": "ready",
  "max_body_mb": 32
}
```

`hgs` при наличии бинарника дополнительно содержит `version`, `built_at`,
`compiler` из `BUILD_INFO.json`.

### `GET /api/contractors`

```json
{"ok": true, "contractors": [{"id": "...", "name": "...", "...": "..."}]}
```

### `GET /api/plans/demo` и `GET /api/analytics/demo`

```json
{"ok": true, "name": "city", "plan": { "...": "..." }}
```

```json
{"ok": true, "demo": { "...": "..." }}
```

Если файл отсутствует — `404`.

### `GET /api/tiles/{z}/{x}/{y}.png`

Возвращает PNG/JPEG/WebP с `Cache-Control: public, max-age=86400`.
Кэш — `data/tiles/`, источник — `SNEGOPLAN_TILE_URL`
(по умолчанию `https://tile.openstreetmap.org/{z}/{x}/{y}.png`).
Неверный номер тайла — `400`/`404`.

### `GET /api/maps`

```json
{"ok": true, "maps": [{"name": "graph_city_data.js", "kind": "graph-js", "size_bytes": 123}]}
```

`kind`: `graph-js`, `signals-js`, `json`.

### `GET /api/maps/{name}`

Параметры:

| Параметр | Значение |
|---|---|
| `summary=1` | только `nodes`/`edges`/`meta`, без геометрии |
| `bbox=minlon,minlat,maxlon,maxlat` | GeoJSON-срез по bbox |
| `format=geojson` | GeoJSON-срез (bbox из `meta.bbox`, если не задан) |
| `max_edges` | лимит рёбер среза (1…200000, по умолчанию 12000) |
| `priority_max` | максимум приоритета (1…3, по умолчанию 3) |
| `simplify` | допуск упрощения полилиний (число) |
| `nodes=1` | включить узлы в GeoJSON |
| `full=1` | отдать полный граф явно |

Без `summary`/`bbox`/`format`/`full` граф больше 8 MiB даёт `413`:
используйте `?summary=1` или `?format=geojson&bbox=...`.

### `GET /api/examples` и `GET /api/examples/{name}`

`/api/examples` возвращает `{"ok": true, "examples": [{"name": ..., "size_bytes": ...}]}`.
`/api/examples/{name}` для `.json` отдаёт `{"ok": true, "name": ..., "data": ...}`,
иначе — файл как есть. Имя проверяется на выход за пределы
`data/examples/`.

### `POST /api/plan`

Тело — JSON-объект. Источник входа выбирается по приоритету:

| Поле | Тип | Смысл |
|---|---|---|
| `input` | object | готовый `input.json` |
| `input_xlsx_base64` | string | Excel в base64 (плюс `filename`) |
| `input_path` | string | имя файла в `data/examples/` (JSON или Excel) |
| `engine` | string | `swgi` или `hgs`; по умолчанию движок сервера |
| `options` | object | `hgs` (путь к бинарнику), `time_limit_s`, `seed` |

Ответ:

```json
{
  "ok": true,
  "engine": "swgi",
  "hgs": {"available": true, "path": "..."},
  "metrics": {"windrow_volume_m3": 0, "loaded_m3": 0, "...": "..."},
  "input_meta": {"name": "..."},
  "plan": { "...": "полный plan.json, см. contract.md" }
}
```

Ошибки: `400` — невалидный вход/engine/options; `422` — `engine=hgs`, но
бинарник не найден; `502` — ошибка HGS; `400` — ошибка расчёта.

### `POST /api/city/adapt`

```json
{
  "graph": {"nodes": [], "edges": [], "meta": {}},
  "scenario": {"meta": {}, "vehicles": {}, "required": {}},
  "snow_cm": 8
}
```

Ответ: `{"ok": true, "input": {...}, "diagnostics": {...}}`.
Ошибки city-адаптера — `400`.

### `POST /api/plans/build`

Демо-план района для подрядчика:

| Поле | Тип | По умолчанию |
|---|---|---|
| `contractor_id` | string | обязателен |
| `bbox` | `[minlon,minlat,maxlon,maxlat]` | `contractor.district` |
| `engine` | `swgi`/`hgs` | движок сервера |
| `snow_cm` | number | `8`, зажимается в `0…60` |
| `plows` | int | `5` (1…50) |
| `loaders` | int | `2` (0…50) |
| `trucks` | int | `4` (1…200) |
| `ways_per_plow` | int | `4` (1…20) |
| `shift_start` | number | — |
| `edge_policy` | object | — (применяется только при `status=approved`) |

Ответ: `ok`, `engine`, `contractor`, `bbox`, `plan`, `analytics`
(для HGS — `diagnostics`), `edge_policy_applied`, `edge_policy_version`. Кандидат
(`status=candidate`) принимается, но не влияет на план. Ошибки: `404` —
подрядчик/граф не найдены, `400` — формат/диапазон/невалидная политика,
`422` — HGS недоступен или район пуст.

### `POST /api/analytics/policy/preview`

Stateless: превращает подтверждённые причины оператора в кандидат edge policy и
показывает «до/после» весов. Ничего не пишет в SQLite.

| Поле | Тип | По умолчанию |
|---|---|---|
| `reviews` | array | `[]` |
| `min_support` | int ≥ 1 | `1` |
| `current_policy` | object | — (для колонки «до») |

Элемент `reviews`:

| Поле | Значение |
|---|---|
| `edge_id` | ребро события (для `deviation` — синоним планового) |
| `planned_edge_id` | плановое ребро (для `deviation`) |
| `actual_edge_id` | фактическое ребро объезда |
| `event_type` | `missing_pass` / `extra_pass` / `deviation` |
| `reason` | канонический код или алиас (см. ниже) |
| `vehicle_id`, `shift_id`, `comment`, `planned_street`, `actual_street` | необязательные |

Канонические причины: `wrong_street`, `traffic`, `equipment_fault`, `snow`,
`closure`, `loading_queue`, `gps_gap`, `dispatcher_change`, `other`, `unknown`.
Старые коды читаются через алиасы (`blocked` → `closure`, `equipment` →
`equipment_fault`, `wrong_road` → `wrong_street`, `weather` → `snow`,
`missing_pass` → `other`). Неизвестный непустой код → `400`.

Ответ: `ok`, `policy` (кандидат, `status=candidate`), `edges[]`
(`edge_id`, `planned_edge_id`, `actual_edge_id`, `travel_before/after`,
`priority_before/after`, `skip_service`, `reasons`, `explanation`),
`examples[]` (отклонения с плановым/фактическим ребром) и `explanation[]`.
Веса применяются к плановому ребру; фактическое идёт в `evidence`.

### `GET /api/analytics/reasons`

`{"ok": true, "reasons": [{"code": "wrong_street", "label": "Не та улица / объезд"}, ...]}`
— канонический порядок для `select` в SPA; `unknown` в UI не предлагается.

## Статика

- `GET /` — `web/dist/index.html`, если SPA собрана; иначе `503` с
  подсказкой собрать SPA.
- `GET /data/*` — файлы из `data/`.
- Прочие пути — файлы собранного SPA (`web/dist/`).

См. [`contract.md`](contract.md) для форматов `input.json`, `plan.json` и
снимка; [`data.md`](data.md) — для карт и примеров.
