# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-03

### Removed

- Движок SWGI: `domain.plows.plan_plows`, `services/demo.py`,
  `scripts/make_demo_routes.py`, дефолт/выбор движка в health, CLI, API и SPA.
  HGS — единственный движок планирования; молчаливого отката больше нет.
- Задача `poe demo-regen`: демо-артефакты `data/examples/demo_*_city.json`
  остаются статическими закоммиченными фикстурами для `/api/plans/demo`
  и `/api/analytics/demo`.
- Документация `docs/algorithms/swgi.md` и тестовый greedy-планировщик
  в продакшен-коде (перенесён в `tests/support/greedy_planner.py`).

## [0.2.0] - 2026-12-02

### Added

- Поддержка нескольких погрузчиков: пул погрузчиков с общим парком самосвалов
  (`_simulate_loading_multi`), детерминированный выбор события
  `(start, loader_id, windrow_id, truck_id)`.
- One-command сборка HGS (`uv run poe hgs-build`) с поиском компилятора
  MSVC → MSYS2 UCRT64 `g++` → `g++`; на Windows статическая линковка
  `libgcc`/`libstdc++` и `BUILD_INFO.json` рядом с бинарником.
- CLI-команда `serve` (`python -m shiftplan.cli serve`) для локального HTTP API.
- Скрипты сборки и проверки SPA: `web-build`, `web-check`, `web-types-check`.
- Документация: runbook, контракты `input.json`/`plan.json`, описание HTTP API,
  GPS CSV, `data/`, алгоритмы SWGI/HGS/погрузки/калибровки и ADR 0001–0005.
- `.pre-commit-config.yaml`: `ruff`, `ruff-format`, `gitleaks`,
  `check-added-large-files --maxkb=1500`, `end-of-file-fixer`,
  `trailing-whitespace`, `check-merge-conflict`.

### Changed

- Единая раскладка: Python-пакет в `src/shiftplan/`, C++ в `native/hgs/`,
  вспомогательные скрипты в `scripts/`, SPA в `web/`.
- CI переведён на задачи `uv run poe <task>` (`check`, `hgs-build`, `hgs-check`,
  `test-all`, `web-check`, `openapi-check`, `docs-check`, `secrets-check`,
  `e2e`) с матрицей Python 3.10 и 3.12.
- Поиск бинарника HGS: явный путь → `SHIFTPLAN_HGS` → `SNEGOPLAN_HGS_BIN` →
  `PATH` → `native/hgs/build/`.

### Fixed

- При нескольких погрузчиках планировался только первый; теперь все погрузчики
  участвуют в общем пуле (refs: `fd888c7`).
- Снимки состояния пишутся атомарно с `fsync`, чтобы не терять последнюю
  версию при аварии (refs: `9927412`).
- Локальная сборка HGS без CMake/MSVC: используется MSYS2 UCRT64 `g++`.
