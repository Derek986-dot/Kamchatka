# START HERE — Снегоплан/Kamchatka

Объединённый проект: алгоритм планирования смены снегоуборки (Python-конвейер
`shiftplan/` + C++ ядро HGS в `hgs/`), GPS-аналитика смен, статический
веб-интерфейс `web-site/` и городской граф Петропавловска-Камчатского с
просмотрщиком карты (корневые `index.html`, `graph_city_data.js`, `city_map.py`).
Источники и решения слияния — в [INTEGRATION.md](INTEGRATION.md), контракты
данных — в [CONTRACT.md](CONTRACT.md).

## 1. Зависимости

- Python 3.10+ (конвейер — stdlib-only; для Excel и тестов нужны `openpyxl`,
  `pytest`):
  ```bat
  pip install openpyxl pytest
  ```
- Компилятор C++17 для HGS: MinGW g++ или MSVC/clang через cmake
  (см. `hgs/core/README.md`). В крайнем случае CI собирает бинарник за вас
  (артефакт `hgs-<os>` прикладывается к прогону `.github/workflows/ci.yml`).
- Node.js — только для проверок `web-site/` (необязательно).

## 2. Сборка HGS (обязательно для расчёта смены)

```bat
:: Linux / MSYS MinGW
g++ -O2 -std=c++17 -o hgs/core/build/hgs hgs/core/main.cpp hgs/core/instance.cpp hgs/core/hgs.cpp

:: Либо cmake (Windows/Linux)
cmake -S hgs/core -B hgs/core/build -DCMAKE_BUILD_TYPE=Release
cmake --build hgs/core/build --config Release
:: -> hgs/core/build/hgs.exe (Windows) или hgs/core/build/hgs (Linux)
```

Бинарник ищется так: `--hgs PATH` → `SHIFTPLAN_HGS` → PATH →
`hgs/core/build/hgs[.exe]`. Без бинарника расчёт завершается ошибкой
(stub-заглушек нет). Бинарник в репозиторий не коммитится.

## 3. Расчёт смены (CLI)

```bat
cd shiftplan
python -m shiftplan.cli input.json out\plan.json            :: JSON -> план (HGS)
python -m shiftplan.cli demo_input.xlsx out\plan.json       :: Excel -> JSON -> план
```

Выход `plan.json`: таймлайны машин (`vehicles[].timeline`), `road_events`,
`windrows`, `loads`, `leftovers`, `unreachable`, `metrics`
(см. CONTRACT.md §3). Excel ↔ JSON круговой: `python xlsx_io.py export|import`.

## 4. Адаптер городской карты (необязательно)

```bat
cd shiftplan
python -m shiftplan.city_map ..\graph_city_data.js ..\examples\city_map_scenario_smoke.json input_city.json --snow-cm 8 --diag diag.json
python -m shiftplan.cli input_city.json out\plan_city.json
```

Граф города и сценарий (bbox-отбор обслуживаемых дуг) → тот же `input.json`.
Семантика ширин и отбора — CONTRACT.md §8, `CITY_MAP.md`.

## 5. Просмотр

- **Карта города**: открыть корневой `index.html` в браузере (работает с
  `file://`; слои дорог/ширины/полос/уклона/приоритетов/светофоров).
- **Веб-интерфейс планирования**: `cd web-site`, затем открыть `index.html`
  или `python -m http.server 8080` → http://localhost:8080. Загружаете
  `input.json` (карта+техника) и `plan.json` (результат из п. 3) — интерфейс
  сам не считает план и сам не вызывает CLI; это статический просмотрщик.

## 6. Проверки

```bat
cd shiftplan && python -m pytest tests -q          :: 90 проверок (89 + 1 пропуск)
python hgs/tests/run_tests.py --hgs hgs/core/build/hgs.exe --quick
cd web-site && node test/smoke.js && node test/dom-smoke.js && node test/dom-static.js
```

## Ограничения (честно)

- Один погрузчик; самосвалы в карусели до своего `shift_end_s` (рейс
  должен завершиться до конца смены машины).
- Светофоры — средняя задержка при въезде в узел (без фаз/направлений).
- Пробки, обгон и эшелонирование на магистралях не моделируются.
- `web-site` не связан с CLI автоматически: план готовится через
  `shiftplan.cli`, затем подгружается в интерфейс файлами.
- Городской граф большой (~39k узлов): адаптер smoke-проверен на bbox-отборе;
  обслуживание всего города целиком требует отдельной постановки задачи.
