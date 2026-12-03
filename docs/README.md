# docs/ — документация

| Файл | Назначение |
|---|---|
| `runbook.md` | локальный запуск, `poe`-задачи, HGS, SPA, e2e, тесты, диагностика, ограничения |
| `contract.md` | контракты файлов: `input.json`, `plan.json`, snapshot, city |
| `API.md` | HTTP-контракт (FastAPI, `src/shiftplan/api/`) |
| `gps-csv.md` | формат GPS CSV, справочник трекеров, импорт в SQLite |
| `data.md` | карты, сценарии и примеры в `data/`, LFS, происхождение и лицензии |
| `ARCHITECTURE.md` | компоненты, потоки, границы, решения, техдолг |
| `PRODUCT.md` | продукт и кейс: проблема, роли, сценарии, критерии готовности |
| `openapi.json` | генерируемый контракт (`poe openapi-check`) |
| `algorithms/hgs.md` | C++ HGS: адаптер, инстанс, валидация, сборка, алгоритм, бенчмарки |
| `algorithms/swgi.md` | детерминированная эвристика SWGI |
| `algorithms/loading.md` | валы, погрузка и вывоз самосвалами |
| `algorithms/calibration.md` | калибровка времени работ и политика рёбер |

## Решения (ADR)

| ADR | Решение |
|---|---|
| [`adr/0000-template.md`](adr/0000-template.md) | шаблон |
| [`adr/0001-multiple-loaders.md`](adr/0001-multiple-loaders.md) | несколько погрузчиков (D1) |
| [`adr/0002-drop-legacy-frontend.md`](adr/0002-drop-legacy-frontend.md) | единственный фронтенд — SPA (D2) |
| [`adr/0003-localhost-deployment.md`](adr/0003-localhost-deployment.md) | развёртывание только на localhost (D3) |
| [`adr/0004-fastapi.md`](adr/0004-fastapi.md) | FastAPI + Pydantic v2 (D4) |
| [`adr/0005-hgs-toolchain.md`](adr/0005-hgs-toolchain.md) | сборка HGS через MSYS2 UCRT64 g++ (D9) |
| [`adr/0006-large-data.md`](adr/0006-large-data.md) | крупные данные: LFS или детерминированная регенерация (F-34) |

## Продуктовые документы

- [`product/BACKLOG.md`](product/BACKLOG.md) — мастер-доска `MAP-xx`/`ALG-xx`/`WEB-xx`, процесс, роли, DoR/DoD, метки;
- [`product/ROADMAP.md`](product/ROADMAP.md) — этапы M0…M7 и критерий «момент продукта»;
- [`product/issues.csv`](product/issues.csv) — импорт задач в GitLab.

Проверка ссылок на файлы в коде, тестах и конфигах — `poe docs-check`
(`scripts/check_docs_refs.py`). При изменении схемы сначала обновляйте
`contract.md` (и `data.md` при изменении данных), затем код и тесты.
