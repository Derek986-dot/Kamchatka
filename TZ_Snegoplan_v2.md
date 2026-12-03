# ТЗ: Snegoplan v2 (final) — удаление LNS, причины → веса рёбер, полная валидация и чистка

| Поле | Значение |
|---|---|
| Статус | ready for execution |
| Дата | 2026-12-02 |
| Базовая ветка | `remediation/integration` @ `00e736f` |
| Основание | `PROJECT_REVIEW.md` (2026-12-02), фактический код репозитория |
| Исполнитель | coding agent в Zed |
| Ревью | субагенты Zed на модели Qwen: `Polza/qwen/qwen3.5-9b` |
| Заменяет | `.orchestration/TZ.txt`, `ТЗ Snegoplan — привести проект в порядок.docx`, предыдущую редакцию этого файла |

> **C++ не трогать.** В Zed редактор показывает ~190 ошибок в C++ (clangd/заголовки MSYS2). Это диагностика редактора, а не гейт проекта. В этой итерации `native/hgs/*` не изменяется; HGS проверяется только `poe hgs-build` / `poe hgs-check`.

---

## 0. Как пользоваться этим документом

Это ТЗ на одну итерацию. Агент-исполнитель обязан:

1. Прочитать `PROJECT_REVIEW.md` и этот файл целиком до первого изменения кода.
2. Работать по пакетам `WP0 → WP6`, не перескакивая через зависимости.
3. После каждого пакета запускать его `Verify`-команды и видеть зелёный результат.
4. Не считать задачу выполненной без фактического вывода команд.
5. Все спорные места решать по этому ТЗ; если факта нет ни в ТЗ, ни в коде — писать `UNKNOWN` и фиксировать в отчёте, а не выдумывать.
6. **Ревью каждого пакета выполнять через субагентов Qwen** (раздел WP6), а не только саморевью.
7. **Не трогать ~190 C++-диагностик Zed** и `native/hgs/*`; это вне scope.

### 0.1. Жёсткие правила окружения

- ОС: Windows + Git Bash. Пути — через `pathlib`/`os.path`, файлы — с `encoding="utf-8"`.
- Python: `.venv/Scripts/python.exe` (Python 3.12). Тесты запускать с `PYTHONPATH=src`.
- **Не использовать `uv run`** в этом окружении: сеть/отдельный venv. Для CI-файлов `uv run poe ...` можно оставить, но локальная приёмка — через `.venv`.
- `.venv.stale` заблокирован чужим процессом — **не трогать**.
- `data/maps/graph_city_data.js` — Git LFS, ~51 МБ. Не перегенерировать, не коммитить как обычный текст.
- Golden-данные `data/examples/*` не перегенерировать без явной причины: на них завязаны байтовые сравнения.
- План с одним погрузчиком (и любой план без `edge_policy`) должен оставаться побайтово прежним.
- Публичные контракты API менять только аддитивно: новые поля/эндпоинты можно, переименования и удаления — нельзя.
- Новые зависимости не добавлять без обоснования в коммите и `pyproject.toml`.

### 0.2. Что считается «готово»

Пакет готов, когда:

- изменённые файлы соответствуют разделу пакета;
- новые/обновлённые тесты проходят;
- `Verify`-команды пакета зелёные;
- **Qwen-ревью выполнено**, замечания S1/S2 закрыты или явно отклонены с объяснением;
- в отчёте есть команды и фактический вывод.

---

## 1. Цель итерации

Сделать проект reviewer-ready после пилота:

1. **Убрать движок LNS** из кода, конфигурации, health, тестов и документации. Остаются только `swgi` и `hgs`.
2. **Доделать вкладку «Аналитика»**: причины, которые отмечает оператор, должны менять веса рёбер; показать до/после и примеры, включая ситуацию «самосвал поехал по другой дороге».
3. **Провести финальную полную валидацию** (`lint`, `typecheck`, `test`, `cov`, `deadcode`, `openapi`, `docs`, `secrets`, SPA, e2e, живой сервер).
4. **Провести архитектурное ревью и убрать мусор**: оставить только основные документы, удалить исторические/дублирующиеся MD, мёртвый код и мёртвые настройки.
5. **Ревью через субагентов Qwen** на каждом крупном пакете и финальном дифе.

### 1.1. Definition of Done (общая)

| # | Критерий | Проверка |
|---|---|---|
| 1 | LNS отсутствует в коде и health | `grep -ri "lns" src tests docs README.md pyproject.toml` не находит действующих ссылок; `/api/health` отдаёт ровно `swgi`, `hgs` |
| 2 | Причины оператора меняют веса рёбер | unit/integration-тесты на `reason → policy`; SPA показывает таблицу «до/после» |
| 3 | Есть пример «самосвал поехал по другой дороге» | фикстура + тест + карточка в UI |
| 4 | Полная валидация зелёная | раздел WP5, 0 failed, coverage ≥ 64 %, e2e 14/14 (или явный skip без браузера) |
| 5 | Мусор удалён, основные доки актуальны | `poe docs-check` зелёный, `README.md` соответствует коду |
| 6 | Qwen-ревью выполнено | отчёт с findings и их статусом |
| 7 | C++ не тронут | `git diff --stat -- native/hgs` пустой |

---

## 2. Текущее состояние (baseline, проверено)

- Ветка `remediation/integration`, HEAD `00e736f`.
- `pytest -q -m "not requires_hgs"` → **253 passed**; покрытие → **67.26 %** (порог 64).
- SPA: `scripts/web_check.py` OK (tsc + eslint + vitest 36 + build); e2e 14/14.
- API: FastAPI + uvicorn, 12 путей; SPA из `web/dist`; HGS — отдельный процесс.
- **LNS**: модуля `src/shiftplan/engines/lns.py` нет, но LNS заявлен в `core/config.py` (`ENGINES = ("swgi", "hgs", "lns")`), `api/health.py` (`EngineStatus(name="lns", ...)`), `tests/integration/test_health.py`, `docs/API.md`, `docs/ARCHITECTURE.md`, `pyproject.toml` и старых `.orchestration/*`.
- **Аналитика (backend)**: `analytics/policy_learning.py` собирает только confirmed-события и только `missing/extra/deviation`, **игнорируя `event.reason`**. `domain/policy.py::build_edge_policy` считает веса без причин. `analytics/compare.py` для `deviation` отдаёт только фактическое `edge_id`, без планового ребра. В SPA `AnalyticsPanel.tsx` свой список из 7 причин, не совпадающий с `analytics/protocol.py::REASONS` (8 кодов).
- **Аналитика (SPA)**: отклонения приходят из `services/demo.py::build_analytics` (демо-GPS) или считаются на клиенте `web/src/demo.ts::deriveGpsDeviations` (реальный GPS). В демо-отклонении уже есть `planned_edge_id` (ребро работы `way:<way_id>`) и фактическое `edge_id` (ребро проезда `u>v`), но TS-интерфейс `Deviation` этих полей не описывает. SPA не показывает влияние причин на веса и не применяет политику к следующему плану.
- **SPA-план** (`POST /api/plans/build`, `engine=swgi`) строится в `services/demo.py` своим `Router`, который **не использует** `domain/Problem` и `edge_policy`. Это ключевая точка интеграции.
- **C++/Zed**: ~190 ошибок в C++ — диагностика clangd, **не** гейт. HGS проверяется только `poe hgs-build` / `poe hgs-check`.

