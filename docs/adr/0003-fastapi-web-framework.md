# ADR-0003: FastAPI + Pydantic v2 + uvicorn (D4)

- **Статус:** принято
- **Дата:** 2026-12-02
- **Контекст задачи:** WP4, TZ §2 D4

## Контекст

Текущий API — самописный `http.server.ThreadingHTTPServer` на стандартной
библиотеке. Он не даёт схемы OpenAPI, типизированной валидации и удобной
разработки. Требуется единый процесс на одном порту, документация `/api/docs`
и генерация типов для SPA.

## Решение

Перевести HTTP-слой на FastAPI + Pydantic v2, запуск через uvicorn. OpenAPI
отдаётся по `/api/openapi.json` и `/api/docs`, снимок коммитится в
`docs/openapi.json` и проверяется `poe openapi-check`.

## Последствия

- Pydantic-модели задают диапазоны (plows 1–50, loaders 1–50, trucks 1–200,
  ways_per_plow 1–20, snow_cm 0–60) и enum движков.
- Старый `legacy_server.py` временный: удаляется в T4.7 после переноса всех
  контрактных тестов.
- SPA получает сгенерированные типы (`web/src/api/generated.ts`).
- Требуется дисциплина версионирования схемы: изменение API = regenerate +
  commit `docs/openapi.json`.
