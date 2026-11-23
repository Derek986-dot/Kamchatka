# backend/api — HTTP-слой

`server.py` — stdlib `ThreadingHTTPServer`, который:

1. отдаёт `frontend/` и `data/`;
2. предоставляет JSON API `/api/*`;
3. вызывает `shiftplan.plan.build_plan` и `city_map.build_shiftplan_input`.

## Запуск

Из корня проекта:

```bat
python backend/api/server.py --port 8080 --engine swgi
```

Опции:

| Флаг | Тип | По умолчанию | Смысл |
|---|---|---|---|
| `--host` | string | `127.0.0.1` | адрес |
| `--port` | int | `8080` | порт |
| `--engine` | `swgi`/`hgs` | `swgi` | движок `/api/plan` |

Env: `SHIFTPLAN_API_ENGINE`.

## Эндпоинты

| Метод | Путь | Вход | Выход |
|---|---|---|---|
| GET | `/api/health` | — | `{status,engine,hgs,...}` |
| GET | `/api/maps` | — | список карт |
| GET | `/api/maps/{name}` | — | `{graph}` / summary |
| GET | `/api/examples` | — | список примеров |
| GET | `/api/examples/{name}` | — | JSON/файл |
| POST | `/api/plan` | `{input\|input_path, engine, options}` | `{plan, metrics}` |
| POST | `/api/city/adapt` | `{graph, scenario, snow_cm}` | `{input, diagnostics}` |

Полный контракт: `docs/API.md`.

## Ограничения

- 64 MiB на тело запроса.
- Один расчёт плана за раз (`PLAN_LOCK`).
- CORS `*`, без auth — локальный пилот.
- `hgs` без бинарника -> 422, без fallback.
