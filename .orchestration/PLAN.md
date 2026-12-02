# Snegoplan remediation — orchestration plan

> Источник: `ТЗ Snegoplan — привести проект в порядок.docx`, извлечённый текст —
> `.orchestration/TZ.txt`. Исходный аудит — `PROJECT_REVIEW.md`.
> Этот файл — рабочая карта оркестратора. Агенты-кодеры его читают, но **не редактируют**.

## 0. Аудит среды (Appendix D)

Выполнено 2026-12-02, машина `C:\Users\Kaban4ick\projects\Kamchatka`.

| Проверка | Результат |
|---|---|
| `git status --short` | 34 удалённых `*.md`, изменены `README.md` и `backend/shiftplan/tests/test_version.py` |
| `uv --version` | 0.13.10 |
| `python --version` | 3.15.2 (не 3.12; `.venv` чужой/устаревший) |
| `node --version` / `npm --version` | v26.13.1 / 11.20.0 |
| `cmake` / `ninja` / `cl` / `vswhere` | **отсутствуют** |
| MSYS2 | `C:\msys64`, **UCRT64 g++ 16.2.0 присутствует** |
| Сеть | PyPI и npm registry доступны |
| Baseline pytest | 178 collected, 2 errors (`test_edge_cases.py`, `test_excel_roundtrip.py`) — совпадает с ТЗ |
| HGS | **собирается** через UCRT64 g++ (без CMake), harness `--quick` — PASS |

### Отклонения от ТЗ, зафиксированные заранее

* **T2.2 (сборка HGS).** CMake/Ninja/MSVC на машине нет. Вместо `cmake -G Ninja`
  используем прямой вызов `g++` из MSYS2 UCRT64 со статической линковкой
  (`-static -static-libgcc -static-libstdc++`). Бинарник получается
  самодостаточным (не требует `ucrt64\bin` в `PATH`). Это тот же C++17-код, что
  собирает CI. Отклонение записать в `docs/adr/0005-hgs-toolchain.md` и
  `docs/BLOCKERS.md` (как «принятая альтернатива», не как блокер).
* **Python.** Используем `uv python install 3.12` + `.python-version = 3.12`;
  `requires-python = ">=3.10"` сохраняем.
* **Параллельная работа.** Один WP = одна ветка = один worktree
  (`.worktrees/<stream>`). Ветки не пушатся и не мержатся в `main` без ревью.

### Owner decisions (раздел 3 ТЗ) — приняты дефолты

| Вопрос | Решение по умолчанию |
|---|---|
| Лицензия | файл `LICENSE` не добавляем; в README — «all rights reserved» |
| Был ли когда-либо закоммичен ключ Polza (WEB-07) | прогоняем gitleaks по истории; при находке — **STOP** и доклад человеку |
| Сервер когда-нибудь в LAN | нет, только localhost (D3) |
| Obsidian-копия доков | остаётся приватным зеркалом; источник истины — `docs/` в репозитории (D10) |

## 1. Стратегия

ТЗ линейно (WP0 → WP8) из-за общего layout-коммита. Мы делаем **serial foundation**,
а затем распараллеливаем независимые по файлам потоки. Ключевое правило:
**пересечение write-scope запрещено**; общие файлы (`pyproject.toml`, `.github/`,
`README.md`, `data/`) принадлежат оркестратору.

```mermaid
flowchart TD
    F[Foundation: WP0 + WP1<br/>layout, pyproject, poe, gates] --> S2[WP3 domain correctness]
    F --> S1[WP2 HGS]
    F --> S3[WP4 FastAPI + WP5 security]
    F --> S4[WP6 React SPA]
    F --> S5[WP7 + WP8 docs/ops]
    S2 --> I[Integration branch]
    S1 --> I
    S3 --> I
    S4 --> I
    S5 --> I
    I --> Q[Final QA: poe check / hgs-check / pytest / web-check / openapi / docs / secrets / e2e]
```

