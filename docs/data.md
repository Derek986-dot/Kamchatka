# data/: карты, сценарии и примеры

`data/` содержит только входные данные и небольшие эталонные примеры. Код не
пишет сюда, кроме явных утилит. Источник истины по лицензиям и происхождению —
`data/README.md`; здесь — практическая карта каталога для разработчика.

## 1. Структура

```text
data/
├── maps/
│   ├── graph_city_data.js     городской граф (Git LFS), window.GRAPH_DATA={...}
│   ├── signals_osm.js         светофоры OSM, window.OSM_SIGNALS_DATA=[...]
│   └── signals_ksodd.js       адресный перечень КСОДД, window.KSODD_SIGNALS=[...]
├── examples/
│   ├── input.json             синтетический вход планировщика
│   ├── demo_input.xlsx        тот же вход в Excel
│   ├── city_map_scenario_smoke.json  сценарий city-адаптера
│   ├── gps_minimal.csv        минимальный GPS
│   ├── trackers_minimal.csv   привязка трекер → машина
│   └── snapshot_minimal.json  пример снимка плана
└── contractors.json           справочник подрядчиков
```

## 2. Городская карта

`maps/graph_city_data.js` — JS-обёртка с JSON внутри; JS не исполняется, префикс
срезается и остаток разбирается как JSON. Канонический разбор —
`src/shiftplan/domain/city_graph.py`; `src/shiftplan/domain/city_map.py` —
адаптер сценария в `input.json`.

Ключевые параметры (`meta`):

| Параметр | Значение |
|---|---|
| `crs` | `WGS84` |
| `bbox` | `[158.4530159, 52.8895223, 158.8332213, 53.1771271]` |
| `scope` | дороги Петропавловска-Камчатского, крупнейшая связная компонента |
| объём | 39 023 узла / ~81 508 направленных дуг, ~50 МБ |

Валидатор графа требует уникальные id, WGS84-координаты, существующие `u/v`,
положительный `length_m`, корректные `lanes`/`width_m` при наличии, корректный
`oneway` и минимум две точки в `geometry`.

## 3. Git LFS

`graph_city_data.js` хранится в Git LFS. Для работы с картой:

```bat
git lfs install
git lfs pull
```

Если LFS недоступен, есть fallback (нужна авторизация в приватном источнике
через `gh auth login` или `GH_TOKEN`):

```bat
python scripts/fetch_city_map.py --dest data\maps\graph_city_data.js
```

Без данных карты city-сценарий не запускается; остальные примеры работают.

## 4. Лицензии и происхождение

| Файл | Источник | Лицензия |
|---|---|---|
| `maps/graph_city_data.js` | OSM-выгрузка | ODbL 1.0, © OpenStreetMap contributors |
| `maps/signals_osm.js` | OSM | ODbL 1.0, © OpenStreetMap contributors |
| `maps/signals_ksodd.js` | КСОДД (внутренний документ) | по согласованию, координат нет |

При публикации производных карты нужна атрибуция «© OpenStreetMap
contributors». Полная таблица владельцев и порядка обновления — в
`data/README.md`.

## 5. Примеры

- `examples/input.json` — синтетический вход; схема описана в
  [`contract.md`](contract.md).
- `examples/demo_input.xlsx` — тот же вход в Excel. Excel **не сохраняет**
  `calibration_profile` и `geometry` рёбер (F-07/F-09), поэтому для полного
  набора полей используйте JSON.
- `examples/city_map_scenario_smoke.json` — сценарий city-адаптера; обязателен
  `required` (`edges` или `bbox`), «весь город» автоматически не берётся.
- `examples/gps_minimal.csv`, `examples/trackers_minimal.csv` — форматы GPS,
  см. [`gps-csv.md`](gps-csv.md).
- `examples/snapshot_minimal.json` — пример store-снимка.

## 6. Что не коммитить

Производные результаты (`out/`, `plan.json`, экспорт `.xlsx`, SQLite аналитики,
`imported.json`, большие выгрузки) в репозиторий не попадают. `data/` — вход,
а не выход. Артефакты сборки HGS лежат в `native/hgs/build/` и также не
коммитятся.

## 7. Как добавлять данные

1. Новая карта — файл в `data/maps/` (`.json` или `.js` с `window.GRAPH_DATA=`).
2. Новый сценарий — `data/examples/*.json`; `required` обязателен.
3. Новый вход планировщика — по [`contract.md`](contract.md); проще взять
   `input.json` за образец.
4. GPS — CSV по [`gps-csv.md`](gps-csv.md); справочник трекеров отдельным CSV.
5. Обновить `data/README.md`, если меняется происхождение/лицензия или схема.
