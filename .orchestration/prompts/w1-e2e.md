# W1 — SPA browser e2e (T6.7)

Ты кодер. Работай только в главном checkout:

```
C:\Users\Kaban4ick\projects\Kamchatka
```

Не используй `.worktrees/`. Не запускай `git commit/push/checkout`. Не трогай `main`.
Читай `.orchestration/TZ.txt` → `T6.7`, `F-42`.

## Окружение

* Windows, `sh` (Git Bash). Node v26 (есть глобальный `WebSocket`).
* SPA уже собран: `web/dist/index.html` есть. `poe run` = `python -m shiftplan.cli serve`,
  отдаёт `web/dist` и `/api/*` (пока legacy_server). Порт по умолчанию 8080.
* Edge: `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`.
* Python: `.venv/Scripts/python.exe` (3.12).
* **Сейчас** `tests/e2e/browser_scenarios.cjs` написан под старый `frontend/` (селекторы
  `.panel-content`, `.bbox-grid`, 11/9/6 машин) — он падает на SPA. Его надо переписать.

## Write-scope

Разрешено: `tests/e2e/**` (в первую очередь `browser_scenarios.cjs`, при необходимости README).
Запрещено: `web/**`, `src/**`, `pyproject.toml`, `data/**`, `frontend/**`.

## Задачи

Переписать `tests/e2e/browser_scenarios.cjs` под **React SPA**:

1. **Браузер обязателен.** Найти Edge/Chrome из списка кандидатов (включая
   `BROWSER_BIN`). Если не найден — напечатать инструкцию по установке и выйти с
   кодом 1 (не skip).
2. **Сервер.** Если задан `APP_URL` — использовать его. Иначе выбрать свободный порт,
   поднять сервер: при наличии `<repo>/.venv/Scripts/python.exe` — им, иначе `python`,
   аргументы `-m shiftplan.cli serve --port <port>`; дождаться `GET /api/health` 200
   (таймаут ~60 с); в `finally` убить процесс.
3. **CDP.** Запустить headless-браузер, подключиться по WebSocket, включить
   `Runtime`/`Page`, навигировать на URL, собирать `Runtime.exceptionThrown` и
   `console.error` (игнорировать `favicon`).
4. **Сценарии** (сначала прочитай `web/src/App.tsx`, `pages/PlannerPanel.tsx`,
   `pages/AnalyticsPanel.tsx`, `components/{MapView,Timeline,KpiBar}.tsx` и возьми
   **реальные** селекторы/тексты; предпочитай поиск по тексту/роли):
   * страница загрузилась, карта инициализирована (`canvas.maplibregl-canvas` или
     `window.__snegoplanMap`, если он есть);
   * селектор подрядчиков содержит варианты;
   * селектор движков показывает `swgi`/`hgs` и выбран `default_engine`;
   * нажатие кнопки сборки плана (текст вида «Спроектировать»/«Построить») даёт
     таймлайн: строки машин > 0 (селектор из кода), сообщение об успехе;
   * нет ошибок консоли.
   Опционально (если стабильно): кнопка «Отменить» во время расчёта.
5. **Ожидание — событиями**, а не фиксированными `sleep`; общий timeout с внятным FAIL.
6. Печатать `PASS/FAIL <name>` и итог `n/m checks passed`; при провале — список и exit 1.

## Приёмка (обязательно выполнить и приложить реальный вывод)

```sh
node tests/e2e/browser_scenarios.cjs
```

Если сценарий нестабилен — оставь надёжное ядро (загрузка, карта, нет ошибок консоли,
сборка даёт строки таймлайна), а нестабильные проверки убери/помечай, и объясни в отчёте.

Финальный отчёт: что сделано, вывод e2e, изменённые файлы, отклонения.