### Почему именно так

* WP2 (HGS) не зависит от WP3/WP4: `native/hgs`, `engines/hgs_cpp.py`, `domain/quality.py`.
* WP3 (multi-loader, snapshot) правит `domain/` и `services/demo.py`, не трогая API.
* WP4 (FastAPI) пишет только `api/`, `core/config.py`, `cli.py`, `services/{planning,graph_store,tiles,contractors}.py`.
* WP6 (SPA) — только `web/` и `tests/e2e/`.
* WP7/WP8 — только `docs/`, корневые md, CI/pre-commit, `scripts/check_docs_refs.py`.
* Пересечения сведены к минимуму; оставшиеся конфликты решает оркестратор при мерже.

## 2. Foundation (serial, делает оркестратор)

Ветка `remediation/foundation`, worktree — основной каталог.

* **WP0**
  * восстановить удалённые `*.md` (кроме изменённых `README.md`/`test_version.py`),
  * вычистить `.venv`, добавить `.worktrees/`, `native/hgs/build/` в `.gitignore`,
  * единый корневой `pyproject.toml` + `uv.lock`, зависимости T0.3,
  * `scripts/check_docs_refs.py` + `poe docs-check`,
  * ADR scaffold (`docs/adr/`).
* **WP1**
  * T1.1 `git mv` в `src/shiftplan`, `tests/unit`, `tests/integration`, `native/hgs`,
  * T1.2 разбиение на `domain/`, `engines/`, `services/`, `core/` (механически, импорты),
  * T1.3 poe-задачи, T1.4 ruff/mypy/pytest, T1.5 Excel-тесты, T1.6 версия из metadata.
* **Definition of done foundation:** `uv sync --all-extras` проходит; `uv run pytest -q -m "not requires_hgs"` — 0 errors/failures; `uv run poe lint` и `typecheck` зелёные (permissive-конфиг).
* Затем ветки-потоки создаются **от foundation**, каждая в своём worktree.

## 3. Потоки

| # | Ветка / worktree | Задачи ТЗ | Что пишет | Агент |
|---|---|---|---|---|
| S1 | `wp2-hgs` / `.worktrees/wp2-hgs` | T2.1–T2.12, Appendix A | `native/hgs/**`, `engines/hgs_cpp.py`, `domain/quality.py`, `scripts/build_hgs.*`, `scripts/bench_engines.py`, `services/hgs_district.py`, `tests/contract/test_hgs_*`, `tests/unit/test_objective*`, `tests/integration/test_hgs_district.py`, `tests/golden/bench/**`, `docs/algorithms/hgs*.md` | Qwen |
| S2 | `wp3-domain` / `.worktrees/wp3-domain` | T3.1, T3.5, T3.6 | `domain/loading.py`, `plan.py`, `domain/snapshot.py`, `services/demo.py`, `scripts/make_demo_routes.py`, `tests/unit/test_multi_loader.py`, `tests/unit/test_snapshot_atomic.py`, `tests/unit/test_demo_artifacts.py` | Qwen |
| S3 | `wp4-api` / `.worktrees/wp4-api` | T4.1–T4.8, T5.2, T5.5–T5.7, T3.2–T3.4, section 4.3 | `api/**`, `core/config.py`, `cli.py`, `services/planning.py`, `services/graph_store.py`, `services/tiles.py`, `services/contractors.py`, `tests/integration/test_server_*`, `tests/contract/test_plan_schema.py`, `tests/integration/test_security.py`, `tests/integration/test_concurrency.py`, `docs/openapi.json` | Qwen |
| S4 | `wp6-web` / `.worktrees/wp6-web` | T6.1–T6.7 | `web/**`, `tests/e2e/browser_scenarios.cjs`, `docs/legacy-parity.md` | Qwen |
| S5 | `wp8-ops` / `.worktrees/wp8-ops` | T0.4, T7.1–T7.6, T8.1–T8.5 | `docs/**` (кроме `docs/algorithms/hgs*`), `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.gitleaks.toml`, `scripts/check_docs_refs.py`, `tests/unit/test_timeutil_z.py`, `docs/typing-ratchet.md` | Qwen |

