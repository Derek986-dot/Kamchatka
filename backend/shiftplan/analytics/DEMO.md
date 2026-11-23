# Сквозное демо аналитики

Локальный прогон связывает синтетический генератор, реальный HGS, импорт GPS,
сопоставление с направленным графом, закрытие протоколов и калибровку.
`truth.json` не используется для обучения: рабочее наблюдение принимается
только при явном `blade_down` в импортированном GPS и после закрытия протокола.

```powershell
$env:PYTHONPATH = 'shiftplan'
python -m analytics.demo `
  --map ../../data/examples/input.json `
  --out .demo-output `
  --days 3 `
  --hgs ../hgs/core/build/hgs.exe `
  --hgs-time-limit 1 `
  --hgs-seed 3
```

Результаты: `synthetic/<date>/` с планом/GPS, `analytics.sqlite` с импортами и
протоколами, `demo_report.json` со сводкой событий, независимыми метриками
до/после и двумя HGS-планами на одном holdout-сценарии. В `common_replay`
оба плана прогоняются через один и тот же граф и `apply_bias`; это независимые
reference-метрики, а `work_seconds` в `before/after` относится к собственным
стоимостям соответствующего планировщика. `plan_baseline.json` и
`plan_calibrated.json` сохраняют оба результата. Для короткого демо
пороги калибровки по умолчанию снижены до одной записи/смены; в эксплуатации
следует использовать `--min-support 30 --min-shifts 3`.

Локальный дашборд для сохранённой базы:

```powershell
python -m shiftplan.analytics.web --db .demo-output/analytics.sqlite
```

Он читает сохранённые анализы через `/shifts` и `/shifts/{id}/analysis`.
