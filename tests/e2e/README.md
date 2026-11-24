# Browser scenarios

Smoke-прогон реального UI через DevTools Protocol. Скрипт сам поднимает
headless Chromium/Edge, поэтому не нужен Selenium/Playwright.

## Требования

1. Backend: `py -3 backend/api/server.py --port 8080`
2. Vite: `cd web && npm run dev` (по умолчанию `http://127.0.0.1:5173/`)
3. Edge или Chrome. По умолчанию ищется:
   - `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`
   - `C:\Program Files\Google\Chrome\Application\chrome.exe`
   - `/usr/bin/google-chrome`, `/usr/bin/chromium`

## Запуск

```bat
node tests/e2e/browser_scenarios.cjs
```

Переопределение путей:

```bat
set APP_URL=http://127.0.0.1:5173/
set BROWSER_BIN=C:\Program Files\Google\Chrome\Application\chrome.exe
node tests/e2e/browser_scenarios.cjs
```

Код выхода `1`, если хотя бы одна проверка упала.

## Что проверяется

| Шаг | Ожидание |
|---|---|
| Старт | 0 маршрутов, «Запуск» disabled, 3 подрядчика |
| Расчёт МУП (8 см) | 11 машин, маршруты отрисованы, сообщение `ok` |
| bbox `min > max` | сообщение «Проверьте bbox», класс `err`, без падения |
| Дорсервис | подсказка района обновилась, 9 машин |
| Снегов | 6 машин |
| Снег 60 см (МУП) | 11 машин, маршрутов больше, сообщение «Снег 60 см» |
| Плейбек | часы уходят с `00:00` |
| Консоль | нет `console.error` и необработанных исключений |

Скрипт печатает `PASS/FAIL` по каждому пункту и итог `N/M checks passed`.
