# docs/ — документация

| Файл | Назначение |
|---|---|
| `runbook.md` | локальный запуск, `poe`-задачи, HGS, SPA, e2e, диагностика |
| `contract.md` | контракты файлов: `input.json`, `plan.json`, снимок плана |
| `API.md` | HTTP-контракт (FastAPI, `src/shiftplan/api/`) |
| `gps-csv.md` | формат GPS CSV, справочник трекеров, импорт в SQLite |
| `data.md` | карты, сценарии и примеры в `data/`, LFS, происхождение данных |
| `algorithms/hgs.md` | C++ HGS: адаптер, инстанс, валидация, сборка |
| `algorithms/swgi.md` | детерминированная эвристика SWGI |
| `algorithms/loading.md` | валы, погрузка и вывоз самосвалами |
| `algorithms/calibration.md` | калибровка времени работ и политика рёбер |
| `typing-ratchet.md` | план поэтапного ужесточения mypy/ruff, фактические `ignore_errors` |
| `coverage.md` | базовая линия покрытия тестами, политика `fail_under`, цель для engines/services/api |
| `release-checklist.md` | точные команды DoD для релиза и бамп версии 0.2.0 |
| `PRODUCT.md` | продукт и кейс: проблема, роли, сценарии, критерии готовности, демо |
| `ARCHITECTURE.md` | компоненты, потоки, границы, решения, техдолг |
| `WEB_DESIGN.md` | дизайн SPA: стек, экраны, контракты, API, этапы W1…W5 |
| `RELEASE.md` | версия, чеклист релиза, заметки к версиям |
| `PROJECT_ANALYSIS.md` | исторический аудит, дефекты F-01…F-23, backlog T-01…T-20 |
| `AUDIT_2026-11-24.md` | аудит 2026-11-24: что исправлено, порядок мержа, ручная приёмка |
| `BLOCKERS.md` | ограничения окружения и сознательные отклонения от ТЗ |
| `legacy/` | старые README/START_HERE/CONTRACT/CITY_MAP/ANALYTICS/WORKLOG |
| `product/` | командный бэклог по предметам Карта/Алгоритм/Сайт, roadmap, метки, CSV |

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

- `product/README.md` — правила работы, роли, DoR/DoD, GitLab/GitHub;
- `product/BACKLOG.md` — мастер-доска `MAP-xx` / `ALG-xx` / `WEB-xx`;
- `product/ROADMAP.md` — этапы M0…M7 и критерий «момент продукта»;
- `product/labels.md` — метки и milestones; `product/issues.csv` — импорт в GitLab.

## Контракты папок

- `data/README.md` — карты, сценарии, примеры, GPS, snapshot;
- `../src/shiftplan/analytics/GPS_CSV.md` — исходное описание GPS-формата;
- `../web/README.md` — SPA: запуск, сборка, текущее состояние;
- `../native/hgs/README.md` — сборка и параметры C++-решателя.

Проверка ссылок на файлы в коде, тестах и конфигах — `poe docs-check`
(`scripts/check_docs_refs.py`). При изменении схемы сначала обновляйте
`contract.md` (и `data/README.md` при изменении данных), затем код и тесты.
