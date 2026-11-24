# RELEASE — версия, запуск, чеклист

Документ для `WEB-12`: воспроизводимый запуск одной командой и формальный релиз.
Версия продукта — **одна** и живёт в двух синхронных местах:

| Место | Что | Кто читает |
|---|---|---|
| `backend/shiftplan/pyproject.toml` → `[project] version` | версия пакета | pip, сборка |
| `backend/shiftplan/shiftplan/__init__.py` → `__version__` | версия кода | `GET /api/health` → `api_version` |

Синхронность проверяет тест
`backend/shiftplan/tests/test_version.py`; расхождение — красный тест.
`backend/api/server.py` больше не хранит свою константу: `API_VERSION` берётся
из `shiftplan.__version__`.

## Быстрый старт (одна команда)

Нужен Python 3.10+ (рекомендуется 3.12). Из корня репозитория:

```bat
pip install -e "backend/shiftplan[test]"
python backend/api/server.py --port 8080
:: открыть http://127.0.0.1:8080/
```

Проверка, что сервер поднялся и версия совпадает:

```bat
curl -s http://127.0.0.1:8080/api/health
:: {"status":"ok","api_version":"0.1.0",...}
```

## Чеклист релиза

Проходить сверху вниз; каждый пункт — команда и ожидаемый результат.

1. **Чистое окружение.**
   ```bat
   python -m venv .venv-release
   .venv-release\Scripts\activate
   pip install -e "backend/shiftplan[test]"
   ```
   Ожидаемо: установка без ошибок, `python -c "import shiftplan; print(shiftplan.__version__)"` печатает версию.

2. **Тесты backend (без HGS).**
   ```bat
   cd backend\shiftplan
   python -m pytest tests -q -m "not requires_hgs"
   ```
   Ожидаемо: `0 failed, 0 errors`; `requires_hgs`-тесты пропущены. HGS не обязателен
   для релиза: API по умолчанию считает SWGI.

3. **Тесты frontend.**
   ```bat
   cd frontend
   node test/smoke.js
   node test/api-smoke.js
   node test/dom-static.js
   node test/dom-smoke.js
   node test/a11y-static.js
   node test/city-map-static.js
   node test/city-map-performance.js
   ```
   Ожидаемо: все семь — exit 0, «ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ».

4. **API.**
   ```bat
   python backend/api/server.py --port 8080
   curl -s http://127.0.0.1:8080/api/health
   curl -s -X POST http://127.0.0.1:8080/api/plan -H "content-type: application/json" ^
     -d "{\"input_path\":\"input.json\",\"engine\":\"swgi\"}"
   ```
   Ожидаемо: `health.status == "ok"`, `api_version` равен версии из
   `pyproject.toml`; `plan` возвращает `metrics.total.windrows > 0`.
   Тело — обёртка `{"input": …}` или `{"input_path": …}`, а не сам `input.json`
   (иначе `400`).

5. **City → plan → snapshot.**
   ```bat
   python backend\city_map.py data\maps\graph_city_data.js ^
     data\examples\city_map_scenario_smoke.json out\input_city.json ^
     --signals data\maps\signals_osm.js --diag out\diag.json
   cd backend\shiftplan
   python -m shiftplan.cli ..\..\out\input_city.json out\plan_city.json --engine swgi
   ```
   Ожидаемо: `nodes=39023 edges=81508 required=24`, `signals: matched=95`,
   `dropped zero-length: 2`; план содержит валы и события дорог.
   Snapshot требует `meta.scale_start_utc` во входе (см. `MAP-04`).

6. **Сканирование секретов.**
   ```bat
   git grep -n -I -E "(ghp_|github_pat_|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY)"
   ```
   Ожидаемо: пусто. Ключ Polza и прочие секреты — задача `WEB-07`.

7. **Тег и релизные заметки.**
   ```bat
   git checkout main
   git merge --no-ff <release-branch>
   git tag -a v0.1.0 -m "Снегоплан 0.1.0"
   git push origin main --tags
   ```
   После пуша: `gh release create v0.1.0 --title "Снегоплан 0.1.0" --notes-file docs/RELEASE.md`
   (или короткие notes из раздела ниже).

## v0.1.0 — что умеет

- **Планирование смены** (SWGI по умолчанию, HGS — при собранном бинарнике):
  маршруты плугов, валы, погрузка, карусель самосвалов, метрики и таймлайны.
- **Городской граф**: адаптер `graph_city_data.js` (39 023 узла / 81 510 дуг,
  2 дуги без длины отбрасываются), схема `city-graph/1` с валидатором и
  адресными ошибками, полилинии рёбер в плане и валах.
- **Светофоры**: `--signals` из `signals_osm.js`/`signals_ksodd.js`, привязка к
  узлам в радиусе 25 м, задержка в маршруте, диагностика unmatched/duplicates.
- **Снимок плана** `shiftplan-snapshot-store/1`: самодостаточный граф с
  геометрией и `graph.schema_version`, версии назначений, перевыдача.
- **Аналитика**: GPS-матчинг, сравнение план/факт, покрытие смены, операторский
  цикл разбора и калибровки (workflow), политика рёбер.
- **HTTP API** `backend/api/server.py` и статический фронтенд (диспетчерская +
  city-map).

## Ограничения 0.1.0

- API — локальный пилот без авторизации; не выставлять в интернет (`WEB-08`).
- HGS не входит в релиз: нужен `cmake`/MSVC и отдельная сборка.
- Excel не сохраняет `calibration_profile` (F-07).
- Городской сценарий выпускает snapshot только с `meta.scale_start_utc` (F-05 /
  `MAP-04`).
- Большой граф (~52 МБ) лежит в репозитории как есть (`MAP-09`).

## Как выпускать следующую версию

1. Поднять `version` в `pyproject.toml` и `__version__` в `shiftplan/__init__.py`
   одним коммитом.
2. Обновить раздел «что умеет» ниже и `CHANGELOG`-абзац в этом файле.
3. Прогнать чеклист выше.
4. Тег `vX.Y.Z` на `main`, релизные заметки — из этого файла.