### 2.1. Два разных набора edge ID (важно)

| Контур | Источник графа | ID ребра работы | ID ребра проезда |
|---|---|---|---|
| SPA-демо (`/api/plans/build`) | `data/maps/graph_city_data.js` | `way:<way_id>` | `u + ">" + v` |
| Аналитика домена (snapshot/CLI) | `input.json` → `domain/Problem` | `edge.id` (например `S2`, `L2`) | `edge.id` |

Политика из preview-эндпоинта **не должна переводить** ID между контурами: она возвращает те же ключи, что прислал клиент. SPA присылает демо-ID (`way:...`, `u>v`); CLI/домен работает со snapshot-ID. Это осознанное разделение, его нужно зафиксировать в отчёте.

---

## 3. Границы работ (non-goals)

В эту итерацию **не входит**:

- исправление ~190 C++-диагностик Zed, настройка clangd, рефакторинг `native/hgs/*`;
- полноценная аутентификация, rate-limit, многопользовательский режим;
- перевод `analytics/web.py` на FastAPI — только если это потребуется для preview-эндпоинта; сам dashboard не трогать;
- перегенерация `data/maps/graph_city_data.js` и golden-примеров;
- переименование публичных HTTP-путей и JSON-полей;
- удаление `data/`, `web/node_modules`, `.venv` и пользовательских файлов вне списка WP4.

---

## 4. Пакеты работ

| Пакет | Содержание | Зависит от |
|---|---|---|
| WP0 | Baseline, ветка, фиксация текущих гейтов | — |
| WP1 | Удаление LNS | WP0 |
| WP2 | Аналитика: единая таксономия причин и веса рёбер (backend) | WP0 |
| WP3 | Аналитика: вкладка SPA, до/после, примеры, применение политики | WP2 |
| WP4 | Архитектурное ревью, чистка MD/мёртвого кода/настроек | WP1–WP3 |
| WP5 | Финальная полная валидация | WP1–WP4 |
| WP6 | Qwen-ревью, исправления, финальный отчёт | WP1–WP5 |

Один пакет = одна ветка = один PR-sized changeset. Внутри пакета — маленькие коммиты. Стиль сообщений — как в истории репозитория (`type(scope): message`).

---

## WP0. Baseline и страховка

### Задачи

1. Создать ветку `remediation/v2-final` от `remediation/integration`.
2. Зафиксировать baseline командами из `Verify`; сохранить вывод в отчёте.
3. Убедиться, что `git status` чист (кроме ожидаемых локальных артефактов).
4. Проверить наличие `docs/runbook.md` (он уже есть) — он будет точкой сбора полезного из удаляемых доков.

