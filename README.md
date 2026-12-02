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

### Ручной сценарий уборки на карте

Страница открывается сразу в режиме ручной уборки. База выбирается одним
кликом по вершине дороги, участок — двумя кликами по одной дороге: порядок
кликов задаёт направление уборки (`от` → `до`). Сценарий принимает от 1 до 5
участков; лимит проверяется и в интерфейсе, и на сервере. Выбранную базу и
участки с направлением видно в панели, любой участок можно удалить, а базу —
выбрать заново. Кнопка «Рассчитать уборку» отправляет фактический текущий
`map_sha256`, базу и упорядоченный список участков на `POST /api/fleet/plan`.
Любое изменение сценария очищает прошлый результат и отменяет текущий запрос,
поэтому запоздавший ответ не рисует устаревший план.

Расчёт идёт на том же уже загруженном `RoadGraph`, что и `GET /api/map` (карта
повторно не читается). `task_id` стабильны и зависят только от порядка списка
(`task-1`, `task-2`, …), поэтому один и тот же запрос даёт тот же набор ID.
Машины берутся из `data/fleet/demo.json` по capability `plow` (`tractor-01`,
`plow-01`; самосвал `dump-01` с capability `haul` заданий не получает).
Бюджет (`80` итераций) и `seed` задаёт сервер.

Режим «Маршрут А → Б» по-прежнему доступен через переключатель вверху
страницы и считается прежним способом. Реальный план уборки требует optional
extra `hgs` (PyVRP 0.12.2), поэтому запустите сервер отдельным окружением
Python 3.12 с этим extra (см. раздел «Планирование парка» ниже):

```powershell
$env:PYTHONPATH = "src"
& "$env:TEMP\kamchatka-pyvrp-0122\Scripts\python.exe" -m kamchatka.api
```

Базовый `.venv` без PyVRP по-прежнему запускает сервер и обслуживает маршруты
А → Б, а кнопка «Рассчитать уборку» возвращает `hgs_unavailable`.

Запрос ручного плана с базой и двумя направленными участками (откройте
`http://127.0.0.1:8000/`, соберите сценарий кликами или вызовите endpoint
напрямую; хеш карты возьмите из `GET /api/map`):

```powershell
$body = @{
    map_sha256 = "66afbc1219c6c2e3fd36fec6034f8add11a71ac143a56f6067947e5a274c369b"
    depot      = @{ way_id = 27242767; vertex_index = 0 }
    tasks      = @(
        @{ way_id = 27242767; from_vertex = 1; to_vertex = 2 },
        @{ way_id = 27242767; from_vertex = 4; to_vertex = 5 }
    )
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/fleet/plan `
    -ContentType 'application/json; charset=utf-8' -Body $body | ConvertTo-Json -Depth 6