### Общие файлы (только оркестратор)

`pyproject.toml`, `uv.lock`, `.gitignore`, `.gitattributes`, `PROJECT_REVIEW.md`,
`data/**`, `src/shiftplan/__init__.py`, `src/shiftplan/console.py`.
Если агенту нужна зависимость или poe-задача — он **пишет об этом в отчёте**, не редактируя файл.

### Зависимости между потоками

* S4 генерирует типы из `docs/openapi.json` (S3). До готовности S3 — ручные типы + пометка,
  после мержа S3 — регенерация.
* S5 пишет документацию на целевую структуру; `docs-check` может падать до мержа S1/S3 —
  это ожидаемо, в отчёте перечислить offenders.
* S2 импортирует `services/hgs_district.py` (S1), но не редактирует его; до мержа S1 —
  локальная заглушка/TODO, после мержа — проверка.

## 4. Протокол агента-кодера (Qwen)

1. Работать **только** в своём worktree; не переключать ветки основного дерева.
2. Прочитать `.orchestration/TZ.txt` (свой раздел) и `.orchestration/prompts/<stream>.md`.
3. Одна задача = один коммит, стиль `type(scope): message` (язык истории — русский/английский,
   как в репозитории). Не пушить, не трогать `main`.
4. После каждой задачи — выполнить Verify-команду и **приложить вывод** в отчёт.
5. Не выдумывать пути/имена: сначала `grep`/чтение кода. Неизвестное — `UNKNOWN` + запись
   в `docs/BLOCKERS.md` (создаёт оркестратор) или в отчёт.
6. Запрещено: менять `data/**`, коммитить секреты, оставлять `print`/закомментированный код,
   менять поведение в «move»-коммитах, добавлять зависимости без обоснования.
7. Если задача заблокирована > 30 минут — зафиксировать и перейти к следующей независимой.
8. Финальный отчёт: что сделано, какие команды запускались и их результат, что осталось,
   отклонения от ТЗ, список файлов.

## 5. Приёмка (QA)

Оркестратор на каждой ветке:

* `git diff --stat` + ревью каждого изменённого файла (нет ли логики в move-коммитах,
  нет ли `print`, секретов, правок `data/`);
* `PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m pytest -q` (для Python-потоков);
* профильные проверки: `hgs-check`, `web-check`, `docs-check`, `openapi-check`;
* интеграционный мерж в `remediation/integration` в порядке S2 → S1 → S3 → S4 → S5;
* финальный прогон всех команд DoD (раздел 1 ТЗ) на интегрированной ветке.

Полный чек-лист — `.orchestration/QA.md`.

## 6. Риски и меры

| Риск | Мера |
|---|---|
| Qwen 9B не тянет объём WP2/WP4 | жёсткий write-scope, маленькие задачи, обязательный Verify; критичные места оркестратор доводит сам |
| Конфликты мержа | непересекающиеся файлы; общие файлы у оркестратора; порядок мержа фиксирован |
| HGS-гейт G2/G3 не достигается | T2.10 tuning ladder, иначе T2.11 → Python LNS (Appendix B), HGS `available:false` |
| Долгий `npm ci` / `uv sync` | сеть проверена; кэш uv/npm общий |
| Windows-пути/кириллица | `pathlib`, `encoding="utf-8"`, статическая линковка HGS, ASCII temp для file-mode |
| Сломанный `main` | все работы в ветках/worktrees, `main` не трогаем |

## 7. Статус (обновляет оркестратор)

| Этап | Статус |
|---|---|
| Аудит среды | done |
| Foundation | in progress |
| S1 HGS | pending |
| S2 domain | pending |
| S3 API | pending |
| S4 web | pending |
| S5 docs/ops | pending |
| Integration + QA | pending |
