# Покрытие тестами (T7.1)

Базовая линия зафиксирована на 2026-12-02. Значение измерено командой:

```sh
python -m pytest --cov=shiftplan --cov-report=term-missing -m "not requires_hgs" -q
```

Окружение: Windows, Python 3.12.16, `pytest 9.2.0`, `pytest-cov`. HGS-тесты
(`-m requires_hgs`) в измерение не входят: 231 passed, 12 deselected.

## Итог

| Метрика | Значение |
|---|---|
| Покрытие по `shiftplan` (ветви + строки) | **65 %** |
| Политика `fail_under` | **64** (= baseline − 1) |
| Цель для `engines`, `services`, `api` | **≥ 80 %** |

`fail_under` выставляет оркестратор в `pyproject.toml`: этот документ только
фиксирует измеренную базовую линию. Дальше порог поднимается на 1–2 пункта за
PR, по мере закрытия пробелов ниже.

## По областям

| Область | Покрытие | Комментарий |
|---|---|---|
| `core` | 86.2 % | `parse_iso8601` и конфиг покрыты, не хватает ветвей ошибок |
| `domain` | 82.5 % | выше цели; основные пробелы — `quality.py` (16 %) |
| `engines` | 77.0 % | цель 80 %: адаптер HGS покрыт не полностью |
| `api` | 77.8 % | цель 80 %: ошибки/ошибки-хендлеры и health-ветки |
| `analytics` | 68.7 % | основной вклад — `web.py` (45 %) и `workflow.py` (73 %) |
| `services` | 63.7 % | цель 80 %: `hgs_district.py` = 0 % при прогоне без HGS |
| `simulator` | 19.1 % | legacy-генератор, почти не покрыт тестами |
| **Всего** | **67.3 %** | после удаления legacy-сервера (W5c) |

`services` и `engines` не дотягивают до 80 % в том числе из-за
`src/shiftplan/services/hgs_district.py`: модуль исполняется только в
HGS-прогоне, поэтому в `-m "not requires_hgs"` он даёт 0 %. После включения
HGS-тестов в общий замер (или после маркировки модуля `# pragma: no cover` для
веток, недостижимых без бинарника) процент пересчитывается.

## Где основной резерв

1. `src/shiftplan/analytics/web.py` — 45 %, самый крупный непокрытый файл
   (dashboard/HTTP-обработчики).
2. `src/shiftplan/services/hgs_district.py` — 0 % без HGS.
3. `src/shiftplan/simulator/*` — 15–35 %, legacy-генератор.
4. `src/shiftplan/domain/quality.py` — 16 %.
5. Ветви ошибок в `api/errors.py`, `api/health.py`, `core/timeutil.py`.

## Воспроизведение

```sh
"C:/Users/Kaban4ick/projects/Kamchatka/.venv/Scripts/python.exe" \
  -m pytest --cov=shiftplan --cov-report=term-missing -m "not requires_hgs" -q
```

Отчёт по областям считается по сохранённому `.coverage`:

```sh
python -m coverage report -m
```
