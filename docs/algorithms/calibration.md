# Калибровка времени работ и политика рёбер

Два связанных, но независимо утверждаемых объекта:

- **профиль калибровки** (`src/shiftplan/analytics/calibration.py`) — множители
  к базовой скорости работ;
- **политика рёбер** (`src/shiftplan/domain/policy.py`) — множители проезда и
  срочности, а также разрешённый скип уборки.

Оба применяются планировщиком только со `status: "approved"`. Кандидаты и
неизвестные объекты игнорируются — планировщик не меняет поведение молча.

## Сбор наблюдений

`collect_observations(protocols, *, allow_general_travel=False)` берёт только
протоколы со `status` из `None`, `closed`, `approved`.

- Работа (`mode` = `work`/`plowing`/`plow`) считается подтверждённой, если
  есть `confirmed`/`operator_confirmed` и нет `excluded_reason`.
  GPS-запись без подтверждения работой не считается.
- Проезд (`mode` = `travel`/`moving`) учитывается только при
  `allow_general_travel` и `confidence >= 0.8`.
- Каждое наблюдение получает `eligible`, `ratio = observed_s / baseline_s`,
  `excluded_reason`; невалидные (`baseline_s`/`observed_s` ≤ 0 или не
  конечные) отбрасываются.

## Подгонка профиля

`fit_profile(observations, *, min_support=30, min_shifts=3,
ratio_bounds=(0.5, 3.0), validation_shift_ids=None)`:

1. Работает только с `eligible`.
2. Хронологический holdout: последняя смена по дате уходит в валидацию, если
   `validation_shift_ids` не задан явно. Поздние смены не влияют на кандидата.
3. Группы — `o["group"]` или `f"{vehicle_class}:{mode}"`.
4. Группа пропускается, если строк меньше `min_support` или разных смен меньше
   `min_shifts`; такие группы попадают в `insufficient_groups`.
5. Множитель — медиана `ratio` по группе, зажатая в `ratio_bounds`.
6. Результат:

```json
{
  "schema_version": "shiftplan-calibration/1",
  "status": "candidate",
  "groups": {"plow:work": {"multiplier": 1.12, "support": 45, "shifts": 5,
                            "priority_support": 12}},
  "baseline": "problem.work_speed_ms",
  "bounds": [0.5, 3.0],
  "training_shift_ids": ["2026-11-18"],
  "validation_shift_ids": ["2026-11-23"],
  "insufficient_groups": [],
  "version": "CP-<sha256[:12]>"
}
```

`version` — `CP-` + первые 12 hex-символов sha256 канонического JSON профиля.

## Оценка

`evaluate_profile(observations, profile)` считает абсолютные ошибки
(`|observed - baseline|` и `|observed - baseline * multiplier|`) на валидационных
сменах: медиану, p90 и отдельно подмножество `priority == 1`.

## Утверждение и откат

- `approve_profile(profile, *, approved_by, approved_at_utc=None)` выставляет
  `status="approved"`, `approved_by`, `approved_at_utc` (UTC, `Z`).
- `rollback_profile(history, version=None)` возвращает предыдущий approved-профиль
  (при `version` — последний, кроме указанной версии), не мутируя снимки.

## Применение в планировщике

`Problem.work_speed_ms(plow, edge)` применяет профиль только при
`status == "approved"`:

1. Базовая скорость: `v_work_kmh / 3.6`.
2. `snow_k = min(1, snow_ref_cm / max(snow_cm, 1e-6))`.
3. `slope_k = 1 / (1 + 0.03 * |slope_pct|)`.
4. Ключ группы: `f"{plow.class or 'plow'}:{mode}"`; при
   `|slope_pct| >= 4.0` добавляется суффикс `:steep`.
5. Если группы нет — fallback `plow:work`.
6. `v /= multiplier` (множитель > 1 замедляет работу). Некорректный множитель
   (≤ 0) игнорируется.

## Политика рёбер

Формат — `shiftplan-edge-policy/1`:

```json
{
  "schema_version": "shiftplan-edge-policy/1",
  "version": "EP-<sha1[:12]>",
  "status": "candidate",
  "defaults": {"travel_multiplier": 1.0, "priority_multiplier": 1.0,
               "skip_service": false},
  "edges": {"A1": {"travel_multiplier": 1.25, "priority_multiplier": 1.15,
                   "skip_service": false, "evidence": {}}},
  "based_on": ["zone/2026-11-21"]
}
```

- `travel_multiplier` меняет стоимость проезда в Dijkstra (фактическое время в
  таймлайне считается по реальной скорости);
- `priority_multiplier` входит в `edge_weight` (срочность задачи);
- `skip_service` исключает ребро из уборки, оставляя его проезжим;
- множители ограничены `[0.2, 5.0]`.

`build_edge_policy(signals, *, min_support=2, based_on=None,
priority_step=0.15, travel_step=0.25)` строит кандидата по сигналам смен
(`missing`/`extra`/`deviation`):

- множитель срочности: `1 + priority_step * (missing - extra)`, зажат в
  `[0.5, 2.0]`;
- множитель проезда: `1 + travel_step * deviation`, зажат в `[1.0, 2.0]`;
- правила без изменений не включаются;
- `version` — `EP-` + первые 12 hex sha1 `fingerprint` (без `version`,
  `status`, `decisions`);
- `validate_policy` проверяет формат и границы, `is_active` возвращает `true`
  только для `approved`.

Снимок плана сохраняет только approved-калибровку и approved-политику, поэтому
пересчёт по снимку воспроизводим.
