# Kamchatka

Дорожный граф, ограничения поворотов и сценарный слой поверх снимка карты
`data/input/khabarovsk.geojson`. Пакет не имеет runtime-зависимостей: загрузчик
строит неизменяемые узлы и направленные рёбра, граф отвечает за соседей и
допустимые продолжения, а сценарии хранят временные переопределения скорости,
ширины и закрытий поверх базовых значений карты.

Требуется Python ≥ 3.11.

## Установка и тесты

Dev-зависимости (pytest и ruff) устанавливаются из `requirements-dev.txt`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Запуск всех тестов и проверка стиля:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests
```

Тесты работают офлайн: сеть не используется, а `data/input` только читается и
никогда не изменяется. Временные файлы создаются в каталогах pytest `tmp_path`.

## Точный эталон

`solve_exact(graph, scenario, depot, tasks, *, limits=...)` из
`src/kamchatka/exact.py` решает небольшую задачу одной машины точным поиском
Дейкстры по состояниям `(узел, TurnState, маска выполненных заданий)`. Цель
лексикографическая: сначала минимум метров транзита, затем минимум полной
длительности уборки и транзита. Стоимость аддитивна: каждый атомарный переход
квантуется в целые миллиметры (`floor(m * 1000 + 0.5)`) и микросекунды
(`floor(s * 1_000_000 + 0.5)`), затем суммируется.

По умолчанию поиск ограничен 10 заданиями и 100 000 состояниями; превышение
лимита — типизированная ошибка, а не `no_route`. Строгий режим графа
(`strict_restrictions=True`) для неразрешённых ограничений возвращает
`InconclusiveSearchError` и не подтверждает оптимальность.

`verify_solution(...)` независимо переигрывает шаги через граф и проверяет
базу, состав заданий, режимы, накопленные метрики и отсутствие двойного
зачёта. `build_run_document(...)`, `write_run(...)` и `read_run(...)` из
`src/kamchatka/run.py` сериализуют рейс строго по
[`data/runs/README.md`](data/runs/README.md); вычислительная функция сама
ничего не пишет. Постановка и обязательные тесты —
[`docs/Exact benchmark - implementation and tests.md`](docs/Exact%20benchmark%20-%20implementation%20and%20tests.md).

## Локальный HTTP API и браузерный MVP

`src/kamchatka/api.py` даёт минимальный локальный HTTP API на стандартной
библиотеке Python поверх `solve_open_route`, а `src/kamchatka/web` — одну
страницу на HTML, CSS и обычном JavaScript. Алгоритм не меняется: сервер
один раз при старте загружает карту (`data/input/khabarovsk.geojson` по
умолчанию, `strict_restrictions=True`, `--map` для другой), строит
`RoadGraph` и переиспользует его и для расчёта маршрута, и для отдачи
дорожной геометрии. На каждый запрос маршрута создаётся сценарий с обеими
скоростями выбранного профиля. Профили задаёт сервер; они различаются
транзитной скоростью, поэтому время одного и того же участка у них разное.

Запуск из корня репозитория (по умолчанию `http://127.0.0.1:8000`):

```powershell
# src используется как source root так же, как в pytest (pythonpath в pyproject.toml).
# Если пакет установлен через pip install -e ., эта строка не нужна.
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m kamchatka.api
```

Доступны `--host`, `--port`, `--map` и `--max-states`. Состояние поиска
ограничивается тем же `SolveLimits`, что и в офлайн-расчёте.

Откройте `http://127.0.0.1:8000/` в браузере: нажмите «Выбрать старт» и
кликните по дороге, затем «Выбрать финиш» и кликните по другой точке,
выберите профиль и нажмите «Рассчитать». Карту можно тянуть мышью и
масштабировать колесом — это нужно, чтобы точно попасть в соседние вершины
дороги (например, дорога `27242767`, вершины `0` и `1`, около `53,74` м).
Маркеры `A` и `Б` показывают выбранные точки; линия и итоги очищаются при
смене точки или профиля, а устаревший ответ сервера не рисуется повторно.
Страница сама запрашивает профили, карту и маршрут у того же сервера;
внешних библиотек и тайлов нет.

Список профилей:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/profiles | ConvertTo-Json -Depth 5
```

Дорожная геометрия для страницы:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/map | ConvertTo-Json -Depth 4
```

Ответ — `{"center": [lon, lat], "bbox": [min_lon, min_lat, max_lon,
max_lat], "ways": [{"way_id": ..., "vertices": [[lon, lat], ...]}, ...]}`.
Порядок вершин исходный; `vertex_index` — это индекс в `vertices`.
Геометрия строится из того же `RoadGraph`, что и маршрут, поэтому карта и
решатель никогда не расходятся.

Маршрут между вершинами дороги `27242767`:

```powershell
$body = @{
    profile_id = "snowplow"
    start      = @{ way_id = 27242767; vertex_index = 0 }
    finish     = @{ way_id = 27242767; vertex_index = 1 }
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/route `
    -ContentType 'application/json; charset=utf-8' -Body $body | ConvertTo-Json -Depth 5
```

Ожидание: `status = complete`, `distance_m` ≈ `53.74`, `coordinates` из двух
точек `[longitude, latitude]` в порядке проезда без повторения общих точек.
Совпадающие точки дают `coordinates: []` и нулевые длину и время.
`no_route` приходит как `{"status": "no_route"}` без геометрии. Ошибки
ввода (`invalid_json`, `invalid_request`, `unknown_profile`,
`invalid_reference`), ограничение поиска (`state_limit_exceeded`) и строгая
неопределённость (`inconclusive_search`) возвращаются как
`{"error": {"code": ..., "message": ...}}`; ошибки поиска никогда не
превращаются в `no_route`.

## Структура

| Путь | Содержимое |
|---|---|
| `src/kamchatka` | пакет: модель, загрузчик, геометрия, сценарии, граф и повороты |
| `tests` | автотесты и фабрики синтетических карт |
| `data` | входной GeoJSON (`data/input`) и формат рейсов (`data/runs`) |
| `docs` | постановка задачи и спецификация |

Подробная спецификация — в
[`docs/Road graph - implementation and tests.md`](docs/Road%20graph%20-%20implementation%20and%20tests.md).
Формат сохранённых рейсов описан в [`data/runs/README.md`](data/runs/README.md).
