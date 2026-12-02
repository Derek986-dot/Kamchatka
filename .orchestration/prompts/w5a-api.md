# W5a — FastAPI skeleton + health + OpenAPI check (T4.2, T4.8, health of T4.3)

Ты кодер. Работай только в главном checkout:

```
C:\Users\Kaban4ick\projects\Kamchatka
```

Не используй `.worktrees/`. Не запускай `git commit/push/checkout`. Не трогай `main`.
Читай `.orchestration/TZ.txt` → раздел `4.3` (Settings, Health, Error envelope,
Static serving), `T4.2`, `T4.4`, `T4.8`.

## Окружение

* Windows, `sh` (Git Bash). Python: `.venv/Scripts/python.exe` (3.12).
* В venv уже есть `fastapi`, `uvicorn`, `pydantic>=2`, `pydantic-settings`, `httpx`,
  `openapi-spec-validator`. Не устанавливай новые зависимости — сообщи в отчёте, если нужны.
* Живой сервер остаётся `legacy_server.py` — **не удаляй его**, `poe run` не меняй.
* `web/dist/index.html` существует.

## Write-scope

Разрешено (новые файлы):
* `src/shiftplan/api/**` (`__init__.py`, `app.py`, `errors.py`, `deps.py`, `health.py`)
* `src/shiftplan/core/config.py`
* `scripts/openapi_check.py`
* `docs/openapi.json` (сгенерированный)
* `tests/integration/test_health.py`

Запрещено: `src/shiftplan/legacy_server.py`, `src/shiftplan/cli.py`, `pyproject.toml`,
`data/**`, `web/**`, `src/shiftplan/domain/**`, `src/shiftplan/engines/**`,
`src/shiftplan/services/demo.py`, прочие тесты.

## Задачи

1. **`core/config.py`.** `Settings(BaseSettings)` с полями из 4.3 ровно: `host`, `port`,
   `token`, `data_dir`, `hgs_bin`, `default_engine`, `plan_concurrency`, `max_body_mb`,
   `allowed_origins`, `tiles_proxy`, `tiles_cache_max_mb`, `analytics_db`; env-prefix
   `SNEGOPLAN_`. `data_dir` по умолчанию `<repo>/data` (через `pathlib`, 4× dirname).
   `analytics_db` по умолчанию `<data_dir>/analytics.sqlite`.
2. **`api/app.py`.** `create_app(settings=None) -> FastAPI`; version из
   `shiftplan.__version__`. Подключи роутер health. Обработчики ошибок из
   `api/errors.py` (конверт `{"ok": false, "error": {code, message, details, request_id}}`),
   middleware `X-Request-ID` (генерировать/пробрасывать) и лимит тела по `max_body_mb`.
   Статика: если `web/dist/index.html` есть — `StaticFiles(html=True)` на `/`; если нет —
   `GET /` возвращает 503 HTML ровно с текстом
   `SPA is not built: run uv run poe web-build`. Приложение не должно падать без dist.
3. **`api/health.py`.** `GET /api/health` — поля строго по 4.3:
   `status`, `api_version` ("1"), `version`, `default_engine`, `engines` (список
   `{name, available, version?, path?}` для `swgi`, `hgs`, `lns`), `excel` (bool:
   import openpyxl), `ui` (bool: наличие `web/dist/index.html`), `graph`
   ("ready"/"loading"; можно "ready"), `max_body_mb`. Доступность hgs — из
   `engines.hgs_cpp`/резолвинга бинарника, без падения при отсутствии.
   `HEAD /api/health` → 405 с `Allow: GET, POST, OPTIONS` (T4.4). PUT/PATCH/DELETE → 405.
4. **`scripts/openapi_check.py`.** Дамп `app.openapi()` в
   `os.path.join(repo_root, "docs", "openapi.json")` (НЕ литералом — docs-check ловит
   литеральные пути), валидация через `openapi_spec_validator`, провал при расхождении;
   флаг `--update` перезаписывает. Печатать понятную подсказку.
5. **`tests/integration/test_health.py`.** `TestClient(create_app())`: 200 и обязательные
   ключи; `ui` соответствует наличию dist; HEAD → 405; неизвестный путь → 404 с конвертом.

## Правила

* Стиль T4.4: тяжёлые обработчики — `def`, только I/O — `async def`. У health — `response_model`.
* Не ломай импорт пакета `shiftplan`; новые модули не должны импортироваться из живого сервера.
* `ruff` должен быть чистым на новых файлах.

## Приёмка (приложить вывод)

```sh
PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/integration/test_health.py -q
PYTHONPATH=src .venv/Scripts/python.exe scripts/openapi_check.py --update
PYTHONPATH=src .venv/Scripts/python.exe scripts/openapi_check.py
PYTHONPATH=src .venv/Scripts/python.exe -m ruff check src/shiftplan/api src/shiftplan/core/config.py scripts/openapi_check.py tests/integration/test_health.py
```

Финальный отчёт: сделано, вывод, файлы, что осталось для полного WP4 (роутеры/тесты),
отклонения.

