# Kamchatka / Снегоплан

Планирование смены снегоуборки: городской граф и сценарий → план колонны,
GPS → факт против плана, причины оператора → веса рёбер → следующий план.

## Быстрый старт (Windows)

```bat
uv sync --all-extras
uv run poe hgs-build     :: собрать C++ HGS (можно пропустить: есть swgi)
uv run poe web-build     :: собрать SPA в web/dist
uv run poe run           :: API + SPA на http://127.0.0.1:8080/
```

Проверки перед PR:

```bat
uv run poe verify        :: lint, типы, тесты, покрытие, deadcode, openapi, docs, secrets, web
uv run poe verify-full   :: verify + браузерный e2e (нужен Edge/Chrome)
```

## Структура

```text
src/shiftplan/    Python-пакет (domain, engines, services, analytics, simulator, core, api)
native/hgs/       C++17-ядро HGS (сборка: docs/algorithms/hgs.md)
web/              React + TypeScript + Vite SPA (единственный фронтенд)
data/             карты (Git LFS), примеры, сценарии (docs/data.md)
tests/            pytest (unit/integration/golden) и e2e
scripts/          сборка HGS, гейты (docs-check, openapi, secrets), генераторы
docs/             архитектура, API, контракты, runbook, алгоритмы, ADR
```

Подробная карта и границы слоёв — [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
Оглавление документации — [`docs/README.md`](docs/README.md).

## Движки

| Движок | Когда | Детерминизм |
|---|---|---|
| `swgi` | быстрый детерминированный план (работает без сборки) | да |
| `hgs` | качественный план, C++17, нужен собранный бинарник | по `seed` + `time_limit_s` |

Движок выбирается явно (`--engine`, поле `engine` в `POST /api/plan`). Без
бинарника `engine=hgs` возвращает `422`, молчаливого отката на `swgi` нет.

## Аналитика: причины → веса рёбер

Оператор отмечает отклонения с причинами (`wrong_street`, `traffic`,
`closure`, `snow`, `equipment_fault`, …). `POST /api/analytics/policy/preview` показывает «до/после»
весов рёбер и объяснение; утверждённая политика (`status=approved`)
применяется к следующему `/api/plans/build`/`/api/plan`. Воспроизводимый
пример «самосвал поехал по другой дороге» — `data/examples/analytics_truck_detour.json`.
Подробности — [`docs/API.md`](docs/API.md) и
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Документация

- [`docs/runbook.md`](docs/runbook.md) — запуск, `poe`-задачи, HGS, SPA, e2e, диагностика.
- [`docs/API.md`](docs/API.md) — HTTP-контракт; [`docs/contract.md`](docs/contract.md) — форматы файлов.
- [`docs/data.md`](docs/data.md) — карты, примеры, LFS, лицензии.
- [`docs/algorithms/`](docs/algorithms/) — HGS, SWGI, погрузка, калибровка.
- [`docs/adr/`](docs/adr/) — архитектурные решения.
- [`docs/product/`](docs/product/) — бэклог, roadmap, процесс.
