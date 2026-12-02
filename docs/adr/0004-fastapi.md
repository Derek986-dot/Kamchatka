# ADR-0004: FastAPI + Pydantic v2 + uvicorn (D4)

- **Статус:** принято
- **Дата:** 2026-12-02
- **Контекст задачи:** WP4, TZ §2 D4

## Контекст

Исторический HTTP-слой — самописный `http.server.ThreadingHTTPServer` в
`src/shiftplan/legacy_server.py`. Он не даёт схемы OpenAPI, типизированной
валидации и генерации клиентских типов, но по-прежнему обслуживает SPA и
`/api/*`. Требуется единый процесс на одном порту, документация `/api/docs`
и предсказуемый контракт.

## Решение

HTTP-слой переводится на FastAPI + Pydantic v2, запуск — через uvicorn.
OpenAPI отдаётся по `/api/openapi.json` и `/api/docs`; снимок схемы
проверяется задачей `poe openapi-check`. Pydantic-модели задают диапазоны
(plows 1–50, loaders 1–50, trucks 1–200, ways_per_plow 1–20, snow_cm 0–60)
и enum движков.

## Последствия

- Контрактные тесты и SPA получают сгенерированные типы вместо ручного
  разбора JSON.
- Изменение API = regenerate схемы + `poe openapi-check`; расхождение
  ломает CI.
- `legacy_server.py` удалён (W5c): единственный HTTP-слой — FastAPI, дублирования
  ручек в двух серверах больше нет.
- Актуальный HTTP-контракт — снимок `docs/openapi.json` (проверяется
  `poe openapi-check`) и `docs/API.md`.