```

При успехе ответ содержит `status` (строка `complete`), `makespan_s`, `depot`
(`way_id`, `vertex_index`, `coordinates`) и `vehicles`. У каждого рейса есть
`vehicle_id`, `task_ids`, `transit_s`, `service_s`, `total_s`, `distance_m` и
`steps`; шаги идут в порядке проезда как `{"mode": "transit"|"service",
"coordinates": [[lon, lat], ...]}` (у сервисного шага ещё `task_id`).
Обратный проход отдаёт координаты в обратном порядке, а времена транзита и
уборки суммируются из проверенных шагов, а не из матрицы HGS. Распределение
заданий между машинами определяет планировщик, оно не зашито.

Ошибки разделяются по коду. Невалидный ввод (неверная база или ссылка,
совпадающие начало и конец участка, отсутствие дороги, запрещённое
направление, не 1–5 участков) — `invalid_plan_request`; несовпадение или
устаревание `map_sha256` — `map_mismatch` (HGS при этом не вызывается);
отсутствие PyVRP — `hgs_unavailable`; ошибки поиска — `inconclusive_search`,
`state_limit_exceeded`. Все они приходят как `{"error": {"code": ...,
"message": ...}}`. Если за бюджет проверенный план не найден, ответ —
`{"status": "no_plan", "message": ...}` без геометрии; ни одна ошибка ввода
или окружения не превращается в `no_plan`.

### Вывоз снега (режим B)

`POST /api/haul` планирует работу самосвалов: каждая куча снега режется на
порции не больше самой маленькой машины, полная машина едет на ближайший
пункт выгрузки, а после разгрузки продолжает смену. Запрос несёт
`map_sha256`, `depot`, `piles[]` (id, объём в м³, ссылка на вершину),
`dumps[]` (id, ссылка, необязательное `unload_seconds`), `trucks[]` (id,
`transit_speed_kmh`, `capacity_m3`, необязательное `num_available`), а также
`seed` и необязательный `max_reloads`. Хеш карты сверяется до расчёта, как и у
`/api/fleet/plan`.

```powershell
$body = @{
    map_sha256 = "66afbc1219c6c2e3fd36fec6034f8add11a71ac143a56f6067947e5a274c369b"
    depot      = @{ way_id = 27242767; vertex_index = 0 }
    piles      = @(@{ pile_id = "p1"; way_id = 27242767; vertex_index = 1; volume_m3 = 50 })
    dumps      = @(@{ dump_id = "u1"; way_id = 27242767; vertex_index = 2 })
    trucks     = @(@{ truck_id = "tipper"; transit_speed_kmh = 30; capacity_m3 = 20; num_available = 1 })
    seed       = 0
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/haul `
    -ContentType 'application/json; charset=utf-8' -Body $body | ConvertTo-Json -Depth 6
```

При успехе ответ содержит `status` (`complete`), `total_volume_m3`,
`trip_count`, `seed`, `pyvrp_version` и `vehicles`. У каждой машины есть
`vehicle_id`, `capacity_m3`, `trip_count`, `total_loaded_m3`,
`total_duration_s`, `total_distance_m` и `trips`; каждый рейс — `trip_id`,
`portion_ids`, `load_m3`, `dump_id`, `travel_s`, `unload_seconds`,
`duration_s`, `distance_m`. Ни одна загрузка рейса не превышает
вместимости, а суммарный вывезенный объём равен сумме объёмов точек.

Ошибки совпадают по форме с ручным планом: невалидный ввод —
`invalid_haul_request`, устаревший `map_sha256` — `map_mismatch`, отсутствие
PyVRP — `hgs_unavailable`, неразрешимый сценарий —
`{"status": "no_plan", "message": ...}`.

## Планирование парка (опциональный HGS)

`src/kamchatka/hgs.py` — необязательный адаптер над PyVRP, который предлагает
распределение обязательных направленных заданий между машинами и порядок
объезда. PyVRP подключается только через extra `hgs`, базовая установка
работает без него.

Проектная `.venv` остаётся базовым окружением без PyVRP. HGS-демо требуют
PyVRP 0.12.2, поэтому запускайте их отдельным окружением Python 3.12 с
установленным extra `hgs`; в базовом `.venv` команда печатает
`PyVRP is not installed` и план не строит. Создавайте отдельное окружение
вне репозитория, чтобы не трогать `.venv` и не оставлять venv-файлы в
`git status`. Launcher `py` в этой среде недоступен — используйте
`python3.12` (или явный путь к интерпретатору Python 3.12):

```powershell
python3.12 -m venv "$env:TEMP\kamchatka-pyvrp-0122"
& "$env:TEMP\kamchatka-pyvrp-0122\Scripts\python.exe" -m pip install -e ".[hgs]"
```

Если у вас уже есть готовый интерпретатор Python 3.12 с PyVRP 0.12.2,
подставьте явный путь к нему вместо
`$env:TEMP\kamchatka-pyvrp-0122\Scripts\python.exe` в командах ниже.

Каждый кандидат HGS разворачивается в полную последовательность дорожных
рёбер и заново проверяется на исходном `RoadGraph` (состояние поворотов,
via-way на стыках транзит/уборка) с пересчётом расстояний и времени по
фактическим рёбрам. Непроверенный маршрут не выдаётся как готовый план:
если за бюджет не найдено проверенного плана, команда печатает `status:
no_plan` и причину, а не `no_route`.

Демонстрация загружает `tractor-01` и `plow-01` из `data/fleet/demo.json`
(выбор по capability `plow`; самосвал `dump-01` заданий не получает) и
минимизирует максимальную длительность рейса парка (makespan):

```powershell
$env:PYTHONPATH = "src"
& "$env:TEMP\kamchatka-pyvrp-0122\Scripts\python.exe" -m kamchatka.hgs_demo --seed 0 --iterations 300
```

Пример итогового вывода (обе машины задействованы, makespan короче, чем у
любой одиночной машины):

```text
status: complete
seed: 0
budget: max_iterations=300
pyvrp: 0.12.2
makespan: 208.2 s
  tractor-01: tasks=['east-1', 'east-2'] distance=1112.0 m duration=208.2 s
  plow-01: tasks=['north-1', 'north-2'] distance=1112.0 m duration=133.4 s
```

### Воспроизводимый прогон на реальной карте Хабаровска

`src/kamchatka/hgs_khabarovsk_demo.py` фиксирует один доверенный снимок
`data/input/khabarovsk.geojson`, загружает его в strict-режиме
(`strict_restrictions=True`), задаёт базу `VertexRef(27242767, 0)` и четыре
обязательных направленных участка той же дороги `27242767` и передаёт их в
существующий `plan_fleet` вместе с машинами capability `plow` из
`data/fleet/demo.json`. Алгоритм планировщика не меняется. Ссылки привязаны к
конкретному снимку, поэтому SHA-256 карты сверяется с ожидаемым и при
несовпадении команда завершается ошибкой (`--skip-sha-check` отключает
проверку для других снимков).

```powershell
$env:PYTHONPATH = "src"
& "$env:TEMP\kamchatka-pyvrp-0122\Scripts\python.exe" -m kamchatka.hgs_khabarovsk_demo --seed 42 --iterations 80
```

Времена транзита и уборки суммируются из проверенных шагов результата по
режимам (`TravelMode.TRANSIT`/`TravelMode.SERVICE`), а не из матрицы-предложения
HGS. Пример вывода (распределение заданий между машинами не зашито в
реализацию, его определяет планировщик):

```text
status: complete
map_sha256: 66afbc1219c6c2e3fd36fec6034f8add11a71ac143a56f6067947e5a274c369b
seed: 42
budget: max_iterations=80
pyvrp: 0.12.2
calc_time: 1.200 s
makespan: 116.259815 s
  plow-01: tasks=['khv-3', 'khv-4'] transit=84.531946 s service=31.727869 s total=116.259815 s
  tractor-01: tasks=['khv-1', 'khv-2'] transit=45.726916 s service=36.007776 s total=81.734692 s
```

Если за бюджет не получено проверенного плана, команда печатает
`status: no_plan` и причину, без строк маршрутов.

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

## Docker

Собрать образ и запустить сервер на `http://127.0.0.1:8000`:

```sh
docker build -t kamchatka-backend .
docker compose up --build
```

Локальный запуск без Docker, флаги `--map`/`--max-states`, список эндпоинтов и
эксплуатационные детали — в [`docs/ops.md`](docs/ops.md).
