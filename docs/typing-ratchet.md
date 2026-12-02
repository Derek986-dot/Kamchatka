# Ratchet: типизация и линт

Стартовая конфигурация намеренно мягкая для legacy-кода. Цель — снимать по
одному исключению за изменение, не ломая сборку. Для каждого пункта: что
снимаем, где оно задано, что нужно сделать.

## mypy

Исключения заданы в `pyproject.toml`, `[[tool.mypy.overrides]]`. Strict уже
включён для `shiftplan.core.*` и `shiftplan.api.*`; остальные модули пока идут
с `ignore_errors`.

### Фактические `ignore_errors` (из `pyproject.toml`)

Одна строка на модуль — ровно как в `[[tool.mypy.overrides]]` (T7.3). Этот
список и есть ratchet: за PR снимается один пункт.

- `shiftplan.domain.*` — `ignore_errors = true`
- `shiftplan.engines.*` — `ignore_errors = true`
- `shiftplan.services.*` — `ignore_errors = true`
- `shiftplan.analytics.*` — `ignore_errors = true`
- `shiftplan.simulator.*` — `ignore_errors = true`
- `shiftplan.plan` — `ignore_errors = true`
- `shiftplan.cli` — `ignore_errors = true`

Strict (`strict = true`, не `ignore_errors`): `shiftplan.api.*`,
`shiftplan.core.*`.

Порядок снятия `ignore_errors` (по одному модулю за PR, начиная с простого):

- [ ] `shiftplan.domain.model` — модели данных, аннотировать поля и функции.
- [ ] `shiftplan.domain.router` — граф и маршрутизация.
- [ ] `shiftplan.domain.loading` — планирование погрузки.
- [ ] `shiftplan.domain.policy` — калибровка/политики.
- [ ] `shiftplan.domain.quality` — метрики качества.
- [ ] `shiftplan.domain.plows` — построение задач.
- [ ] `shiftplan.domain.city_graph`, `city_map`, `snapshot`.
- [ ] `shiftplan.engines.hgs_cpp` — адаптер HGS.
- [ ] `shiftplan.services.excel`, `shiftplan.simulator.demo`.
- [ ] `shiftplan.analytics.*` — GPS, калибровка, веб-дашборд, workflow.
- [ ] `shiftplan.simulator.*`.
- [ ] `shiftplan.plan`, `shiftplan.cli`.

После снятия всех — убрать блок `ignore_errors` целиком.

## ruff

Правила: `E,F,I,B,UP,SIM,S`. Глобально отключён только `E501` (длину строки
держит форматтер). Все прочие исключения — точечные `per-file-ignores` для
legacy-кода в `pyproject.toml`. Новый код (`core`, `api`) линтуется полностью.

Снимать по мере рефакторинга файлов:

- [ ] `src/shiftplan/simulator/**` — E741, E702, SIM115 и пр.
- [ ] `src/shiftplan/analytics/**` — B023, B904, S324, S608, UP031.
- [ ] `src/shiftplan/domain/**` — E741, B904, S324.
- [ ] `src/shiftplan/engines/**` — S603, SIM112.
- [ ] `src/shiftplan/services/**`.
- [ ] `src/shiftplan/plan.py` (E741), `src/shiftplan/cli.py` (B904).
- [ ] `scripts/**` и `native/hgs/tests/**` — вспомогательный код, не пакет.
- [ ] `tests/**` — после стабилизации тестов.

Отдельно: `S310`, `S311`, `S324`, `S603`, `S608` относятся к локальным
файлам, не-криптографическим хэшам и запуску собственных бинарников. При
переходе на безопасные API (или явный `usedforsecurity=False`) их можно
включать обратно.
