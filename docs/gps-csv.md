# GPS CSV: импорт и аналитика

Пакетный импорт GPS-точек смены в SQLite. Реализация —
`src/shiftplan/analytics/gps.py`, CLI — `src/shiftplan/analytics/cli.py`.
Исходное описание формата лежит в `src/shiftplan/analytics/GPS_CSV.md`.

## 1. Файл точек

UTF-8 (BOM допускается), разделитель — запятая, первая строка — заголовки.

Обязательные колонки:

| Колонка | Тип | Смысл |
|---|---|---|
| `tracker_id` | string | идентификатор трекера |
| `timestamp` | ISO 8601 | время фиксации **с обязательным UTC-смещением** (`+12:00` или `Z`) |
| `lat` | number | широта, WGS84 |
| `lon` | number | долгота, WGS84 |

Опциональные колонки (пустое значение — `NULL`):

| Колонка | Тип | Смысл |
|---|---|---|
| `source_point_id` | string | id точки в источнике |
| `accuracy_m` | number | точность, м |
| `speed_kmh` | number | скорость, км/ч |
| `heading_deg` | number | курс, градусы |
| `ignition` | string | состояние зажигания |
| `equipment_state` | string | состояние оборудования (например `plowing`) |

Пример (`data/examples/gps_minimal.csv`):

```csv
tracker_id,timestamp,lat,lon,source_point_id,accuracy_m,speed_kmh,heading_deg,ignition,equipment_state
TRK-100,2026-11-23T08:00:00+12:00,53.0000,158.6000,P-1,5.0,12.5,90,on,plowing
```

## 2. Справочник трекеров

Отдельный CSV, привязывающий трекер к машине на интервале времени:

```csv
tracker_id,vehicle_id,valid_from_utc,valid_to_utc
TRK-100,П-01,2026-11-22T12:00:00Z,2026-11-23T09:00:00Z
```

- интервал — `[valid_from_utc, valid_to_utc)`, пустой `valid_to_utc` — открытый;
- точка попадает в машину, только если момент фиксации покрыт интервалом;
- перекрытие интервалов, непокрытый момент или неизвестный `tracker_id`
  переводят строку в `unassigned`.

## 3. Классификация строк

Каждая строка получает `state`:

| `state` | Значение |
|---|---|
| `accepted` | валидна и привязана к машине; участвует в нормализованном потоке |
| `duplicate` | точная копия уже принятой строки этого импорта |
| `conflict` | тот же трекер/`source_point_id` и момент, но другие координаты |
| `invalid` | ошибка разбора: нет обязательного поля, плохой timestamp/координаты |
| `unassigned` | валидна, но машина не определена (интервал/трекер) |

Принятые точки сортируются по `(fix_utc, tracker_id, row_no)` и получают
порядковый номер `seq`. Остальные строки сохраняются с `row_no` и причиной
в `problem`, чтобы отчёт был воспроизводим.

## 4. Хранилище

SQLite, схема `shiftplan-analytics/1`. Таблицы:

- `imports` — метаданные пакета;
- `raw_files` — исходные байты файла;
- `tracker_bindings` — привязки трекер → машина;
- `gps_points` — точки со `state`, `seq`, `problem`.

Идемпотентность: ключ `(shift_id, config_hash, sha256(bytes))`.
`import_id = "IMP-" + sha1("<shift_id>|<config_hash>|<sha256>")[:12]`.
Повторный импорт тех же байтов при той же конфигурации возвращает тот же
`import_id` без дублирования точек. Сырые байты сохраняются в `raw_files`.

Необязательная сверка со снимком плана (`--snapshot`) требует
`store_schema = "shiftplan-snapshot-store/1"`, совпадения `versions[-1].shift_id`
с `--shift-id` и существования всех `vehicle_id` среди машин снимка.

## 5. CLI

```bat
python -m shiftplan.analytics.cli import data\examples\gps_minimal.csv ^
  --db out\analytics.sqlite --shift-id "kamchatka-demo/2026-11-23" ^
  --trackers data\examples\trackers_minimal.csv

python -m shiftplan.analytics.cli report IMP-xxxxxxxxxxxx --db out\analytics.sqlite

python -m shiftplan.analytics.cli points IMP-xxxxxxxxxxxx --db out\analytics.sqlite ^
  --state accepted
```

`import` принимает также `--snapshot`, `--config` (JSON-объект конфигурации) и
`--source-name`. `points --state` по умолчанию `accepted`.

## 6. Отчёт

`report` возвращает JSON: `import_id`, `shift_id`, `source_name`, `sha256`,
конфигурацию, `imported_at_utc`, счётчики по состояниям, `total_rows` и список
`problems` (строка + причина) для непринятых записей.

`points` отдаёт точки пакета; принятые упорядочены по `seq`, прочие — по
`row_no`.

## 7. Правила приёмки

- Время без UTC-смещения — `invalid`, а не «локальное по догадке».
- Дубликаты и конфликты не удаляются молча: они видны в отчёте.
- Импорт не перезаписывает прошлые пакеты; исправление — новый импорт.
- GPS-данные не коммитятся в репозиторий; хранилище — вне `data/`.
