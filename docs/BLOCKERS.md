# BLOCKERS и отклонения от ТЗ

Журнал ограничений окружения и сознательных отклонений. Обновляется по мере
изменения статуса. Каждая запись: что, почему, что сделано, что осталось.

## B-01. HGS собирается не через CMake/MSVC, а MSYS2 UCRT64 g++

- **Статус:** принято (не блокер).
- **Причина:** в окружении нет CMake, Ninja, MSVC и `vswhere`. Есть MSYS2
  UCRT64 `g++ 16.2.0` (`C:\msys64\ucrt64\bin\g++.exe`).
- **Сделано:** статическая сборка (`-static -static-libgcc -static-libstdc++`)
  в `native/hgs/build/hgs.exe`; бинарник запускается без MSYS2 DLL в PATH.
- **Проверка:** `native/hgs/tests/run_tests.py --quick` → ALL TESTS PASSED;
  `uv run pytest -q -m requires_hgs` → все тесты проходят, без skip.
- **Осталось:** при желании добавить CMake-путь для CI; локально он не нужен.

## B-02. PYPI: `files.pythonhosted.org` недоступен

- **Статус:** обход найден.
- **Причина:** прямые загрузки с `files.pythonhosted.org` таймаутят.
- **Сделано:** для установок используется зеркало
  `UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple/`.
- **Осталось:** в CI использовать стандартный index; локально — зеркало.

## B-03. Старый `.venv.stale`

- **Статус:** игнорируется.
- **Причина:** это чужое виртуальное окружение (Python 3.15.2), часть файлов
  заблокирована запущенными процессами `python.exe`.
- **Сделано:** не трогаем; активное окружение — `.venv` (Python 3.12).
- **Осталось:** удалить после завершения чужих процессов.

## B-04. Остатки `backend/`

- **Статус:** временно, до интеграции (T4.7).
- **Причина:** `backend/api/`, `backend/city_map.py`,
  `backend/shiftplan/{pyproject.toml,xlsx_io.py,bench_*.py,make_input.py,...}`
  ещё существуют; корневая упаковка их игнорирует.
- **Сделано:** рабочие пути перенесены в `src/` и `native/`.
- **Осталось:** удалить в T4.7 после того, как новые тесты покроют контракт.

## B-05. Poe-задачи ссылаются на ещё не созданные скрипты

- **Статус:** ожидаемо.
- **Причина:** `build_hgs.py`, `hgs_check.py`, `web_build.py`, `web_check.py`,
  `web_types_check.py`, `openapi_check.py`, `secrets_check.py` появятся в
  следующих workstream'ах.
- **Сделано:** `scripts/check_docs_refs.py` (T0.4) уже есть.
- **Осталось:** реализовать остальные скрипты в соответствующих WP.

## B-06. mypy strict для engines/services отложен

- **Статус:** сознательное отклонение от T1.4 (permissive initial config).
- **Причина:** legacy-модули `domain`, `engines`, `services`, `analytics`,
  `simulator`, `plan`, `cli`, `legacy_server` пока не типизированы; включение
  strict сразу даёт сотни ошибок. ТЗ разрешает «initial config is permissive».
- **Сделано:** strict для `shiftplan.core.*` и `shiftplan.api.*` (новый код);
  остальные — `ignore_errors` с планом ratchet.
- **Осталось:** `docs/typing-ratchet.md`, снятие по одному override за PR.
