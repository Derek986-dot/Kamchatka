# Контракты файлов

Документ фиксирует форматы, которыми обмениваются CLI, API и аналитика.
Изменение схемы без обновления этого файла, тестов и `data/README.md`
считается регрессией.

## Единицы

- длина — метры, ширина — метры, объём — м³;
- время в `input.json`/`plan.json` — секунды от начала смены (`*_s`);
- время с суффиксом `_utc` — ISO 8601 с обязательным UTC-смещением;
- скорость — км/ч, снег — см, уклон — проценты;
- координаты — `[lon, lat]` WGS84.

## 1. `input.json` — вход планировщика

Загружается `shiftplan.domain.model.Problem`, проверяется
`validate_problem` до расчёта.

### `meta`

| Поле | Тип | Обязательно | Смысл |
|---|---|---|---|
| `name` | string | нет | имя входа |
| `comment` | string | нет | комментарий |
| `zone` | string | нет | зона; входит в `shift_id` снимка |
| `tz` | string | нет | IANA-зона; по умолчанию `Asia/Kamchatka` |
| `scale_start_utc` | string ISO 8601 | для `--snapshot` | начало шкалы планирования |
| `priority_weights` | object<string, number> | да | веса приоритетов `1/2/3` |
| `clearance_m` | number | нет | зазор машины, по умолчанию `0.5` |
| `calibration_profile` | object | нет | применяется только при `status="approved"` |
| `edge_policy` | object | нет | политика рёбер, только `status="approved"` |

`priority_weights` обязан покрывать все приоритеты рёбер. Профиль
калибровки и политика рёбер с иным статусом игнорируются планировщиком.

### `nodes`

`{"id": int, "lon": number, "lat": number}`. `id` уникален; `lon`/`lat` —
числа.

### `edges`

| Поле | Тип | Обязательно | Смысл |
|---|---|---|---|
| `id` | string | да | уникальный id направленной дуги |
| `from_node`, `to_node` | int | да | ссылки на `nodes` |
| `length_m` | number | да | `>= 0` |
| `width_m` | number | да | `>= 0`; проходимость `width + clearance <= width_m` |
| `snow_cm` | number | да | глубина снега |
| `slope_pct` | number | да | уклон |
| `priority` | int | да | ключ в `meta.priority_weights` |
| `required` | bool | нет | по умолчанию `true`; `false` — только проезд |
| `geometry` | array<[lon,lat]> | нет | полилиния; иначе ребро рисуется по узлам |

`skip_service` из approved-политики исключает ребро из уборки, но оставляет
проезжим; такой id попадает в `plan.meta.skipped_edges`.

### `traffic_lights`, `load_points`, `dump`

- `traffic_lights[]`: `{"node": int, "cycle_s": number?, "avg_delay_s": number >= 0}`.
  Задержка добавляется при въезде в узел.
- `load_points[]`: свободные объекты, попадают в `plan.meta.load_points`.
- `dump`: `{"node": int, "name": string, "unload_s": number >= 0, "polygon": [[lon,lat],...]}`.

### `vehicles`

Все машины имеют `id` (уникальный среди всех классов),
`shift_start_s`, `shift_end_s` (`end >= start`).

| Класс | Обязательные поля сверх общих |
|---|---|
| `plows` | `blade_width_m > 0`, `width_m > 0`, `v_work_kmh > 0`, `v_empty_kmh > 0`, `snow_ref_cm > 0`, `start_node`, `end_node` |
| `loaders` | `bucket_m3 > 0`, `cycle_s > 0`, `v_empty_kmh > 0`, `width_m > 0`, `base_node` |
| `trucks` | `capacity_m3 > 0`, `v_empty_kmh > 0`, `width_m > 0`, `start_node` |

Дополнительно: во входе должен быть хотя бы один плуг и хотя бы один
погрузчик. Пустые `trucks` допустимы — тогда вывоз не выполняется, а валы
уходят в `leftovers`.

Скорость работы плуга:

```text
v = v_work_kmh / 3.6
    * min(1, snow_ref_cm / max(snow_cm, 1e-6))
    * 1 / (1 + 0.03 * |slope_pct|)
```

Для approved-профиля калибровки скорость делится на множитель группы
`<class>:<mode>` (и `:steep` при `|slope_pct| >= 4`), если множитель > 0.

### Excel

`demo_input.xlsx` повторяет секции JSON листами. Известное ограничение:
`calibration_profile` и `geometry` рёбер Excel не сохраняет
(см. `data/README.md`, F-07/F-09).

## 2. `plan.json` — результат расчёта

Собирается `shiftplan.plan.build_plan`.

