# SWGI: детерминированная эвристика плугов

SWGI (static weighted greedy insertion) — offline-движок `--engine swgi`.
Реализация: `src/shiftplan/domain/plows.py`. Это явная альтернатива HGS без
внешнего бинарника; молчаливой подмены HGS нет — движок выбирается флагом
`--engine` (CLI) или полем `engine` (API), иначе берётся движок сервера.

## Когда использовать

- нет собранного HGS (`native/hgs/build/hgs[.exe]`);
- нужен воспроизводимый эталон для сверки с HGS;
- небольшой вход (≈50 задач), где полный перебор вставок дёшев.

HGS остаётся основным движком продукта: модель HGS (start/end + service time)
не описывает многопроходность напрямую, поэтому задачи проходов строятся
одинаково для обоих движков.

## Постановка задач

Задачи строит `build_tasks(problem)`:

1. Рёбра, которые `Problem.skips_service` исключает по approved-политике,
   пропускаются и попадают в `problem.skipped_edges`; рёбра с
   `required: false` не планируются.
2. Для каждого обязательного ребра берутся плуги, проходящие по габариту:
   `Problem.fits(width_m, edge)` — `width_m + clearance <= edge.width_m`.
   Если таких нет, ребро уходит в `unreachable` с причиной «не проходит по
   габариту».
3. Число проходов задаёт **самый широкий** доступный плуг:
   `n = ceil(width_m / blade_width_m)`. Эффективные ширины
   `eff[i] = min(blade, width - blade*i)` в сумме дают ровно `width_m`
   (последний проход — остаток). Ноль проходов — `unreachable`.
4. Задача — тройка `(edge, pass_idx, eff_width)`. Исполнитель обязан покрыть
   эффективную ширину своим отвалом: `blade_width_m + 1e-6 >= eff_width`.

## Порядок вставки

Все задачи сортируются статически:

```text
key = (-problem.edge_weight(edge), edge["id"], pass_idx)
```

где `edge_weight = priority_weights[priority] * length_m * priority_multiplier(edge)`
(множитель приоритета берётся из approved-политики рёбер). Так важный и длинный
коридор идёт раньше; при равенстве весов порядок задают id ребра и номер
прохода — результат не зависит от порядка входа.

## Целевая функция

Веса — `OBJECTIVE_WEIGHTS` в `plows.py`:

| Вес | Значение |
|---|---|
| `w_latency` | `1.0` |
| `w_deadhead` | `1.0` |
| `w_wait` | `0.5` |
| `w_overtime` | `1000.0` |
| `w_makespan` | `0.0` |

Для одного плуга `simulate` считает `latency = Σ weight * completion`,
`deadhead`, `wait`, `overtime = max(0, return_time - shift_end_s)`.
Итог:

```text
objective = Σ_plows (w_latency*latency + w_deadhead*deadhead
                     + w_wait*wait + w_overtime*overtime)
          + w_makespan * max_plows(return_time)
```

`w_makespan = 0` по умолчанию: критерий — сумма по машинам, а не самый
поздний возврат.

## Вставка

Для каждой задачи перебираются допустимые плуги (в порядке `id`) и все позиции
вставки в маршрут. Позиция принимается, если `simulate` находит связный путь.
Выбирается минимум по ключу `(objective_total, plow_id, pos)` — при равной
дельте побеждает меньший `id` и меньшая позиция, поэтому результат полностью
детерминирован.

Если задачу не удалось вставить ни одному плугу, она попадает в `unreachable`
с причиной «габарит или связность».

## Симуляция и таймлайн

`simulate(route, problem, router, plow, with_legs=False)` проходит маршрут:

- перегон до начала задачи — `kind="travel"`, `purpose="deadhead"`;
- ожидание готовности (`task.ready_s`, сейчас `0`) — `kind="wait"`;
- работа — `kind="work"` длительностью `length_m / work_speed_ms`, где
  скорость учитывает снег (`snow_k`), уклон (`slope_k`) и approved-калибровку;
- возврат на `end_node` — `kind="travel"`, `purpose="return"`.

`with_legs=True` добавляет геометрию (`edge_geometry`, `path_geometry`) для
`plan.json`. Нулевой возврат не превращается в вырожденный `LineString`.

## Запуск

```bat
python -m shiftplan.cli data\examples\input.json out\plan.json --engine swgi
```

CLI принимает позиционные `input` и `output`; API — `POST /api/plan` с полем
`engine: "swgi"`. При ошибке маршрутизации (нет пути от финиша к старту)
`plan_plows` бросает `ValueError` с понятным сообщением, а не молча
пропускает плуг.
