# Разбор смены и калибровка: операторский цикл

Документ описывает, что делает человек после смены и что система сохраняет
для следующего планирования. GPS здесь — источник наблюдений; в пилоте его
можно заменить синтетикой, формат и цикл не меняются.

## 1. Роли

| Роль | Что делает | Права |
|---|---|---|
| Оператор/диспетчер | разбирает события смены, подтверждает/отклоняет, закрывает протокол | review, close |
| Аналитик | собирает кандидата калибровки, смотрит метрики | candidate |
| Ответственный | approve/reject/rollback профиля | approve, rollback |
| Система | применяет approved-профиль к следующему плану, хранит аудит | apply |

## 2. Состояния

```text
анализ смены -> протокол open -> (решения оператора) -> closed
      |                                                   |
      +--> coverage/события                        наблюдения из closed
                                                           |
                                     кандидат калибровки (candidate)
                                                           |
                                  approve -> active -> apply к следующему input
                                  reject  -> архив
                                  rollback -> предыдущий approved
```

- Протокол и его наблюдения после `closed` неизменяемы; новая перевыдача
  создаёт новую версию протокола, а не переписывает старую.
- Калибровка берёт только **последний закрытый** протокол каждой смены.

## 3. Что вводит оператор

### 3.1 Очередь разбора

Показывается по смене: версия протокола, счётчики `open/confirmed/rejected`,
открытые события, покрытие (`planned/covered/missing/extra`, км, надёжность),
история версий.

События: `late`, `deviation`, `extra_pass`, `stop`, `missing_pass`,
`insufficient_data`. Для каждого — машина, интервал, уверенность, последствие.

### 3.2 Решение по событию

| Поле | Значения | Обязательность |
|---|---|---|
| `status` | `confirmed`, `rejected`, `open` | да |
| `reason` | `closure`, `dispatcher_change`, `traffic`, `equipment_fault`, `loading_queue`, `gps_gap`, `other`, `unknown` | да |
| `comment` | свободный текст | нет |
| `author` | кто принял решение | да |
| `protocol_version` | версия, которую видел оператор | да (optimistic lock) |

Устаревшая версия или параллельное изменение → конфликт, без молчаливой
перезаписи. `rejected` не попадает в калибровку как подтверждённый факт.

### 3.3 Закрытие смены

Оператор закрывает протокол (`author`), версия становится неизменяемой.
Только после этого наблюдения смены могут участвовать в калибровке.

### 3.4 Кандидат калибровки

Аналитик задаёт:

| Параметр | Смысл | Демо | Прод |
|---|---|---|---|
| `min_support` | минимум наблюдений в группе | 1 | 30 |
| `min_shifts` | минимум разных смен в группе | 1 | 3 |
| `holdout` | даты проверочных смен | авто (последняя) | последние смены |

Система показывает: версию кандидата, группы и множители, поддержку,
`insufficient_groups`, метрики до/после (median/p90 абсолютной ошибки),
`sufficient`. Без `sufficient=true` approve запрещён.

### 3.5 Approve / reject / rollback

| Действие | Вход | Результат |
|---|---|---|
| approve | `version`, `author`, `comment` | профиль approved, становится active |
| reject | `version`, `author`, `comment` | кандидат отклонён, active не меняется |
| rollback | `author`, `comment`, опц. `to` | active = предыдущий approved (или указанный) |

Все действия пишутся в журнал решений (кто, когда, что, комментарий).
Повторный approve идемпотентен.

### 3.6 Применение к следующему плану

`apply` кладёт approved-профиль в `meta.calibration_profile` следующего
`input.json`. Планировщик применяет его только при `status=approved`;
`cost_profile_version` снимка меняется, старые снимки не пересчитываются.

## 4. Покрытие и повторные проходы

`compare_plan` отдаёт блок `coverage` для последней версии плана:

- `planned_passes`, `covered_passes`, `missing_passes`;
- `extra_passages` — повторные проезды по запланированному ребру, когда
  назначение уже закрыто;
- `planned_km`, `covered_km`, `missing_km`, `extra_km`;
- `missing_task_ids`;
- `reliable` — false, если GPS неполный (разрывы/низкая полнота); в этом
  случае `missing_pass` не фабрикуется, показывается `insufficient_data`.