| Ключ | Содержимое |
|---|---|
| `meta` | `name`, `input`, `shift_s` (`[start,end]`), `algorithm`, `dump`, `load_points`, `skipped_edges` |
| `unreachable` | `[{"edge_id", "reason"}]` — задачи без исполнителя/пути |
| `road_events` | `[{"edge_id","pass","priority","cleared_at_s","windrow_id","status"}]`, отсортированы по времени |
| `windrows` | `[{"id","edge_id","pass","priority","ready_s","volume_m3","loaded_m3","leftover_m3","geometry"}]` |
| `loads` | `[{"event_id","windrow_id","edge_id","loader_id","truck_id","start_s","end_s","volume_m3"}]` |
| `leftovers` | `[{"windrow_id","edge_id","volume_m3","reason"}]` |
| `vehicles` | `[{"id","class","timeline"}]`, классы `plow`/`loader`/`truck` |
| `metrics` | `objective_weights`, `plows`, `total`; `loaders` при N > 1 |

`metrics.plows[id]`: `latency`, `deadhead_s`, `wait_s`, `return_s`,
`overtime_s`, `tasks`.

`metrics.total`: `windrow_volume_m3`, `loaded_m3`, `leftover_m3`, `loads`,
`windrows`, `unreachable`, `makespan_s`.

`metrics.loaders[id]` (только при нескольких погрузчиках): `loads`,
`loaded_m3`, `busy_s`, `idle_s`.

### Таймлайн

Каждый элемент `timeline` — шаг с `kind`, `start_s`, `end_s`, `geometry`
(GeoJSON `LineString` или `Point`).

| `kind` | Дополнительные поля |
|---|---|
| `travel` | `from_node`, `to_node`, `purpose` (`deadhead`/`return`/`to_windrow`/`to_dump`), `edge_ids` |
| `work` | `edge_id`, `pass`, `geometry` ребра |
| `wait` | `point_node`, `reason` (`windrow_not_ready`, `loader_busy`) |
| `load` | `event_id`, `windrow_id`, `volume_m3`, `point_node` |
| `dump` | `volume_m3`, `point_node` |

Внутренние поля `path`/`geometry` нормализуются в GeoJSON при сборке плана;
`point_node`/`to_node` превращаются в `Point`.

## 3. Снимок плана (`--snapshot`)

Пишется `shiftplan.domain.snapshot.issue_snapshot` атомарно (временный файл,
`fsync`, `os.replace`). Схема хранилища — `shiftplan-snapshot-store/1`.

```json
{
  "store_schema": "shiftplan-snapshot-store/1",
  "zone": "kamchatka-demo",
  "graph": {"version": "hex", "graph_schema_version": "city-graph/1",
             "nodes": [], "edges": []},
  "versions": []
}
```

`versions[]` (схема `shiftplan-snapshot/1`):

| Поле | Смысл |
|---|---|
| `plan_version_id` (`PV-…`) | детерминированный id версии |
| `shift_id` | `"<zone>/<YYYY-MM-DD>"` в локальной зоне |
| `graph_version`, `cost_profile_version` | хэши графа и профиля стоимостей |
| `planner_version` | `shiftplan/1` |
| `issued_at_utc`, `effective_from_utc` | время выдачи/вступления |
| `prev_plan_version_id` | предыдущая версия или `null` |
| `engine` | `name`, `hgs_build_id`, `seed`, `time_limit_s`, `time_profile` |
| `time` | шкала `s`, `scale_start_utc`, `shift_start_utc`, `shift_end_utc`, `tz` |
| `vehicles` | все машины смены (`id`, `class`) |
| `unreachable` | недостижимые задачи |
| `steps` | шаги плана |
| `assignments` | версии назначений |

`steps[]`: `step_id` (`<vehicle>/S000`), `vehicle_id`, `vehicle_class`,
`order`, `type`, `start_s`, `end_s`, `start_utc`, `end_utc`; для `travel` —
`direction`, `purpose`, `edge_ids`; для `work` — `task_id`
(`Т-<edge_id>-<pass>`), `pass`, `priority`, `direction`, `edge_ids`; для
стационарных операций — `place`, а также `reason`/`event_id`/`windrow_id`/
`volume_m3` по типу.

`assignments[]`: `assignment_id` (`ASG-…`), `issued_at_utc`,
`effective_from_utc`, `prev_assignment_id`, `task_ids`, `step_ids`,
`engine`.

Правила:

- повторный выпуск того же плана возвращает тот же `plan_version_id` и не
  меняет файл;
- перевыдача с той же зоной и версией графа дописывает версию, сохраняя
  прежние;
- смена зоны или версии графа — `SnapshotError`, файл не трогается;
- `validate_store` проверяет схему, ссылки `prev_plan_version_id`,
  уникальность `step_id`, существование `edge_ids`, корректность `task_id`
  и направлений.

## 4. Совместимость

- `input.json` и `plan.json` меняются только вместе с тестами и этим
  документом.
- Публичные id (`edge_id`, `windrow_id`, `step_id`, `task_id`,
  `plan_version_id`) стабильны между версиями.
- Проверка висячих ссылок на файлы — `poe docs-check`.
