# Как контрибьютить в Снегоплан

Коротко: задачи — в issues (`MAP-xx` / `ALG-xx` / `WEB-xx`), работа — в feature-
ветке, слияние — через pull request с зелёным CI. Правила продукта, роли и
DoR/DoD — [`docs/product/README.md`](docs/product/README.md); что за продукт и
сценарии — [`docs/PRODUCT.md`](docs/PRODUCT.md).

## 1. Ветки

| Ветка | Смысл | Кто пушит |
|---|---|---|
| `main` | релизное состояние; тэги версий; интеграция треков | через PR |
| `feat/<ID>-<slug>` | новая функциональность, напр. `feat/WEB-15-operator-dashboard` | автор задачи |
| `fix/<ID>-<slug>` | исправление дефекта, напр. `fix/MAP-05-polyline` | автор задачи |
| `docs/<ID>-<slug>` | документация | автор задачи |

Правила:

- одна задача = одна ветка = один PR;
- ветку создаём от актуального `main`;
- `main` не пушим напрямую и не переписываем историю;
- перед PR подтягиваем базу: `git fetch origin && git rebase origin/main`.

> Историческая ветка `algorithm` больше не существует: вся работа уже в `main`.
> CI (`.github/workflows/ci.yml`) запускается на `main`, `feature/**`,
> `feat/**`, `fix/**`, `chore/**`, `docs/**`, `integration/**` и на всех PR.

Защита `main` (ruleset) включается, когда репозиторий станет public или будет
оформлен GitHub Pro — до этого правило «не пушить в main» действует по
договорённости.

## 2. Коммиты

Conventional Commits, английский тип, русское или английское описание:

```text
<type>(<scope>): <короткое описание>

<тело: что и зачем, при необходимости>
Refs: #12
```

`type`: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `perf`.

`scope` — по папке/треку: `algorithm`, `map`, `web`, `api`, `analytics`,
`hgs`, `docs`.

Примеры из истории:

```text
feat(analytics): operator review -> calibration workflow + coverage
fix(algorithm): harden inputs, align engines, add stress/bench tools
ci: pick real hgs binary instead of cmake .recipe (ALG-08)
```

Требования:

- в сообщении или теле — ссылка на issue (`Refs: #<N>` или `(<ID>)`);
- не смешивать в одном коммите несвязанные изменения;
- не коммитить секреты, `out/`, `*.egg-info`, `__pycache__`.

## 3. Перед PR (DoR/DoD кратко)

- [ ] задача имеет acceptance-критерии и не заблокирована;
- [ ] код собирается/запускается локально;
- [ ] тесты зелёные (см. §4);
- [ ] документация/контракт обновлены (`docs/API.md`, `data/README.md`,
      `backend/README.md` — если менялись форматы);
- [ ] в PR есть «как проверить» и ссылка на issue;
- [ ] нет секретов и больших производных файлов.

## 4. Проверки

Backend (из корня):

```bat
pip install -e "backend/shiftplan[test]"
cd backend\shiftplan
python -m pytest tests -q -m "not requires_hgs"
```

С собранным HGS — полный прогон `python -m pytest tests -q`. Без HGS
HGS-зависимые тесты должны skip, а не падать.

Frontend:

```bat
cd frontend
node --check js\util.js
node test\smoke.js
node test\api-smoke.js
node test\dom-static.js
node test\dom-smoke.js
```

City/API smoke:

```bat
python backend\city_map.py data\maps\graph_city_data.js ^
  data\examples\city_map_scenario_smoke.json out\input_city.json
cd backend\shiftplan
python -m shiftplan.cli ..\..\out\input_city.json out\plan_city.json --engine swgi
```

CI (`.github/workflows/ci.yml`) гоняет то же на Windows и Linux; PR не мёржат с
красным CI.

## 5. Стиль кода

- Python — stdlib-first, PEP 8, типы в новых публичных функциях; не тащить
  зависимости без необходимости.
- JS — обычный ES5-совместимый браузерный код, без сборки и CDN.
- Не менять формат `input.json` / `plan.json` / snapshot без обновления
  контракта и тестов.
- Логика — в backend, UI не считает маршруты и не ходит по файловым путям
  (см. `docs/API.md`).

## 6. Секреты

- Ключ Polza хранится только в env-переменной `POLZA_API_KEY`; в конфиге —
  `{env:POLZA_API_KEY}`.
- `.env`, `*.pem`, `*.key` — в `.gitignore`; не добавлять в коммиты.
- Если секрет попал в историю — отозвать ключ, а не «замазывать» коммит.

## 7. Вопросы

Открывайте issue с метками `track::*`, `prio::*`, `type::*` (таксономия —
[`docs/product/labels.md`](docs/product/labels.md)) или спрашивайте в PR.
