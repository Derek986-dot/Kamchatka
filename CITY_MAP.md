# city_map.py — адаптер карты во входной JSON планировщика смены

Автономный конвертер данных: граф города из этого репозитория
(`graph_city_data.js`, обёртка `window.GRAPH_DATA={...};`, либо чистый JSON с
теми же `nodes`/`edges`) плюс сценарий смены (техника, полигон, точки,
светофоры, снег, отбор обслуживаемых рёбер) -> один входной JSON по контракту
`CONTRACT.md` §1 (`meta`/`nodes`/`edges`/`traffic_lights`/`load_points`/
`dump`/`vehicles`).

Зависимостей нет: только стандартная библиотека Python 3. JS не исполняется —
обёртка `window.GRAPH_DATA=` срезается текстово, дальше обычный `json.loads`.

## Запуск

```
python city_map.py graph_city_data.js examples/city_map_scenario_smoke.json out.json --diag out.diag.json
```

Аргументы:

- `graph` — `graph_city_data.js` (обёртка `window.GRAPH_DATA=...;`) или чистый JSON графа;
- `scenario` — JSON сценария: `meta` (`priority_weights` обязательны,
  `snow_cm` — если не задан `--snow-cm`), `vehicles` (`plows`/`loaders`/
  `trucks`), `dump`, опц. `load_points`/`traffic_lights`, `required`
  (`{"edges": [id, ...]}` или `{"bbox": [minlon,minlat,maxlon,maxlat]}` —
  весь город автоматически не обслуживается);
- `--snow-cm N` — высота снега, см (перекрывает `meta.snow_cm`);
- `--bbox ...` / `--edges-file FILE` — отбор required вместо секции сценария;
- `--diag PATH` — JSON-диагностика адаптации.

Узловые ссылки сценария — id узлов графа (строки или числа). Семантика ширин
направлений, отбора required и общих полос — в docstring `city_map.py` и в
`CONTRACT.md` §8.

Пример сценария: `examples/city_map_scenario_smoke.json` (микрозона в центре,
bbox-отбор, 2 плуга / 1 погрузчик / 2 самосвала, снег 8 см).
