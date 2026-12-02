# W4 — HGS quality / district config (T2.7 python, T2.12)

Ты кодер. Работай только в главном checkout:

```
C:\Users\Kaban4ick\projects\Kamchatka
```

Не используй `.worktrees/`. Не запускай `git commit/push/checkout`. Не трогай `main`.
Читай `.orchestration/TZ.txt` → `T2.7`, `T2.12`, `F-03`, `F-06`, `F-07`.

## Окружение

* Windows, `sh` (Git Bash). Python: `.venv/Scripts/python.exe` (3.12).
* HGS-бинарник уже собран: `native/hgs/build/hgs.exe` (не пересобирай без нужды).
* Веса objective (TZ, стр. ~253): latency 1.0, deadhead 1.0, waiting 0.5,
  overtime 1000.0, makespan 0.0.

## Write-scope

Разрешено:
* `src/shiftplan/domain/quality.py`
* `src/shiftplan/services/hgs_district.py` (новый)
* `tests/unit/test_objective.py` (новый)
* `tests/integration/test_hgs_district.py` (новый, `@pytest.mark.requires_hgs`)

Запрещено: `src/shiftplan/services/demo.py` (его трогает оркестратор), `data/**`,
`native/**`, `pyproject.toml`, `web/**`, `tests/integration/test_scenarios.py`.

## Задачи

1. **T2.7 — objective (только Python).** В `domain/quality.py` добавь
   `objective(plan, weights=None) -> ObjectiveBreakdown`, считаемый **только** по
   таймлайнам машин: latency, deadhead, wait, overtime, makespan. Даты/структура
   `ObjectiveBreakdown` — dataclass с полями компонентов и `.total`. Веса по умолчанию —
   из TZ выше. Не меняй существующие `plan_metrics`/`compare_plan_quality`.
   В `tests/unit/test_objective.py` — юнит-тесты на ручных таймлайнах (известные суммы,
   нулевой план, кастомные веса). C++ evaluate-mode **не делай** — отметь в отчёте как
   отдельную задачу для solver.
2. **T2.12 — HgsDistrictConfig (без правки demo.py).** Создай
   `services/hgs_district.py` с Pydantic-моделью `HgsDistrictConfig`:
   шаги радиуса ядра 1.5–3 км, лимит ≤450 именованных priority-1 рёбер,
   `time_limit_s=6`, `seed=1`, синтетические спецификации машин. Класс-метод
   `from_contractor(contractor: dict) -> HgsDistrictConfig` — числа машин берутся из
   `contractor` (`plows`, `loaders`, `trucks`), а не хардкодятся. В отчёте опиши, как
   `demo.py` должен это использовать (сам файл не меняешь).
   `tests/integration/test_hgs_district.py` (`requires_hgs`): собрать конфиг из
   `data/contractors.json`, при наличии бинарника прогнать один district-план и
   проверить, что `analytics` не пустой ИЛИ при отсутствии — есть диагностика
   `analytics_not_available` (см. T2.12). Если HGS недоступен — тест скипается по маркеру.

## Правила

* Публичные контракты не переименовывай. Только additive.
* Не запускай `poe demo-regen`, не меняй `data/**`.
* Не оставляй отладочных `print`.

## Приёмка (приложить вывод)

```sh
PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/unit/test_objective.py -q
PYTHONPATH=src .venv/Scripts/python.exe -m pytest -m requires_hgs tests/integration/test_hgs_district.py -q
PYTHONPATH=src .venv/Scripts/python.exe -m ruff check src/shiftplan/domain/quality.py src/shiftplan/services/hgs_district.py
```

Финальный отчёт: сделано, вывод, файлы, что осталось (C++ evaluate), отклонения.

