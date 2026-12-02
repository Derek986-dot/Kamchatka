# Browser scenarios (React SPA)

Smoke-прогон реального UI (`web/` → `web/dist`) через DevTools Protocol.
Скрипт сам поднимает headless Chromium/Edge и, если не задан `APP_URL`,
сам запускает backend — Selenium/Playwright не нужны.

## Требования

1. Браузер: Microsoft Edge или Google Chrome. По умолчанию ищется:
   - `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`
   - `C:\Program Files\Microsoft\Edge\Application\msedge.exe`
   - `C:\Program Files\Google\Chrome\Application\chrome.exe`
   - `/usr/bin/google-chrome`, `/usr/bin/chromium`
   Если браузер не найден, скрипт печатает инструкцию и выходит с кодом 1
   (это не skip).
2. Собранный SPA: `web/dist/index.html` (backend раздаёт именно его).
3. Python: `<repo>/.venv/Scripts/python.exe` (иначе берётся `python`).

## Запуск

```sh
node tests/e2e/browser_scenarios.cjs
```

Переопределение путей и внешний сервер:

```sh
BROWSER_BIN="C:\Program Files\Google\Chrome\Application\chrome.exe" \
APP_URL=http://127.0.0.1:5173/ \
node tests/e2e/browser_scenarios.cjs
```

* Без `APP_URL` скрипт выбирает свободный порт и запускает
  `python -m shiftplan.cli serve --port <port>`, ждёт `GET /api/health` 200
  (до 60 с) и гасит процесс в `finally`.
* С `APP_URL` используется указанный адрес (например, Vite dev-сервер с
  проксированием `/api`). Backend должен быть уже запущен.

Код выхода `1`, если браузер/сервер не поднялись или хотя бы одна проверка
упала. Ожидание — опрос состояния страницы по CDP с общим таймаутом
(сборка плана — до 120 с), без фиксированных `sleep`.

## Что проверяется

| Шаг | Ожидание |
|---|---|
| Загрузка | `.app`, бренд «Снегоплан», `document.readyState=complete` |
| Карта | `canvas.maplibregl-canvas` и `window.__snegoplanMap`, слой `routes-line` |
| Подрядчики | первый `<select>` в `.panel-content` содержит 3 варианта из `/api/contractors` |
| Движки | `select[aria-label="Движок планирования"]` показывает `swgi`/`hgs`, выбран `default_engine` из `/api/health` |
| Старт | `.timeline-row` = 0, кнопка «Запуск» disabled |
| Сборка | клик по «Спроектировать маршруты» → `.timeline-row` > 0, `.panel-message.ok` со «Снег … машин» |
| Маршруты | у источника `routes` есть отрисованные фичи (`map.querySourceFeatures`) |
| Плейбек | после сборки кнопка «Запуск» активна |
| Консоль | нет `console.error` и необработанных исключений (favicon игнорируется) |

Скрипт печатает `PASS/FAIL` по каждому пункту и итог `N/M checks passed`.

Сценарий «Отменить расчёт» намеренно не включён: демо-сборка `swgi`
завершается слишком быстро, чтобы стабильно поймать промежуточное состояние
`Отменить расчёт`.
