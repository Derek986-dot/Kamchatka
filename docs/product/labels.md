# Метки и milestones

Таксономия для GitLab/GitHub. Имена меток одинаковы для обоих, чтобы CSV и
ручное создание совпадали.

## Предмет (обязательно одна)

| Метка | Смысл |
|---|---|
| `track::map` | карта, граф, геометрия, snapshot, GPS |
| `track::algorithm` | HGS/SWGI, погрузка, калибровка, compare, Excel |
| `track::web` | UI, HTTP API, frontend |
| `track::infra` | git, CI, секреты, релиз, процесс |

## Приоритет (обязательно один)

| Метка | Смысл |
|---|---|
| `prio::P0` | блокер: ломает заявленный сценарий или безопасность |
| `prio::P1` | важно: целостность данных, производительность, UX |
| `prio::P2` | улучшение: поддерживаемость, доки, упаковка |

## Этап / milestone

Milestones: `M0 Discovery`, `M1 Design`, `M2 MVP`, `M3 Data integrity`,
`M4 Performance/UX`, `M5 Security`, `M6 Release`, `M7 Post-release`.
Дублирующая метка `stage::M0` … `stage::M7` — если не хотите тянуть milestone.

## Тип работы (одна-две)

| Метка | Смысл |
|---|---|
| `type::bug` | дефект (`F-xx`) |
| `type::feature` | новая функциональность |
| `type::test` | тесты/QA/CI |
| `type::docs` | документация |
| `type::chore` | рефакторинг, упаковка, cleanup |
| `type::security` | безопасность/секреты |

## Состояние (для blocked/review)

| Метка | Смысл |
|---|---|
| `state::blocked` | ждёт внешнего решения/доступа |
| `state::needs-review` | готово к ревью |
| `state::needs-info` | не хватает ввода |

## Связь с дефектами

Метка `finding::F-02`, `finding::F-03`, … — трассировка к
`docs/PROJECT_ANALYSIS.md`. Проставляйте, если задача закрывает конкретный дефект.

## Быстрое создание через API (GitLab)

```bat
:: список меток: цвет/описание можно задать в UI или через API
glab label create "track::map" --color "#1f78b4"
glab label create "prio::P0"  --color "#d62728"
```

Если `glab` не установлен — создайте метки в UI: **Settings → Labels → New label**
(или **Manage → Labels** в новых версиях GitLab).
