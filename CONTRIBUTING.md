# Как контрибьютить в Снегоплан

Задачи — в issues (`MAP-xx` / `ALG-xx` / `WEB-xx`), работа — в отдельной ветке,
слияние — через pull request с зелёным CI. Правила продукта, роли и DoR/DoD —
[`docs/product/BACKLOG.md`](docs/product/BACKLOG.md); что за продукт и сценарии —
[`docs/PRODUCT.md`](docs/PRODUCT.md). Индекс документации —
[`docs/README.md`](docs/README.md).

## 1. Структура репозитория

| Путь | Содержимое |
|---|---|
| `src/shiftplan/` | Python-пакет: `domain/`, `engines/`, `analytics/`, `services/`, `simulator/`, `core/`, `cli.py` |
| `native/hgs/` | C++17 ядро HGS и его README |
| `scripts/` | сборка HGS, проверки web/docs/secrets, bench, генераторы |
| `web/` | React + Vite SPA (единственный фронтенд) |
| `data/` | карты, примеры, сценарии, GPS (см. `docs/data.md`) |
| `tests/` | pytest и e2e-сценарии |
| `docs/` | контракты, runbook, алгоритмы, ADR |

## 2. Ветки

| Ветка | Смысл | Кто пушит |
|---|---|---|
| `main` | релизное состояние; тэги версий | через PR |
| `feat/<ID>-<slug>` | новая функциональность, напр. `feat/WEB-15-operator-dashboard` | автор задачи |
| `fix/<ID>-<slug>` | исправление дефекта, напр. `fix/MAP-05-polyline` | автор задачи |
| `docs/<ID>-<slug>` | документация | автор задачи |

Правила:

- одна задача = одна ветка = один PR;
- ветку создаём от актуального `main`;
- `main` не пушим напрямую и не переписываем историю;
- перед PR подтягиваем базу: `git fetch origin && git rebase origin/main`.

CI (`.github/workflows/ci.yml`) запускается на `main`, `feature/**`, `feat/**`,
`fix/**`, `chore/**`, `docs/**`, `integration/**` и на всех PR, на Python 3.10 и
3.12.

## 3. Коммиты

Conventional Commits, английский тип, русское или английское описание:

```text
<type>(<scope>): <короткое описание>

<тело: что и зачем, при необходимости>
Refs: #12
```

`type`: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `perf`.

`scope` — по папке/треку: `algorithm`, `map`, `web`, `api`, `analytics`,
`hgs`, `docs`.

Требования:

- в сообщении или теле — ссылка на issue (`Refs: #<N>` или `(<ID>)`);
- не смешивать в одном коммите несвязанные изменения;
- не коммитить секреты, `out/`, `*.egg-info`, `__pycache__`, `node_modules`,
  `web/dist`.

## 4. Установка и ежедневный цикл

```bat
uv sync --all-extras
uv run poe hooks
```

`poe hooks` ставит pre-commit: `ruff` + `ruff-format`, `gitleaks`, а также
`check-added-large-files --maxkb=1500`, `end-of-file-fixer`,
`trailing-whitespace`, `check-merge-conflict`.

Проверки из корня репозитория:

```bat
uv run poe check          :: ruff + mypy + тесты без requires_hgs
uv run poe test-all       :: полный pytest
uv run poe hgs-build      :: собрать native/hgs/build/hgs[.exe]
uv run poe hgs-check      :: smoke + тесты requires_hgs
uv run poe web-check      :: tsc + unit + production build SPA
uv run poe docs-check     :: висячие ссылки на файлы
uv run poe secrets-check  :: проверка секретов
```

`openapi-check`, `docs-check`, `secrets-check`, `web-check` и `web-types-check`
реализованы в `scripts/` и входят в `poe verify`.

Без собранного HGS тесты с маркером `requires_hgs` пропускаются, а не падают.
CLI/API при `engine=hgs` без бинарника возвращают понятную ошибку; молчаливого
отката нет — HGS единственный движок планирования.

E2E требует запущенных API (`127.0.0.1:8080`) и Vite (`127.0.0.1:5173`):

```bat
uv run poe e2e
```

Подробности — [`docs/runbook.md`](docs/runbook.md).

## 5. Перед PR (DoR/DoD кратко)

- [ ] задача имеет acceptance-критерии и не заблокирована;
- [ ] код собирается/запускается локально;
- [ ] пройдены `check` и релевантные задачи (`test-all`, `hgs-check`, `web-check`);
- [ ] документация/контракт обновлены, если менялись форматы:
      [`docs/contract.md`](docs/contract.md), [`docs/API.md`](docs/API.md),
      [`docs/data.md`](docs/data.md), [`docs/gps-csv.md`](docs/gps-csv.md);
- [ ] при изменении поведения алгоритма обновлён соответствующий файл в
      [`docs/algorithms/`](docs/algorithms/);
- [ ] в PR есть «как проверить» и ссылка на issue;
- [ ] нет секретов и больших производных файлов.

## 6. Стиль кода

- Python 3.10+, `from __future__ import annotations` в новых модулях, типы в
  новых публичных функциях; strict включён для `core.*`/`api.*`, остальные — в
  ratchet (mypy overrides в `pyproject.toml`).
- Формат и линт — `ruff` (`line-length = 100`), импорты сортирует `ruff`.
- C++ — C++17, без внешних зависимостей кроме `json.hpp`.
- TypeScript — strict; SPA не считает маршруты и не читает файловые пути, только
  `/api/*` (см. [`docs/API.md`](docs/API.md)).
- Не менять формат `input.json` / `plan.json` / snapshot без обновления
  контракта и тестов.

## 7. Как добавить движок

1. Модуль в `src/shiftplan/engines/` с функцией вида
   `plan_plows_<engine>(problem, routers, tasks, unreachable, ...)`.
2. Декодирование результата должно независимо проверять задачи, габариты,
   достижимость и времена, а не доверять внешнему решателю.
3. Выбор движка — явный: `--engine` в CLI, поле `engine` в `POST /api/plan`.
   Ошибка «движок недоступен» лучше молчаливого отката.
4. Тесты: детерминизма, недоступного бинарника и валидации некорректного
   ответа. Дорогие тесты помечайте `@pytest.mark.requires_hgs` или `slow`.
5. Документация — `docs/algorithms/<engine>.md` и обновление
   [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) при смене потока.

## 8. Секреты

- Ключ Polza хранится только в env-переменной `POLZA_API_KEY`; в конфиге —
  `{env:POLZA_API_KEY}`.
- `.env`, `*.pem`, `*.key` — в `.gitignore`; не добавлять в коммиты.
- `gitleaks` запускается в pre-commit и в `poe secrets-check`.
- Если секрет попал в историю — отозвать ключ, а не «замазывать» коммит.

## 9. Вопросы

Открывайте issue с метками `track::*`, `prio::*`, `type::*` (таксономия —
[`docs/product/BACKLOG.md`](docs/product/BACKLOG.md#таксономия-меток)) или спрашивайте в PR.
