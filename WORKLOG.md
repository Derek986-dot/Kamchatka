# WORKLOG

## 23.11.2026 — интеграция полного проекта (ветка integration/full-project-20261123)

- Слиты 4 ветки (`main` 17709c0 как родство, аналитика 14ef9fe как основа,
  web-site be46755, road-graph 3a5376b) + локальный адаптер city_map из
  `.kamchatka-algorithm`. Подробности и конфликты — в `INTEGRATION.md`.
- Раздел адаптера карты в CONTRACT.md — §8 (не §7): §7 занят снапшотами.
- Тесты: shiftplan 89 passed + 1 skipped (пропуск исчезает после
  `python -m shiftplan.cli input.json out/plan.json`); HGS harness quick — all
  passed; CLI JSON/Excel сходятся по метрикам.
- Проверка веба: `node test/smoke.js`, `node test/dom-smoke.js`,
  `node test/dom-static.js` в `web-site/` — ок.
- Бинарник HGS не закоммичен (игнор); собрать: см. START_HERE.md §2, CI
  собирает сам.

## Что дальше (идеи, не обязательства)

- Пересчёт зон/приоритетов по свежему слиянию OSM + КСОДД.
- Связка web-site с CLI (сейчас — ручная загрузка plan.json).
- Шаги конвейера 3–5 (валы → погрузчики с окнами → самосвалы) по AGENTS.md.
