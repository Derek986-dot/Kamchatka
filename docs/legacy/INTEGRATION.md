# INTEGRATION — слияние проекта (2026-11-23)

Объединение четырёх рабочих веток в одну интеграционную
`integration/full-project-20261123`:

1. `feature/shift-analytics-hgs-calibration` — GPS-аналитика смен, калибровка
   HGS, Python-конвейер `shiftplan/` и ядро HGS (`hgs/core`, C++17).
2. `origin/web-site` (be46755) — статический веб-интерфейс планирования и
   анализа смены (`web-site/`).
3. `origin/road-graph-petropavlovsk` (3a5376b) — городской граф
   Петропавловска-Камчатского, просмотрщик карты, светофоры, адаптер
   `shiftplan/shiftplan/city_map.py`.
4. `origin/main` — базовая документация (README, CONTRACT.md, CITY_MAP.md).

## Локальные исправления при слиянии

- `shiftplan/shiftplan/city_map.py` (новый, перенесён из ветки графа) — адаптер
  «граф города + сценарий → input.json»: ширины направлений, отбор required-дуг,
  общие полосы, светофорные задержки. Проверки в `shiftplan/tests/test_city_map.py`.
- `shiftplan/shiftplan/router.py` — исправления матриц/маршрутов адаптера.
- `shiftplan/shiftplan/hgs_plows.py` — согласование вызова HGS-ядра и
  матриц с реальным бинарником; доработки адаптера + тесты
  (`shiftplan/tests/test_hgs_engine.py`).
- Документы: `CONTRACT.md` (конфликтно разрешён, §7/§8), `README.md`,
  `CITY_MAP.md`, `START_HERE.md` (запуск с нуля).

## Проверки (пройдены при слиянии)

- `pytest shiftplan` — **89 passed, 1 skipped** (пропуск: сценарий, требующий
  ещё не созданный `out/plan.json`).
- HGS quick `hgs/tests/run_tests.py --quick` на реальном бинарнике — **ALL
  TESTS PASSED**.
- JS-синтаксис и `web-site/test/{smoke,dom-static,dom-smoke}.js` — exit 0.
- CLI end-to-end с реальным HGS: `input.json` и Excel → `plan.json` /
  `plan_xlsx.json` (64 вала, 151 рейс), метрики JSON/Excel совпадают.

См. также `START_HERE.md` (быстрый запуск) и `CONTRACT.md` (контракты данных).
