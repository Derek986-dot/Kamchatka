# W3 — docs / quality gates (WP7–WP8 residual: T7.1, T7.3, T7.4, T7.6, T8.4, T8.5)

Ты кодер. Работай только в главном checkout:

```
C:\Users\Kaban4ick\projects\Kamchatka
```

Не используй `.worktrees/`. Не запускай `git commit/push/checkout`. Не трогай `main`.
Читай `.orchestration/TZ.txt` → `WP7`, `WP8`, `T7.1`, `T7.3`, `T7.4`, `T7.6`, `T8.4`, `T8.5`.

## Окружение

* Windows, `sh` (Git Bash). Python: `.venv/Scripts/python.exe` (3.12).
* Прогон: `"C:/Users/Kaban4ick/projects/Kamchatka/.venv/Scripts/python.exe" -m pytest ...`
* Многое из WP7/WP8 уже сделано (docs, ADR, CONTRIBUTING, CHANGELOG, `.pre-commit-config.yaml`,
  CI, secrets, docs-check). Не переписывай без нужды — дополняй.

## Write-scope

Разрешено:
* `docs/**` **кроме** `docs/algorithms/hgs*.md` и `docs/algorithms/bench-results.md`
* `CONTRIBUTING.md`, `CHANGELOG.md`
* `scripts/check_docs_refs.py`
* `tests/unit/test_timeutil_z.py`
* `.pre-commit-config.yaml`, `.github/workflows/ci.yml`

Запрещено: `README.md` (в нём правка пользователя), `pyproject.toml`, `uv.lock`,
`src/**`, `web/**`, `data/**`, `frontend/**`, `native/**`.

## Задачи

1. **docs-check.** Прогони `python scripts/check_docs_refs.py`. Почини висячие ссылки
   **в документации** (не в коде). Если offender в `src/`/`web/` — не правишь, перечисли
   в отчёте.
2. **T7.1 coverage.** Прогони
   `python -m pytest --cov=shiftplan --cov-report=term-missing -m "not requires_hgs" -q`.
   Запиши измеренный суммарный % в новый `docs/coverage.md` (базовая линия, политика
   `fail_under = baseline - 1`, цель ≥80% для engines/services/api). `pyproject.toml`
   не трогай — `fail_under` выставит оркестратор.
3. **T7.3 mypy ratchet.** Прочитай `[tool.mypy]` в `pyproject.toml`, выпиши фактические
   `ignore_errors`-override в `docs/typing-ratchet.md` (по строке на модуль). Не меняй
   конфиг.
4. **T7.4 data hygiene.** Добавь ADR `docs/adr/0006-large-data.md`: правило выбора
   (детерминированная регенерация < 60 с → gitignore+generate; иначе LFS), текущее
   состояние `data/`, `data/maps/graph_city_data.js` не трогать. Изменения
   `.gitattributes` — только опиши в отчёте.
5. **T7.6 scripts hygiene.** Инвентаризация `scripts/`: какие покрыты poe-задачами/тестами,
   какие мертвы. Запиши в `docs/BLOCKERS.md` (создай/дополни) или в отчёт. Рекомендуй
   `poe deadcode` (vulture) — не устанавливай.
6. **T8.4 release checklist.** Убедись, что `docs/release-checklist.md` содержит точные
   команды DoD из раздела 1 ТЗ; добавь пометку про бамп 0.2.0.
7. **T8.5 backlog.** Добавь колонку `status` в `docs/product/issues.csv`; отметь как
   `done` пункты, закрытые реализованными задачами (F-01, F-02, F-03, F-08, F-25, F-29,
   F-30, F-33, F-38, F-43), с короткой ссылкой на задачу. Остальное — `open`.
8. **T8.2 links.** Проверь индекс `docs/README.md`; поправь ссылки на удалённые ADR.

## Приёмка (обязательно выполнить и приложить вывод)

```sh
python scripts/check_docs_refs.py
python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml', encoding='utf-8'))"
```

Финальный отчёт: сделано, вывод команд, файлы, offenders, потребности в poe/deps, отклонения.