Событие `extra_pass` отличается от `deviation`: это ребро плана, но проезд
лишний; `deviation` — ребро вне планового маршрута.

## 4.1 Политика рёбер (маршруты, а не только скорости)

Калибровка меняет `service_time`, а политика рёбер — **выбор маршрута,
срочность и факт уборки**:

| Поле | Что делает | Где применяется |
|---|---|---|
| `travel_multiplier` | дороже/дешевле проезд по ребру | Dijkstra (`Router`): путь выбирается по cost, таймлайн — по фактическому времени |
| `priority_multiplier` | срочность задачи | `weight = priority * length * multiplier` (SWGI и HGS) |
| `skip_service` | ребро не убирается, но проезд разрешён | `build_tasks`, список `plan.meta.skipped_edges` |

Формат `shiftplan-edge-policy/1`:

```json
{
  "schema_version": "shiftplan-edge-policy/1",
  "version": "EP-xxxxxxxxxxxx",
  "status": "candidate",
  "defaults": {"travel_multiplier": 1.0, "priority_multiplier": 1.0,
               "skip_service": false},
  "edges": {
    "A1": {"travel_multiplier": 1.25, "priority_multiplier": 1.3,
            "skip_service": false,
            "evidence": {"missing": 3, "extra": 0, "deviation": 1,
                         "missing_shifts": 2, "extra_shifts": 0,
                         "deviation_shifts": 1}}
  }
}
```

Как появляется кандидат:

- берутся только **подтверждённые** оператором события и только закрытые
  протоколы;
- `missing_pass` поднимает `priority_multiplier`;
- `extra_pass` снижает `priority_multiplier` (ребро уже чистили лишний раз);
- `deviation` поднимает `travel_multiplier` (маршрут обходил ребро);
- множители ограничены `[0.5, 2]`, нужен `--policy-min-shifts` (по умолчанию 2)
  смен с сигналом; без доказательств ребро не меняется.

`skip_service` автоматически не выставляется: это явное решение оператора
(«этот участок не убираем»). Ручная политика создаётся кандидатом и затем
проходит approve:

```bat
python -m shiftplan.analytics.workflow policy-set --db analytics.sqlite ^
  --edge A1 --skip-service --author operator1
python -m shiftplan.analytics.workflow policy-set --db analytics.sqlite ^
  --rules rules.json --author operator1
python -m shiftplan.analytics.workflow approve --db analytics.sqlite ^
  --version EP-xxxxxxxx --author lead
```

Политика вкладывается в калибровочный профиль
(`calibration_profile.edge_policy`), поэтому approve/rollback и
`cost_profile_version` общие.

## 5. Команды (ALG-17)

```bat
python -m shiftplan.analytics.workflow queue --db analytics.sqlite --shift zone/2026-11-23
python -m shiftplan.analytics.workflow review --db analytics.sqlite ^
  --event E-0001-late --protocol-version 1 --status confirmed ^
  --reason traffic --author operator1 --comment "пробка"
python -m shiftplan.analytics.workflow close --db analytics.sqlite ^
  --shift zone/2026-11-23 --author operator1
python -m shiftplan.analytics.workflow candidate --db analytics.sqlite ^
  --out candidate.json --min-support 30 --min-shifts 3 --author analyst
python -m shiftplan.analytics.workflow approve --db analytics.sqlite ^
  --version CP-xxxx --author lead --comment "holdout ok"
python -m shiftplan.analytics.workflow policy-set --db analytics.sqlite ^
  --edge A1 --skip-service --author operator1
python -m shiftplan.analytics.workflow rollback --db analytics.sqlite --author lead
python -m shiftplan.analytics.workflow apply --db analytics.sqlite ^
  --input next.json --output next_calibrated.json
python -m shiftplan.analytics.workflow status --db analytics.sqlite
```

Те же операции доступны из Python (`shiftplan.analytics.workflow`) и могут
быть обёрнуты HTTP-ручками (WEB-15) без дублирования логики.

## 6. Границы

- GPS не генерируется здесь: импорт/матчинг — `analytics.gps/match/compare`.
- Калибруется только время работ (`service_time`); маршрутные предпочтения,
  приоритеты и штрафы за пропуски автоматически не обучаются.
- UI — отдельная задача WEB-15; текущий дашборд — локальный пилот.
