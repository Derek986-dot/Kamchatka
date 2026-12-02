# ADR-0005: Тулчейн сборки HGS — MSYS2 UCRT64 g++ со статической линковкой

- **Статус:** принято
- **Дата:** 2026-12-02
- **Контекст задачи:** WP2, T2.2–T2.9, TZ §2 D9

## Контекст

HGS — C++17-решатель в `native/hgs/`. Это основной движок плугов
(`build_plan(engine="hgs")`), но без собранного бинарника API отвечает 422,
а тесты с маркером `requires_hgs` пропускаются. В рабочем окружении Windows
нет CMake, Ninja, MSVC и `vswhere`; установлен MSYS2 UCRT64 `g++`.
Сборка через CMake/MSVC поэтому недоступна, а CI-сборка не считается
доказательством локальной работоспособности.

## Решение

Собирать HGS скриптом `scripts/build_hgs.py` (`poe hgs-build`) в таком
порядке поиска компилятора:

1. MSVC `cl` в `PATH`, если он есть;
2. MSYS2 UCRT64 `g++` (`C:\msys64\ucrt64\bin\g++.exe`);
3. любой `g++` в `PATH` (Linux/macOS).

На Windows бинарник линкуется статически
(`-static -static-libgcc -static-libstdc++`), чтобы `hgs.exe` запускался без
`ucrt64\bin` в `PATH`. Результат — `native/hgs/build/hgs[.exe]` и
`BUILD_INFO.json` рядом с ним. Проверка — `poe hgs-check`: harness
`native/hgs/tests/run_tests.py --quick` плюс `pytest -m requires_hgs`.

## Последствия

- `poe hgs-build && poe hgs-check` — обязательный локальный гейт; без
  бинарника `engine=hgs` честно возвращает 422, а не подменяется SWGI.
- Обнаружение бинарника: явный путь, `SHIFTPLAN_HGS` / `SNEGOPLAN_HGS_BIN`,
  `PATH`, `native/hgs/build/hgs[.exe]`, `native/hgs/build/Release/hgs.exe`.
- `BUILD_INFO.json` (git sha, source hash, компилятор, флаги, время сборки)
  доступен через `/api/health`; снимок плана хранит `hgs_build_id`
  (`basename:размер:sha256[:12]` содержимого бинарника).
- CMake-путь остаётся необязательным; при появлении MSVC/CMake его можно
  добавить в CI, не меняя контракт адаптера.
- Ограничения решателя (нет makespan в Split, нет SWAP*, не-ANSI пути
  Windows) зафиксированы в `docs/algorithms/hgs.md`.
