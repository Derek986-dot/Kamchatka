# Прогон ТЗ «Guide (RU, for humans).docx» — статус и план

Репозиторий развивается как ядро `src/kamchatka/`, а не `backend/app` из гайда.
Ниже — карта этапов ТЗ к факту, проверки окружения и сознательные ограничения.

## Окружения (проверено)

| Окружение | Python | PyVRP | Назначение | Итог тестов |
|---|---|---|---|---|
| `.venv` | 3.15.2 | нет | базовый запуск, маршруты, API, экспорт | 515 passed, 23 skipped |
| `kamchatka-pyvrp0122` | 3.12.10 | 0.12.2 | HGS (режимы A/B), кластеры | 535 passed, 3 skipped |

PyVRP 0.12.2 не имеет колеса под Python 3.15, поэтому HGS-часть проверяется в
отдельном окружении Python 3.12 (`pip install -e ".[hgs]"`). Docker в этой
среде отсутствует — образ собирается, но не проверялся локально.

## Карта этапов

| Этап ТЗ | Статус | Где |
|---|---|---|
| 0 Схема/импорт/валидатор | Готово | `loader.py`, `config.py`, `fields.py` |
| 0б Каркас `/health` | Готово | `api.py` (`GET /health`) |
| 1 Граф (oneway, уклоны, острова) | Готово | `graph.py`, `model.py` |
| 2 Задачи уборки | Готово | `exact.Task`, `fields.py` |
| 3 Ядро режим A (HGS) | Готово | `exact.py`, `hgs.py` |
| 4 Базы/типы/уклон/makespan | Готово | `hgs.py` (makespan, профили, несколько баз) |
| 5 Режим B (вывоз) | Готово | `removal.py` (порции/рейсы), `haul.py` (PyVRP reload) |
| 6 API + очередь | Готово | `api.py`, `jobs.py` |
| 7 Фронтенд | Готово | `frontend/` (React+Vite+TS+MapLibre), собирается |
| 8 Экспорт/сценарии/Docker | Готово | `export/`, `Dockerfile`, `docker-compose.yml`, `docs/ops.md` |
| 9 Производительность/кластеры | Модуль готов | `cluster.py`, `scripts/make_synthetic_city.py`, `scripts/benchmark.py` |

## Эндпоинты API

`GET /health`, `GET /api/profiles`, `GET /api/map`, `POST /api/route`,
`POST /api/fleet/plan`, `POST /api/haul`, `POST /api/jobs`,
`GET /api/jobs/{id}`, `POST /api/jobs/{id}/cancel`, `POST /api/export`.

`POST /api/haul` (режим B) принимает `map_sha256`, `depot`, `piles[]`,
`dumps[]`, `trucks[]`, `seed`, `max_reloads`; возвращает рейсы и KPI. Без
PyVRP эндпоинт отвечает `501 hgs_unavailable`, как и `POST /api/fleet/plan`.

## Приёмка

`tests/test_acceptance.py` собирает выполнимые критерии §8 гайда: health,
старт/финиш маршрута, запрет движения против oneway, форматы экспорта,
job → done, повторяемость и вместимость кузова в режиме B.

## Сознательные ограничения (не блокеры этапов)

- API stateless single-route MVP: сценарии и БД (`projects`/`scenarios`/`jobs`/
  `results` в SQLite) не реализованы как персистентное хранилище — очередь
  заданий живёт в памяти процесса.
- `cluster.py` и скрипты замеров готовы и протестированы, но **не встроены** в
  API: текущий расчёт — одиночный маршрут/план, кластеризация нужна для
  карт с 5 000–20 000 задач и запускается отдельными скриптами.
- Режим A+B подряд (сначала валы, потом вывоз) не автоматизирован — это два
  отдельных расчёта по замыслу гайда.
- Пропуск необязательных задач со штрафом и мультимашинные сценарии с
  сохранением/сравнением живут в ядре (`hgs.py`), но не в браузерном MVP.
- Docker-сборка не проверена из-за отсутствия Docker.

## Цикл ревью
DeepSeek реализует → Qwen ревьюит → DeepSeek правит → Qwen перепроверяет.
