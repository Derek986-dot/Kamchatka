# Release checklist (T8.4 / WEB-12)

Точные команды из Definition of Done, раздел 1 ТЗ. Выполнять из корня
репозитория сверху вниз; релиз не выпускается, пока все пункты не зелёные.
Подробный контекст запуска и диагностики — `runbook.md`, история релиза —
`RELEASE.md`.

## 1. Команды DoD

| # | Критерий | Команда | Ожидаемо |
|---|---|---|---|
| 1 | Чистая установка из свежего clone | `uv sync --all-extras` | установка без ошибок |
| 2 | Python-гейт | `uv run poe check` (ruff + mypy + `pytest -m "not requires_hgs"`) | exit 0 |
| 3 | HGS собирается и проходит свой гейт | `uv run poe hgs-build` затем `uv run poe hgs-check` | exit 0, `BUILD_INFO.json` записан |
| 4 | Полный pytest, включая HGS | `uv run pytest -q` | exit 0, нет skip из-за отсутствия HGS |
| 5 | SPA собирается и тестируется | `uv run poe web-check` (npm ci, tsc, eslint, vitest, vite build) | exit 0 |
| 6 | Приложение поднимается и отдаёт SPA | `uv run poe run`, затем открыть `http://127.0.0.1:8080/` | SPA грузится, нет тихого legacy-fallback |
| 7 | OpenAPI в синхроне | `uv run poe openapi-check` | exit 0 |
| 8 | Нет открытых S1/S2 | раздел 6 чек-листа (`docs/BLOCKERS.md`, фиксы/ADR) | всё закрыто или ADR-исключение |
| 9 | Нет висячих ссылок на удалённые доки | `uv run poe docs-check` | exit 0 |
| 10 | Секреты | `uv run poe secrets-check` | exit 0, чисто |

CI (`.github/workflows/ci.yml`) вызывает те же `uv run poe ...`, но **ничего не
считается готовым, пока команды не прошли локально**. CI-зелёный — бонус.

Дополнительно (финальный DoD, `.orchestration/QA.md` §G):

```sh
uv run poe e2e
# legacy-сервер удалён: эти имена в коде отсутствуют.
git grep -n "legacy_server\|PRODUCT_ENGINE\|PLAN_LOCK\|frontend/" -- src web   # пусто
# `http.server` остаётся только в analytics/web.py (операторский дашборд, B-09).
```

## 2. Подготовка версии 0.2.0

Версия 0.2.0 собирается одной правкой `version`; `pyproject.toml` и
`web/package.json` — общие файлы оркестратора, этот репозиторный документ их
не редактирует.

1. Поднять `[project] version` в `pyproject.toml` до `0.2.0`.
2. `shiftplan.__version__` читает версию из метаданных пакета
   (`importlib.metadata`, T1.6) — отдельная константа не нужна.
3. Синхронность `pyproject.toml` ↔ `web/package.json` ↔ `shiftplan.__version__`
   проверяет `tests/unit/test_version.py` (F-43); расхождение — красный тест.
4. Обновить `CHANGELOG.md` (раздел `0.2.0`, Keep a Changelog).
5. Команды пункта 1 выполнить на версии 0.2.0.
6. Тег и релиз:
   ```sh
   git tag -a v0.2.0 -m "Снегоплан 0.2.0"
   git push origin v0.2.0
   ```

Пометка про бамп: прогон команд DoD на `0.1.0` не доказывает релиз `0.2.0`.
После бампа `uv run poe check` обязан остаться зелёным, иначе версия не
синхронизирована между `pyproject.toml`, `web/package.json` и
`shiftplan.__version__`.