### Verify

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe -m pytest -q -m "not requires_hgs"
.venv\Scripts\python.exe -m pytest --cov=shiftplan --cov-report=term-missing -q -m "not requires_hgs"
.venv\Scripts\python.exe scripts\web_check.py
node tests\e2e\browser_scenarios.cjs
git --no-optional-locks status
```

Ожидание: 253 passed, покрытие ≥ 64 %, SPA OK, e2e 14/14 (или явный skip из-за отсутствия Edge).

---

## WP1. Удаление движка LNS

### 1.1. Что именно удалить

| Файл | Изменение |
|---|---|
| `src/shiftplan/core/config.py` | `ENGINES = ("swgi", "hgs")`; сообщение валидатора обновится само (оно строится из `ENGINES`) |
| `src/shiftplan/api/health.py` | убрать `EngineStatus(name="lns", ...)` из `_engine_statuses`; `_module_available` оставить для `openpyxl` |
| `tests/integration/test_health.py` | ожидать `["swgi", "hgs"]`; убрать проверку lns |
| `docs/API.md` | убрать `lns` из списка движков и примера `engines`; пример health — 2 движка |
| `docs/ARCHITECTURE.md` | убрать `lns` из раздела выбора движка |
| `pyproject.toml` | удалить комментарий про «numba for the LNS engine»; extra `excel` оставить, если он реально используется |
| `PROJECT_REVIEW.md` | обновить упоминания CLI/движков под фактическое состояние после WP1 |
| `.orchestration/*` | не править: каталог удаляется целиком в WP4 |
| `src/shiftplan/services/api_logic.py` | уже `ENGINES = ("swgi", "hgs")`; проверить отсутствие рассинхрона с `core/config.py` |

### 1.2. Поиск остатков

```bash
grep -rni --exclude-dir=.git --exclude-dir=.venv --exclude-dir=.venv.stale \
  --exclude-dir=node_modules --exclude-dir=dist --exclude-dir=build \
  --exclude-dir=_hgs_probe "lns" .
```

Допустимые остатки: только исторические записи в `CHANGELOG.md` (если они описывают прошлое) и в удаляемом `.orchestration/`. В `src/`, `tests/`, `docs/API.md`, `docs/ARCHITECTURE.md`, `pyproject.toml` — не должно быть.

### 1.3. Тесты

- Создать `tests/unit/test_config.py` (если его ещё нет) и добавить регрессионный тест: `Settings(default_engine="lns")` → `ValidationError`.
- Добавить/обновить тест CLI: `serve --engine lns` отвергается argparse (choices из `ENGINES`).
- Проверить, что `web/src/api/generated.ts` не содержит enum с `lns`; если содержит — перегенерировать после обновления `docs/openapi.json`.

### Verify

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe -m pytest tests\integration\test_health.py -q
.venv\Scripts\python.exe -m pytest tests\unit\test_config.py -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy src
```

Критерий: `/api/health` → `engines` ровно `swgi`, `hgs`; `grep` по `src/` не находит действующих `lns`.

---

## WP2. Аналитика: причины оператора → веса рёбер (backend)

### 2.1. Проблема, которую решаем

Сейчас:

- SPA `AnalyticsPanel.tsx` шлёт коды `missing_pass`, `wrong_street`, `traffic`, `equipment`, `snow`, `blocked`, `other`.
- Backend `analytics/protocol.py::REASONS` знает `closure`, `dispatcher_change`, `traffic`, `equipment_fault`, `loading_queue`, `gps_gap`, `other`, `unknown`.
- `policy_learning.collect_signals` **не смотрит на `reason`**: веса зависят только от количества missing/extra/deviation.
- `build_edge_policy` не умеет различать «закрытие» и «пробку», «самосвал объехал» и «плуг пропустил».
- В SPA нет preview «до/после» и применения политики к следующему плану.

### 2.2. Единая таксономия причин

Создать `src/shiftplan/analytics/reasons.py` — единственный источник правды:

```python
CANONICAL_REASONS = (
    "wrong_street",      # не та улица / объезд
    "traffic",           # пробки / объезд
    "equipment_fault",   # поломка техники
    "snow",              # снегопад / видимость
    "closure",           # перекрытие / ДТП
    "loading_queue",     # очередь на погрузку
    "gps_gap",           # пропуск GPS
    "dispatcher_change", # решение диспетчера
    "other",             # другое
    "unknown",           # внутренний fallback, не выбирается в UI
)

REASON_LABELS = {
    "wrong_street": "Не та улица / объезд",
    "traffic": "Пробки / объезд",
    "equipment_fault": "Поломка техники",
    "snow": "Снегопад / видимость",
    "closure": "Перекрытие / ДТП",
    "loading_queue": "Очередь на погрузку",
    "gps_gap": "Пропуск GPS",
    "dispatcher_change": "Решение диспетчера",
    "other": "Другое",
    "unknown": "Не указано",
}

REASON_ALIASES = {
    "blocked": "closure",
    "equipment": "equipment_fault",
    "wrong_road": "wrong_street",
    "weather": "snow",
    "missing_pass": "other",  # это тип события, а не причина
}

def normalize_reason(value: str | None) -> str:
    """Приводит код/алиас к каноническому; неизвестное → 'unknown'."""
```

Требования:

- `analytics/protocol.py` импортирует `CANONICAL_REASONS`/`normalize_reason` вместо собственного кортежа; `review()` нормализует `reason` **до** валидации.
- `event_contract` нормализует `reason`, чтобы старые записи не ломали дашборд.
- SPA: `web/src/reasons.ts` с теми же кодами и подписями.
- Добавить `scripts/check_reason_parity.py` (или pytest-тест), который сравнивает `CANONICAL_REASONS` из Python с кодами в `web/src/reasons.ts` и падает при расхождении. Включить в `poe check`.
- Миграция: старые значения (`blocked`, `equipment`, `missing_pass`) читаются через `normalize_reason`; запись всегда каноническая.

### 2.3. Правила «причина → эффект»

Создать `src/shiftplan/analytics/reason_weights.py`:

```python
# Дефолтные прибавки; итог ограничивается bounds в build_edge_policy/validate_policy.
REASON_EFFECTS = {
    # reason: {"travel": d, "priority": d, "skip_service": bool}
    "wrong_street":     {"travel": 0.25, "priority": 0.05},
    "traffic":          {"travel": 0.15, "priority": 0.05},
    "snow":             {"travel": 0.15, "priority": 0.05},
    "closure":          {"travel": 0.50, "priority": 0.10, "skip_service": True},
    "equipment_fault":  {},                       # калибровка времени, не ребро
    "loading_queue":    {},                       # загрузка, не ребро
    "gps_gap":          {},                       # качество данных
    "dispatcher_change": {},                      # решение диспетчера
    "other":            {"travel": 0.10, "priority": 0.05},
    "unknown":          {},
}

EVENT_ROLE = {
    "missing_pass": "planned",   # недоделанный проход → planned edge
    "extra_pass": "actual",      # лишний проезд → actual edge
    "deviation": "planned",      # объезд → planned edge (плюс actual в evidence)
}
```

Семантика:

- `travel` повышает `travel_multiplier` ребра: Dijkstra реже выбирает это ребро для проезда.
- `priority` повышает `priority_multiplier`: задача/улица по ребру становится срочнее.
- `skip_service=True`: ребро не убирается, но остаётся проезжим (для `closure`).
- Для `deviation` вес применяется к **плановому** ребру (`planned_edge_id`), потому что оператор говорит: «планировали эту улицу, а машина поехала по другой». Фактическое ребро (`edge_id`/`actual_edge_id`) попадает в evidence, но вес ему по умолчанию не меняется.
- Если у `deviation` нет `planned_edge_id` — вес не меняется, запись идёт только в evidence (роль `actual`).
- `equipment_fault`, `loading_queue`, `gps_gap`, `dispatcher_change`, `unknown` **не меняют веса рёбер** — они остаются в evidence и в калибровке времени. Это важно, чтобы не портить маршрутизацию из-за поломки или очереди.

Коэффициенты:

- не хардкодить в нескольких местах: только `REASON_EFFECTS`;
- итоговый `travel_multiplier` ограничивать `[1.0, 2.0]`, `priority_multiplier` — `[0.5, 2.0]` (как в текущем `build_edge_policy`); `validate_policy` дополнительно держит `[0.2, 5.0]`;
- при отсутствии причин (старые сигналы) поведение `build_edge_policy` должно остаться прежним.

### 2.4. Карта edge ID и что на что влияет (критично для SPA)

| ID | Где появляется | `travel_multiplier` | `priority_multiplier` | `skip_service` |
|---|---|---|---|---|
| `way:<way_id>` | работа плуга в `services/demo.py` | не влияет на выбор улицы (только хранится в evidence) | сортирует/выбирает улицы в `pick_chains` | исключает улицу из уборки |
| `u>v` | проезд в `Router` | меняет стоимость ребра в Dijkstra → другой маршрут | не применяется | не применяется |
| `load:<node>`, `dump:<node>` | погрузка/полигон | не применяется | не применяется | не применяется |

Правила:

- Для отклонения, где план — `way:<way_id>`, а факт — `u>v`, `travel_multiplier` на плановом ребре **не** меняет маршрут; реальный эффект дают `priority_multiplier` (приоритет повторной уборки) и `skip_service` (закрытие). Это нужно явно писать в `explanation`.
- Для примера «самосвал поехал по другой дороге» использовать **проездные** рёбра (`u>v`) и на плане, и на факте, чтобы `travel_multiplier` действительно менял маршрут.
- Для примера «плуг пропустил улицу» использовать **рабочее** ребро (`way:<way_id>`), `missing_pass` + причина; эффект — `priority_multiplier` (и `skip_service` для закрытия).

### 2.5. Сигналы: расширить, не ломая старый формат

`analytics/policy_learning.py::collect_signals` должен возвращать как старые агрегаты, так и детали:

```python
{
  "shift_id": "zone/2026-12-02",
  "missing": {"E1": 1},
  "extra": {"E2": 1},
  "deviation": {"E3": 1},
  "details": [
    {
      "kind": "deviation",
      "role": "planned",
      "edge_id": "E3",
      "actual_edge_id": "E4",
      "reason": "wrong_street",
      "vehicle_id": "С-01",
      "event_id": "E-0007-deviation"
    }
  ]
}
```

Правила:

- Учитывать только `status == "closed"` и `review.status/state == "confirmed"` (как сейчас).
- `missing_pass`: `edge_id` — плановое ребро через `plan_step_ids` + `_step_edges`; `role="planned"`.
- `extra_pass`: `edge_id` — `consequence.edge_id`; `role="actual"`.
- `deviation`: `edge_id` — `consequence.planned_edge_id` (если появится, см. 2.6); `actual_edge_id` — `consequence.edge_id`; `role="planned"`. Если `planned_edge_id` нет — `role="actual"` и вес не менять, только evidence.
- `reason` — `normalize_reason(event.get("reason"))`.

### 2.6. `compare.py`: добавить плановое ребро для deviation

Сейчас `deviation` содержит только фактическое ребро. Для «самосвал поехал по другой дороге» нужно знать, какое ребро было в плане.

В `analytics/compare.py`:

1. Добавить helper `_nearest_planned_step(active_steps, passage, window_s=1800)`:
   - фильтр `type == "work"`;
   - при наличии `vehicle_id` — только шаги этой машины;
   - сортировка по `abs(entry_utc - step.start_utc)`;
   - вернуть ближайший шаг, если разница ≤ `window_s`, иначе `None`.
2. В ветке `else` (событие `deviation`) добавить в `consequence`:
   ```json
   {
     "edge_id": "фактическое",
     "planned_edge_id": "плановое или null",
     "planned_step_id": "или null",
     "reason": "route_deviation"
   }
   ```
3. В `extra_pass` добавить `planned_edge_id` (ребро уже использованного шага), если удаётся восстановить.
4. **Не менять** типы/количество событий; только аддитивные поля. Существующие тесты на `extra_pass`/`missing_pass`/`deviation` должны остаться зелёными.

### 2.7. `build_edge_policy`: учитывать причины

Расширить `domain/policy.py::build_edge_policy(signals, *, min_support=2, ...)`:

- Если в сигнале есть `details`, агрегировать по `(edge_id, role, kind, reason)`.
- Считать `missing_shifts`, `extra_shifts`, `deviation_shifts` как раньше (разные смены).
- Для каждого ребра:
  - базовая priority-логика сохраняется (missing повышает, extra понижает);
  - поверх неё применяются `REASON_EFFECTS` для подтверждённых причин;
  - `closure` может выставить `skip_service=True`;
  - итог ограничивается bounds;
  - в `evidence` добавить:
    ```json
    {
      "missing": 1, "extra": 0, "deviation": 1,
      "missing_shifts": 1, "extra_shifts": 0, "deviation_shifts": 1,
      "reasons": {"wrong_street": 1},
      "actual_edges": ["E4"],
      "planned_edges": ["E3"]
    }
    ```
- Добавить человекочитаемое `explanation` на ребро (или функцию `explain_edge_rule(edge_id, rule)`), например:
  `"E3: travel ×1.25, priority ×1.05 (deviation: wrong_street ×1; по плану E3, фактически E4)"`.
- `analytics/web.py::_explanation_line` можно переиспользовать, вынеся общую функцию в `analytics/policy_explain.py`; не дублировать форматирование.
- Обратная совместимость: если `details` нет, результат должен совпадать с текущим (проверить существующий `tests/unit/test_policy.py`).

### 2.8. Preview-эндпоинт для SPA

Добавить `src/shiftplan/api/routers/analytics.py` (или расширить существующий роутер; зарегистрировать в `api/app.py`):

`POST /api/analytics/policy/preview`

Запрос:

```json
{
  "reviews": [
    {
      "edge_id": "101>102",
      "planned_edge_id": "101>102",
      "actual_edge_id": "101>103",
      "event_type": "deviation",
      "reason": "wrong_street",
      "vehicle_id": "С-01",
      "shift_id": "demo/2026-12-02",
      "comment": "объехал перекрытие"
    }
  ],
  "min_support": 1,
  "current_policy": null
}
```

Ответ:

```json
{
  "ok": true,
  "policy": { "schema_version": "shiftplan-edge-policy/1", "...": "..." },
  "edges": [
    {
      "edge_id": "101>102",
      "planned_edge_id": "101>102",
      "actual_edge_id": "101>103",
      "travel_before": 1.0,
      "travel_after": 1.25,
      "priority_before": 1.0,
      "priority_after": 1.05,
      "skip_service": false,
      "reasons": {"wrong_street": 1},
      "explanation": "101>102: travel ×1.25, priority ×1.05 (deviation: wrong_street ×1; по плану 101>102, фактически 101>103)"
    }
  ],
  "examples": [
    {
      "kind": "truck_detour",
      "vehicle_id": "С-01",
      "planned_edge_id": "101>102",
      "actual_edge_id": "101>103",
      "planned_street": "Ленинская",
      "actual_street": "Объездная",
      "reason": "wrong_street"
    }
  ],
  "explanation": ["..."]
}
```

Требования:

- Эндпоинт **stateless**: не пишет в SQLite и не требует `ProtocolStore`. Это preview для UI.
- Валидация `reason` через `normalize_reason`; неизвестные причины → 400 с конвертом ошибок.
- `min_support` ≥ 1; для preview по умолчанию 1 (оператор видит эффект сразу), для боевого кандидата — 2+.
- `current_policy` опционален: если передан, `before` берётся из него, иначе `1.0`.
- `examples` заполняется, если в `reviews` есть `deviation` с `planned_edge_id != actual_edge_id`; для самосвала (`vehicle_id` начинается с `С-` или `truck`) добавить `kind="truck_detour"`.
- `GET /api/analytics/reasons` → `{reasons: [{code,label}]}`. Это устраняет рассинхрон UI/backend; SPA может загружать список, но локальный `reasons.ts` остаётся fallback.
- Ошибки — в существующем конверте `{ok:false,error:{code,message,details,request_id}}`.

### 2.9. Применение политики к плану

Чтобы веса реально влияли на следующий план:

1. `POST /api/plans/build` и `POST /api/plan` принимают необязательное `edge_policy`.
2. Валидировать через `domain.policy.validate_policy`; ошибка → 400 `invalid_request`.
3. Активна только политика со `status="approved"` (существующая семантика `Problem._active_policy`). Preview возвращает `candidate`; кнопка «Утвердить и применить» в UI ставит `status="approved"`.
4. `_build_demo_plan` (`services/api_logic.py`):
   - читает `edge_policy` из payload;
   - `applied = is_active(policy)`; если не approved — передаёт `None` (кандидат не влияет) и возвращает `edge_policy_applied=false`;
   - для `engine=swgi` передаёт в `services.demo.build_plan(..., edge_policy=...)`, а для аналитики вызывает `build_analytics(Router(graph, edge_policy), plan["vehicles"])`;
   - для `engine=hgs` передаёт в `HgsDistrictConfig`/`build_district_demo` и инжектит в `data["meta"]["edge_policy"]` до `Problem(data)`.
5. `_plan_from_payload` (`/api/plan`): если `edge_policy` передан, положить в `data.setdefault("meta", {})["edge_policy"]` до `Problem(data)`.
6. `services/demo.py`:
   - `Router.__init__(graph, edge_policy=None)`; стоимость ребра в `_dijkstra`: `length * travel_multiplier(policy, edge["id"])`, где `edge["id"]` — `"u>v"`;
   - `build_plan(..., edge_policy=None)`:
     - `router = Router(graph, edge_policy)`;
     - после выбора `ways` отфильтровать `skip_service(policy, "way:" + way["way_id"])`;
     - стабильно отсортировать `ways` по `priority_multiplier(policy, "way:" + way["way_id"])` по убыванию, сохраняя исходный порядок при равных значениях;
     - `pick_chains` не менять (он получает уже отсортированный список);
   - `build_analytics(router, vehicles)` — сигнатуру не менять; `_build_demo_plan` передаёт сюда `Router(graph, edge_policy)`, поэтому `make_wrong_street` автоматически учитывает политику;
   - при `edge_policy is None` выход должен быть **байтово прежним** (никакой фильтрации/сортировки, `travel_multiplier` возвращает 1.0).
7. `services/hgs_district.py`:
   - добавить `edge_policy` в `HgsDistrictConfig` (или читать из `payload`);
   - инжектить в `data["meta"]["edge_policy"]` до `Problem(data)`;
   - C++ HGS не трогать.
8. Ответ `/api/plans/build` дополнить аддитивными полями `edge_policy_applied: bool` и `edge_policy_version: str | null`.

### 2.10. Пример «самосвал поехал по другой дороге»

Добавить `data/examples/analytics_truck_detour.json` (маленький, ручной, не LFS). Использовать **проездные** рёбра, чтобы `travel_multiplier` реально менял маршрут:

```json
{
  "name": "Самосвал объехал перекрытие",
  "shift_id": "demo/2026-12-02",
  "reviews": [
    {
      "edge_id": "101>102",
      "planned_edge_id": "101>102",
      "actual_edge_id": "101>103",
      "event_type": "deviation",
      "reason": "wrong_street",
      "vehicle_id": "С-01",
      "comment": "Объехал перекрытие по Объездной"
    }
  ],
  "expected": {
    "planned_edge": "101>102",
    "actual_edge": "101>103",
    "travel_after_gt": 1.0,
    "priority_after_gte": 1.0
  }
}
```

Требования:

- Пример воспроизводим в тестах без сети и без HGS.
- В SPA добавить `web/src/analyticsExamples.ts` с 3 примерами:
  1. «Самосвал объехал перекрытие» (`wrong_street`, planned `101>102`, actual `101>103`) — проверяет `travel_multiplier`;
  2. «Плуг пропустил улицу из-за пробки» (`missing_pass` + `traffic`, planned `way:W12`) — проверяет `priority_multiplier`;
  3. «Улица закрыта» (`closure`, `way:W15`) — проверяет `skip_service=true`.
- Примеры отображаются в `AnalyticsPanel` в блоке «Примеры»; при клике заполняют отклонения и показывают preview.

### 2.11. Тесты WP2

Обязательные:

- `tests/unit/test_reasons.py`: `CANONICAL_REASONS`, `REASON_LABELS`, алиасы, `normalize_reason` (неизвестное → `unknown`).
- `tests/unit/test_reason_weights.py`:
  - `REASON_EFFECTS` даёт ожидаемые знаки/границы;
  - `equipment_fault`/`loading_queue`/`gps_gap`/`dispatcher_change` не меняют веса;
  - `closure` даёт `skip_service=True`;
  - итоговые множители не выходят за bounds.
- `tests/unit/test_policy.py` (расширить):
  - сигналы с `details` и `reason` дают `travel_multiplier`/`priority_multiplier` больше 1 для планового ребра;
  - старые сигналы без `details` дают прежний результат (регрессия).
- `tests/unit/test_compare_regressions.py` (существующий; при необходимости создать рядом `test_analytics_compare.py`):
  - deviation-событие содержит `planned_edge_id`, `planned_step_id`, `actual_edge_id`;
  - количество/типы событий не изменились.
- `tests/unit/test_demo_edge_policy.py` (новый, на маленьком синтетическом графе):
  - `Router` с `travel_multiplier` выбирает другой путь;
  - `skip_service` исключает `way:<way_id>` из уборки;
  - `priority_multiplier` меняет порядок/выбор улиц;
  - `edge_policy=None` → результат побайтово совпадает с текущим.
- `tests/unit/test_reason_parity.py` — Python-коды == `web/src/reasons.ts`.
- `tests/integration/test_analytics_policy_api.py`:
  - `POST /api/analytics/policy/preview` с truck detour → 200, есть `edges`, `examples`, `explanation`;
  - неизвестная причина → 400 в конверте;
  - `GET /api/analytics/reasons` → канонический список.
- `tests/integration/test_plans_build_edge_policy.py`:
  - `POST /api/plans/build` с `edge_policy` (approved) → 200, `edge_policy_applied=true`;
  - candidate-политика не применяется (`edge_policy_applied=false`, план совпадает с планом без политики);
  - без `edge_policy` план байтово прежний.
- Все тесты — без сети и без HGS; HGS-путь помечать `requires_hgs`.

### Verify

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe -m pytest tests\unit -q
.venv\Scripts\python.exe -m pytest tests\integration -q -m "not requires_hgs"
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy src
```

---

## WP3. Аналитика в SPA: до/после, примеры, применение

### 3.1. Файлы

| Файл | Изменение |
|---|---|
| `web/src/reasons.ts` | новый канонический список причин (код + подпись + алиасы) |
| `web/src/analyticsExamples.ts` | 3 примера, включая truck detour |
| `web/src/api.ts` | типы `EdgePolicy`, `PolicyPreview`, `PolicyReview`; `previewAnalyticsPolicy()`; `fetchAnalyticsReasons()`; `BuildRequest.edge_policy?` |
| `web/src/api/generated.ts` | перегенерировать после изменения OpenAPI (`npm run gen:api`) |
| `web/src/demo.ts` | в `Deviation` добавить `planned_edge_id?: string`, `actual_edge_id?: string`; `deriveGpsDeviations` заполняет `planned_edge_id` = `segment.edge_id` |
| `web/src/pages/AnalyticsPanel.tsx` | заменить локальный `REASONS`; добавить блок «Влияние на веса», примеры, кнопку применения |
| `web/src/pages/PlannerPanel.tsx` | показать бейдж «Политика рёбер активна» (опционально) |
| `web/src/App.tsx` | state `edgePolicy`, сохранение в localStorage, передача в `buildDemoPlan`, сброс/восстановление |
| `web/src/styles.css` (или актуальный CSS) | стили таблицы политики и карточки примера |

### 3.2. UX вкладки «Аналитика»

После того как оператор сохранил причины:

1. Кнопка/автообновление **«Рассчитать влияние»** вызывает `POST /api/analytics/policy/preview` с сохранёнными отклонениями (включая `planned_edge_id`/`actual_edge_id`).
2. Появляется блок **«Влияние на веса»**:
   - таблица: ребро, по плану/факт, причина, `travel` до → после, `priority` до → после, `skip_service`, пояснение;
   - подсветка роста/снижения;
   - пустое состояние: «Пока нет подтверждённых отклонений с причинами».
3. Блок **«Примеры»**:
   - карточка «Самосвал С-01 поехал по Объездной вместо Ленинской»;
   - показывает planned/actual, причину и изменение веса;
   - кнопка «Загрузить пример» заполняет отклонения.
4. Кнопка **«Утвердить и применить к следующему плану»**:
   - берёт `policy` из preview, ставит `status="approved"`;
   - сохраняет в `App` state + localStorage;
   - следующий `handleBuild` передаёт `edge_policy` в `buildDemoPlan`;
   - показывает toast «Политика рёбер применена: N рёбер».
5. Если `preview` вернул пустые `edges` — показать «Причины не меняют веса (поломка/очередь/GPS)» и не применять.

### 3.3. Соответствие причин

- В `AnalyticsPanel` использовать `REASONS` из `web/src/reasons.ts`; не держать второй список.
- Значение по умолчанию — `traffic` (как сейчас) или `other`, если причина не выбрана.
- При сохранении нормализовать алиасы на клиенте (или доверять backend); в localStorage хранить канонический код.
- Для `missing_pass` (тип события) причина по умолчанию `other`, но UI может предложить `traffic`/`closure`/`snow`.

### 3.4. Сохранение политики

- Добавить в `localStorage` ключ `snegoplan.edgePolicy` (или поле в `StoredShift`). Формат — объект `shiftplan-edge-policy/1`.
- При восстановлении смены из истории восстанавливать и политику (если она была).
- Показывать в `PlannerPanel`/шапке бейдж «Политика: EP-xxxx (N рёбер)» и кнопку «Сбросить».
- Не применять `candidate`; только `approved`.

### 3.5. Тесты SPA

- `web/src/reasons.test.ts` — коды/подписи, нормализация алиасов.
- `web/src/policy.test.ts` — форматирование «до → после», пустой preview, выбор примера.
- `web/src/pages/AnalyticsPanel.test.tsx` (если есть тестовая инфраструктура; иначе — чистые функции + mock fetch):
  - клик «Рассчитать влияние» вызывает API с сохранёнными отклонениями;
  - отображается таблица и пример truck detour;
  - кнопка «Применить» вызывает `onApplyPolicy` с `status="approved"`.
- `web/src/api.test.ts` — `previewAnalyticsPolicy` сериализует запрос и обрабатывает ошибки.

### Verify

```bat
.venv\Scripts\python.exe scripts\web_check.py
.venv\Scripts\python.exe scripts\web_types_check.py
```

Ожидание: tsc + eslint + vitest + build зелёные; новые тесты входят в общий прогон.

---

## WP4. Архитектурное ревью и чистка репозитория

### 4.1. Цель

Оставить только документы, которые описывают проект и нужны для работы. Удалить исторические отчёты, дубли, промпты оркестрации и мёртвый код. После чистки `docs-check` должен быть зелёным, а `README.md` — соответствовать коду.

### 4.2. Канонический набор документов (оставить)

Корень:

- `README.md` — переписать под текущую структуру (одна команда запуска, ссылки на `docs/`).
- `PROJECT_REVIEW.md` — оставить как актуальное ревью; в конце обновить статус.
- `TZ_Snegoplan_v2.md` — этот файл.
- `CHANGELOG.md` — оставить.
- `CONTRIBUTING.md` — оставить.

`docs/`:

- `docs/README.md` — оглавление только для оставшихся файлов.
- `docs/ARCHITECTURE.md` — архитектура.
- `docs/API.md` — HTTP-контракт.
- `docs/contract.md` — контракты `input.json`, `plan.json`, snapshot.
- `docs/runbook.md` — запуск, `poe`, HGS, SPA, e2e, диагностика; сюда же перенести полезное из `BLOCKERS.md`, `tests/README.md`, `tests/e2e/README.md`, `web/README.md`.
- `docs/data.md` — данные, карты, примеры, LFS; сюда же перенести полезное из `data/README.md`.
- `docs/gps-csv.md` — GPS CSV; сюда же перенести `src/shiftplan/analytics/GPS_CSV.md`.
- `docs/PRODUCT.md` — продукт и кейс.
- `docs/openapi.json` — генерируемый контракт.
- `docs/algorithms/hgs.md`, `loading.md`, `swgi.md`, `calibration.md` — алгоритмы; в `hgs.md` перенести сборку из `native/hgs/README.md`.
- `docs/adr/0000-template.md` … `0006-large-data.md` — решения (оставить, это архитектурная история).
- `docs/product/BACKLOG.md`, `ROADMAP.md`, `issues.csv` — продуктовый бэклог (оставить).

### 4.3. Что удалить

Удалить целиком:

- `.orchestration/` — `PLAN.md`, `QA.md`, `TZ.txt`, `prompts/*` (старая оркестрация, заменена этим ТЗ).
- `docs/legacy/` — весь каталог (`ANALYTICS.md`, `CITY_MAP.md`, `CONTRACT.md`, `INTEGRATION.md`, `OPERATOR_WORKFLOW.md`, `README.md`, `START_HERE.md`, `WORKLOG.md`, `web-site-README.md`).
- `ТЗ Snegoplan — привести проект в порядок.docx` — старый документ, заменён этим ТЗ (если есть в дереве).

Удалить как исторические/дублирующие:

- `docs/AUDIT_2026-11-24.md`
- `docs/PROJECT_ANALYSIS.md`
- `docs/RELEASE.md`
- `docs/release-checklist.md`
- `docs/WEB_DESIGN.md`
- `docs/typing-ratchet.md`
- `docs/coverage.md`
- `docs/legacy-parity.md`
- `docs/BLOCKERS.md` (полезное — в `docs/runbook.md`)
- `docs/algorithms/bench-results.md` (исторические замеры; при необходимости — в `docs/algorithms/hgs.md`)
- `docs/product/README.md`, `docs/product/labels.md` (правила/метки — в `docs/product/BACKLOG.md`/`docs/README.md`)
- `tests/reports/2026-11-24-test-report.md` (и добавить `tests/reports/` в `.gitignore`)
- `native/hgs/tests/report.md` (и добавить путь в `.gitignore`)

Удалить после переноса полезного:

- `data/README.md` → `docs/data.md`
- `native/hgs/README.md` → `docs/algorithms/hgs.md`
- `web/README.md` → корневой `README.md`/`docs/runbook.md`
- `tests/README.md`, `tests/e2e/README.md` → `docs/runbook.md`
- `src/shiftplan/analytics/GPS_CSV.md` → `docs/gps-csv.md`; убрать `analytics/*.md` из `pyproject.toml` package-data, если файлов больше нет

Не удалять:

- `.github/` (шаблоны issue/PR — это конфигурация, не «мусорные доки»).
- `data/maps/graph_city_data.js`, `data/examples/*` (данные).
- `.venv`, `web/node_modules`, `native/hgs/build` (локальные артефакты; `.venv.stale` не трогать).
- `PROJECT_REVIEW.md`, `TZ_Snegoplan_v2.md`.

### 4.4. Обновление ссылок

После удаления:

1. `grep -R "docs/legacy\|AUDIT_2026\|PROJECT_ANALYSIS\|WEB_DESIGN\|typing-ratchet\|coverage.md\|legacy-parity\|BLOCKERS\|bench-results\|GPS_CSV.md\|data/README.md\|native/hgs/README.md\|tests/README.md\|tests/e2e/README.md\|web/README.md\|\.orchestration"` по `src/`, `scripts/`, `tests/`, `web/`, `*.toml`, `*.yml`.
2. Обновить `docs/README.md` — только актуальные файлы.
3. Обновить `README.md` — запуск, структура, ссылки; убрать старые пути `backend/...`.
4. Обновить `scripts/check_docs_refs.py`, если он ссылается на удалённые имена (`BARE_RE`, `SKIP_DIRS`). В частности, `GPS_CSV.md` и `CONTRACT.md` в `BARE_RE`.
5. `pyproject.toml` package-data: убрать `analytics/*.md`, если файла больше нет.
6. Проверить `api_logic.py` (сообщение про `native/hgs/README.md`), `cli.py` (докстринг про старый путь `backend/hgs/...`), `docs/contract.md`, `docs/data.md`, `src/shiftplan/analytics/cli.py` (докстринг `GPS_CSV.md`).

### 4.5. Мёртвый код и мёртвые настройки

По `vulture src vulture_whitelist.py` (min_confidence=90) и ручному анализу:

- удалить реально мёртвые символы: `_plan_variant_metrics`, `GPS_TRUCK_SPEED_MPS`, `TEXT_FIELDS` (подтвердить поиском; если используются — оставить и обновить whitelist);
- удалить мёртвые настройки из `core/config.py`, если они не подключены:
  - `token` и CLI `--token` — удалить (auth в этой итерации не делаем);
  - `plan_concurrency` — либо подключить к `PLAN_SEMAPHORE` (создавать семафор из настройки), либо удалить; выбрать одно и зафиксировать;
  - `tiles_proxy`, `tiles_cache_max_mb` — удалить, оставить константы в `api_logic.py`;
  - `analytics_db` — удалить из `Settings`; CLI аналитики уже принимает `--db`.
- обновить `docs/API.md`/`docs/runbook.md`, чтобы не описывать удалённые флаги.
- `vulture_whitelist.py` — только реально используемые через рефлексию имена; не расширять без причины.

### 4.6. Архитектурное ревью (обязательный отчёт)

В отчёте по WP4:

- карта слоёв: `api` → `services` → `domain`/`engines` → `analytics`/`simulator`;
- где дублируется логика (например, `services/demo.py::Router` vs `domain/router.py`) и почему это допустимо/что упрощено;
- как соотносятся два набора edge ID (`way:...`/`u>v` в демо и snapshot-ID в домене) и где проходит граница;
- какие настройки были мёртвыми и что с ними сделано;
- какие документы удалены/слиты и почему;
- риски: что может сломаться при следующем изменении.

### Verify

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe scripts\check_docs_refs.py
.venv\Scripts\python.exe -m vulture src vulture_whitelist.py
.venv\Scripts\python.exe -m pytest -q
git --no-optional-locks status
```

Ожидание: `docs-check: no dangling references`; vulture exit 0; тесты зелёные; в `git status` нет случайно удалённых данных.

---

## WP5. Финальная полная валидация

### 5.1. Добавить задачи `poe verify` и `verify-full`

В `pyproject.toml`:

```toml
verify = { sequence = ["lint", "typecheck", "test", "cov", "deadcode", "openapi-check", "docs-check", "secrets-check", "web-check", "web-types-check"] }
verify-full = { sequence = ["verify", "e2e"] }
```

`e2e` требует Edge; если браузера нет — `verify` должен быть зелёным, а `verify-full` — явно сообщить о skip. Не маскировать падение e2e.

### 5.2. Полный прогон (Windows)

```bat
set PYTHONPATH=src

.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy src
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest --cov=shiftplan --cov-report=term-missing -q -m "not requires_hgs"
.venv\Scripts\python.exe -m vulture src vulture_whitelist.py
.venv\Scripts\python.exe scripts\openapi_check.py
.venv\Scripts\python.exe scripts\check_docs_refs.py
.venv\Scripts\python.exe scripts\secrets_check.py
.venv\Scripts\python.exe scripts\web_check.py
.venv\Scripts\python.exe scripts\web_types_check.py
node tests\e2e\browser_scenarios.cjs
```

### 5.3. Пороги

- `pytest` — 0 failed; число тестов не меньше baseline (253) плюс новые;
- coverage — ≥ 64 % (цель 70 %+ для `engines`/`services`, если получится без искусственных тестов);
- `ruff`, `mypy`, `vulture`, `openapi-check`, `docs-check`, `secrets-check`, `web-check`, `web-types-check` — зелёные;
- e2e — 14/14 или явный skip с причиной (нет Edge).

### 5.4. Живой сервер (smoke)

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe -m shiftplan.cli serve --port 8080
```

Проверить:

- `GET http://127.0.0.1:8080/api/health` → 200, `engines` = swgi/hgs;
- `GET http://127.0.0.1:8080/` → 200 `text/html` (SPA собран);
- `POST /api/plans/build {"contractor_id":"mup","snow_cm":8}` → 200;
- `POST /api/analytics/policy/preview` с примером truck detour → 200 и непустые `edges`;
- `POST /api/plans/build` с `edge_policy` (approved) → 200, `edge_policy_applied=true`.

Сервер запускать на время проверки и останавливать; не оставлять фоновые процессы.

### 5.5. Что делать с падениями

- Падение, вызванное изменениями этой итерации, — исправить.
- Падение, существовавшее до итерации, — зафиксировать в отчёте, не «чинить заодно», если это не блокирует DoD.
- Не снижать `fail_under`, не удалять тесты, не добавлять `# pragma: no cover` ради зелёного.

---

## WP6. Ревью через субагентов Qwen

### 6.1. Модель и режим

Использовать субагентов Zed с моделью:

```
Polza/qwen/qwen3.5-9b
```

Субагенты — **read-only reviewers**: они не редактируют файлы. Правки вносит основной агент после проверки findings.

### 6.2. Когда запускать

- После WP1: ревью полноты удаления LNS.
- После WP2: ревью reason→weight логики, `compare.py`, API preview, `demo.py`-интеграции, тестов.
- После WP3: ревью SPA-потока «причина → preview → approve → следующий план».
- После WP4: ревью чистки и ссылок.
- Финально: 2 параллельных ревью (корректность кода; документация/чистота) на полном диффе.

### 6.3. Шаблон промпта для Qwen

```text
Ты — независимый ревьюер. НЕ редактируй файлы. Прочитай diff и указанные файлы.
Ищи только конкретные проблемы, подтверждённые кодом.
Формат ответа: список findings, каждый — severity (S1/S2/S3), file:line, что не так,
почему это важно, предлагаемая правка, как проверить. Если проблем нет — скажи явно.
Не выдумывай пути и функции; если не уверен — пометь UNKNOWN.
Фокус: <WP1 LNS | WP2 reason weights/demo policy | WP3 SPA | WP4 cleanup | final>.
```

### 6.4. Пример вызова

```text
spawn_agent(
  label="Qwen review: LNS removal",
  model="Polza/qwen/qwen3.5-9b",
  message="<шаблон + список изменённых файлов + diff>"
)
```

### 6.5. Обработка findings

- Каждый finding воспроизвести/проверить по коду или тесту.
- S1/S2 — исправить или явно отклонить с объяснением в отчёте.
- S3 — исправить, если дёшево; иначе записать в «известные ограничения».
- **Не принимать «на веру» утверждения Qwen: модель 9B может галлюцинировать. Проверка обязательна.**
- Если Qwen недоступен — зафиксировать в отчёте и выполнить саморевью; но цель итерации — именно Qwen-ревью, поэтому сначала попытаться запустить.

### 6.6. Отчёт по ревью

Для каждого пакета:

```text
Qwen-ревью WP<N>:
- S1: <file:line> — fixed / rejected (почему)
- S2: ...
- S3: ...
```

---

## 7. Инварианты и «минное поле»

- **C++ не трогать.** ~190 ошибок Zed в C++ — диагностика редактора/clangd, не гейт. `native/hgs` менять только если этого явно требует сборка; в этой итерации не требует.
- **HGS** проверяется `poe hgs-build` и `poe hgs-check`; без бинарника `engine=hgs` → 422. Не возвращать удалённый `_hgs_district_plan`.
- **Golden data**: не перегенерировать `data/examples/*`; `demo_plan_city.json`/`demo_gps_city.json` — общий источник. План с одним погрузчиком — побайтово прежний.
- **Политика без причин**: если `edge_policy is None`, `services/demo.py` и `Problem` должны работать как раньше; старые тесты `test_policy.py` — зелёные.
- **Кандидат не активен**: `status="candidate"` никогда не влияет на план; только `approved`.
- **Edge ID не переводить**: preview возвращает те же ключи, что прислал клиент; демо-ID (`way:...`/`u>v`) и snapshot-ID — разные контуры.
- **Ошибки API**: единый конверт `{ok:false,error:{code,message,details,request_id}}`; не оборачивать `ApiError` в лишние try/except.
- **Middleware order**: `WriteGuard` → `MethodGuard` → `CORS` → `BodyLimit` → `RequestId`; роутеры до catch-all и `StaticFiles`.
- **Локальность**: всё на localhost; CORS только localhost; POST с чужим Origin → 403.
- **Пути**: `services.api_logic._input_from_excel` — `basename` + запрет разделителей; временные каталоги чистить; лимиты XLSX не ухудшить.
- **Типы SPA**: после изменения API — `npm run gen:api`; иначе `web_types_check` падает.
- **Тесты**: `.venv/Scripts/python.exe` + `PYTHONPATH=src`, не `uv run`.
- **`.venv.stale`** — не трогать.
- **`README.md`** — исторически пользовательский файл; менять осознанно, но в WP4 обязательно привести к текущему состоянию.

---

## 8. Ожидаемая структура после чистки

```text
Kamchatka/
├── README.md
├── PROJECT_REVIEW.md
├── TZ_Snegoplan_v2.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── pyproject.toml, uv.lock, .gitignore, .gitattributes, .pre-commit-config.yaml
├── .github/                     (шаблоны issue/PR)
├── data/                        (данные, LFS-граф, примеры)
├── docs/
│   ├── README.md
│   ├── ARCHITECTURE.md
│   ├── API.md
│   ├── contract.md
│   ├── runbook.md
│   ├── data.md
│   ├── gps-csv.md
│   ├── PRODUCT.md
│   ├── openapi.json
│   ├── algorithms/{hgs,loading,swgi,calibration}.md
│   ├── adr/0000…0006
│   └── product/{BACKLOG.md,ROADMAP.md,issues.csv}
├── native/hgs/                  (код и сборка; README перенесён в docs/algorithms/hgs.md)
├── scripts/
├── src/shiftplan/
├── tests/                       (без reports/ и без README, если содержимое перенесено)
└── web/                         (без README, если содержимое перенесено)
```

---

## 9. Финальная приёмка (чек-лист)

- [ ] WP0: baseline зафиксирован, ветка создана.
- [ ] WP1: `lns` удалён из `core/config.py`, `health.py`, тестов, `docs/API.md`, `docs/ARCHITECTURE.md`, `pyproject.toml`; `/api/health` отдаёт ровно swgi/hgs; `grep` чист.
- [ ] WP2: единая таксономия причин; `normalize_reason`; `REASON_EFFECTS`; `build_edge_policy` учитывает `reason`; `compare.py` отдаёт `planned_edge_id`; preview-эндпоинт; тесты.
- [ ] WP2: пример `analytics_truck_detour.json` + тест «самосвал поехал по другой дороге».
- [ ] WP2: `edge_policy` применяется к `/api/plans/build` (swgi/hgs) и `/api/plan`; candidate не активен; `edge_policy_applied` в ответе.
- [ ] WP2: `services/demo.py` применяет `travel_multiplier`, `priority_multiplier`, `skip_service` по карте edge ID; без политики — байтово прежний.
- [ ] WP3: SPA показывает «до/после», примеры, кнопку «Утвердить и применить»; политика сохраняется и передаётся в следующий план; тесты.
- [ ] WP4: удалены `.orchestration/`, `docs/legacy/`, исторические MD, дубли; `docs/README.md` и `README.md` актуальны; мёртвый код/настройки удалены; `docs-check` зелёный.
- [ ] WP5: полный прогон раздела 5 зелёный (0 failed, coverage ≥ 64 %, e2e 14/14 или skip); живой сервер smoke.
- [ ] WP6: Qwen-ревью выполнено по всем пакетам; S1/S2 закрыты; финальный отчёт содержит findings и статусы.
- [ ] C++ не тронут; `git diff --stat -- native/hgs` пустой.
- [ ] Нет новых секретов; `secrets_check` чист.
- [ ] Нет случайных изменений в `data/` и golden-примерах.

---

## 10. Формат отчёта исполнителя

После каждого пакета:

```text
## WP<N> — <название>
Изменено: <файлы>
Проверено:
  <команда> → <результат>
Qwen-ревью: <finding'и / статус>
Отклонения от ТЗ: <если есть, почему>
Осталось: <если есть>
```

Финальный отчёт:

1. Краткое резюме (3–5 предложений).
2. Таблица гейтов: команда → результат → да/нет.
3. Что удалено/слито в документации.
4. Что изменено в аналитике (причины, формулы, карта edge ID, пример «самосвал»).
5. Qwen findings: severity → статус (fixed/rejected/deferred).
6. Известные ограничения и следующий шаг.

---

## 11. Критерий приёмки итерации

Итерация принята, если одновременно:

- LNS отсутствует, health отдаёт 2 движка, тесты зелёные;
- оператор отмечает причину → preview показывает изменение весов → политику можно утвердить → следующий план её учитывает;
- есть воспроизводимый пример «самосвал поехал по другой дороге»;
- репозиторий очищен от исторических MD/дублей/мёртвого кода, `docs-check` зелёный;
- полный набор гейтов зелёный, живой сервер отвечает;
- Qwen-ревью проведено, S1/S2 закрыты;
- C++ не изменён.
