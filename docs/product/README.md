# Продуктовый бэклог «Снегоплан»

Единое место, где лежат **все задачи команды** — от Discovery до поддержки
после релиза. Всё разложено по трём предметам:

| Предмет | Что входит | ID задач |
|---|---|---|
| **Карта** | городской граф, city-адаптер, геометрия, snapshot, GPS-матчинг, данные карт | `MAP-xx` |
| **Алгоритм** | HGS/SWGI, декомпозиция, погрузка, калибровка, compare, Excel, упаковка | `ALG-xx` |
| **Сайт** | UI диспетчерской и city-map, HTTP API, безопасность, CI, релиз, процессы | `WEB-xx` |

Старые идентификаторы `T-xx` и дефекты `F-xx` сохранены в карточках для
трассировки к `docs/PROJECT_ANALYSIS.md`.

## Файлы

| Файл | Назначение |
|---|---|
| `../PRODUCT.md` | продукт и кейс: проблема, роли, пользовательские сценарии, критерии готовности |
| `README.md` | этот файл: правила работы, роли, DoR/DoD, как завести в GitLab/GitHub |
| `BACKLOG.md` | мастер-доска: сводная таблица + детальные карточки всех задач |
| `ROADMAP.md` | этапы M0…M7, цели, критерии выхода, «момент продукта» |
| `labels.md` | таксономия меток и milestones для GitLab/GitHub |
| `issues.csv` | готовый импорт задач в GitLab (Issues → Import CSV) |

## Статусы и доска

Колонки Kanban: **Backlog → Ready → In Progress → Review → Done** (`Blocked`
живёт внутри In Progress с меткой `state::blocked`).

| Статус в карточке | Колонка | Смысл |
|---|---|---|
| `todo` | Backlog | задача описана, но не готова к старту |
| `ready` | Ready | пройден DoR, можно брать |
| `in-progress` | In Progress | есть исполнитель |
| `review` | Review | код/док готов, идёт ревью |
| `done` | Done | пройден DoD |
| `blocked` | In Progress | есть блокер, нужен комментарий |

Меняйте только поле `Статус:` в карточке и синхронизируйте issue в GitLab.
В `issues.csv` статуса нет: импорт создаёт открытые issues, начальный статус
смотрите в карточках `BACKLOG.md`.

## Кто что делает (роли)

Роли подставьте под свою команду, это шаблон распределения.

| Роль | Отвечает за | Предмет |
|---|---|---|
| Product/Lead | Discovery, приоритеты, приёмка, релиз | все |
| Map engineer | граф, геометрия, city-адаптер, GPS | Карта |
| Algorithm engineer | HGS/SWGI, погрузка, калибровка, Excel | Алгоритм |
| Frontend/API engineer | UI, HTTP API, производительность UI | Сайт |
| QA | regression/perf/acceptance, CI-зелёный | все |
| DevOps | репозиторий, CI, секреты, релиз | Сайт/инфра |

## Definition of Ready (DoR)

Задачу можно брать в работу, если есть:

1. цель и понятный результат;
2. затронутые файлы/модули;
3. acceptance-критерии (проверяемые);
4. зависимость/блокеры указаны;
5. оценка (S/M/L или часы) и исполнитель.

## Definition of Done (DoD)

1. код/док/данные внесены;
2. regression-тест (или явное решение «не тестируем» с причиной);
3. документация обновлена (`README`/`docs/`/контракт);
4. CI зелёный (без HGS тесты не падают);
5. ревью пройдено, issue закрыт, коммит со ссылкой на ID.

## Где живёт проект сейчас

Рабочий remote — GitHub: `Derek986-dot/Kamchatka` (private). Уже созданы
8 milestones `M0…M7`, таксономия меток, Project-доска «Kamchatka — Kanban» с
колонками `Backlog/Ready/In Progress/Review/Done` и issues `MAP/ALG/WEB`.
Ветка с актуальной работой — `main` (историческая `algorithm` слита и удалена);
рабочие ветки — `feat/<ID>-<slug>`, `fix/<ID>-<slug>`, `docs/<ID>-<slug>`.
Защита `main` недоступна на бесплатном private-плане GitHub — нужно либо
перевести репозиторий в public, либо оформить GitHub Pro (тогда включить
ruleset/branch protection).

## Как завести в GitLab (если понадобится)

```bat
:: 1. создать пустой проект в GitLab (Private), без README
:: 2. из папки Kamchatka-main:
git init -b main
git add .
git commit -m "chore: initial import + product backlog"
git remote add origin https://gitlab.com/<group>/<project>.git
git push -u origin main
```

Дальше импорт задач:

1. **Issues → Import CSV** → выберите `docs/product/issues.csv`.
2. Перед импортом создайте milestones `M0…M7` и метки из `labels.md`
   (или импорт создаст их — проверьте на тестовом проекте).
3. Включите **Board** с колонками `Backlog/Ready/In Progress/Review/Done`.
4. Защитите `main`: merge request + зелёный pipeline.

### GitLab CI

В репозитории уже есть GitHub Actions (`.github/workflows/ci.yml`). Для GitLab
зеркалируйте пайплайн в рамках задачи `WEB-10` (CI jobs) — не копируйте слепо
Windows-шаги, раннеры обычно Linux.

### GitHub (альтернатива)

```bat
:: авторизуйтесь и создайте приватный репозиторий
gh auth login
gh repo create <owner>/<repo> --private --source . --remote origin --push
```

GitHub не импортирует CSV нативно; задачи можно завести скриптом через
`gh issue create` (по одной карточке) или через Project (Beta) импорт.

## Секреты

`opencode.json` лежит **вне** этого репозитория и в git не попадает. Задача
`WEB-07` — отозвать ключ Polza и хранить его только в env-переменной
`POLZA_API_KEY` (в конфиге — `"apiKey": "{env:POLZA_API_KEY}"`). Не добавляйте
`.env`, `*.pem`, `*.key` в коммиты (уже в `.gitignore`).

Перед первым запуском после ротации ключа:

```bat
setx POLZA_API_KEY "новый-ключ"
:: затем перезапустить opencode — конфиг читается один раз при старте
```
