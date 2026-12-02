# W2 — SPA features (WP6: T6.2, T6.3, T6.4, T6.5, T6.6)

Ты кодер. Работай только в главном checkout:

```
C:\Users\Kaban4ick\projects\Kamchatka
```

Не используй `.worktrees/`. Не запускай `git commit/push/checkout`. Не трогай `main`.
Читай точный текст задач: `.orchestration/TZ.txt` → `T6.2`–`T6.6`, а также `F-04`, `F-05`,
`F-22`, `F-23`, `F-24`, `F-25`, `F-26`, `F-35`.

## Окружение

* Windows, `sh` (Git Bash). Node/npm в `web/` (уже `npm ci` сделан ранее, `web/dist` есть).
* Python-часть вне scope. Сервер (`poe run`) отдаёт `web/dist` — его не меняешь.
* Если нужен `docs/openapi.json` для T6.2, а его ещё нет — оставь ручные типы с
  `// TODO(openapi)` и напиши об этом в отчёте. Не блокируйся.

## Write-scope

Разрешено:
* `web/**` (исходники, `package.json`, `package-lock.json`, конфиги, тесты)
* `docs/legacy-parity.md` (новый)

Запрещено: `tests/e2e/**` (это поток W1), `src/**`, `pyproject.toml`, `data/**`,
корневой `README.md`, **удаление `frontend/`** (сделает оркестратор в W5c).

## Задачи

1. **T6.3 — селектор движков.** В `web/src/pages/PlannerPanel.tsx` удали
   `PRODUCT_ENGINE = "swgi"` (строка ~33) и его использования (~81, 125, 149).
   Панель грузит `/api/health` (`fetchHealth` уже есть в `web/src/api.ts`), строит
   `<select>` только из доступных движков: `available: true` — enabled, недоступные —
   disabled с причиной; по умолчанию `default_engine`; выбранный движок уходит в запрос.
   Лейбл результата Excel показывает `plan.engine` из ответа, не хардкод "HGS".
2. **T6.4 — таймауты/ошибки/отмена.** `web/src/api.ts` уже использует `AbortController`
   и `TIMEOUTS` — проверь и сохрани. Добавь в UI кнопку **Cancel** во время build/import
   (пробрасывай `AbortController.signal`). Ошибки — тост с `error.message` и
   `request_id` (копируемым). `analytics: null` (HGS district) — скрыть панель аналитики
   с пояснением. Никаких молчаливых `null`/`[]`.
3. **T6.6 — ESLint.** Плоский конфиг (`eslint.config.js`) с `typescript-eslint` и
   `eslint-plugin-react-hooks`; скрипт `"lint": "eslint src --max-warnings 0"`;
   добавь devDependencies, поставь (`npm install`), почини находки механически.
4. **T6.5 — parity.** Создай `docs/legacy-parity.md`: таблица легаси-возможностей
   (`/api/health`, `/api/maps`, `/api/examples`, `/api/plan`, `/api/city/adapt`;
   страницы `index.html`, `city-map.html`) → эквивалент в SPA или `DROPPED` + причина.
   **Не удаляй `frontend/`** — только документ.
5. **T6.2 (частично).** Если `docs/openapi.json` существует — добавь `openapi-typescript`
   и `npm run gen:api` → `web/src/api/generated.ts`, замени ручные типы. Иначе — TODO.

## Правила

* Не `any`/`@ts-ignore` ради тишины; чини типы.
* Не хардкодь имена движков/порты/пути API.
* `npm run build` = `tsc --noEmit && vite build` — сохранить.
* Стиль коммита не нужен (коммитит оркестратор).

## Приёмка (обязательно выполнить и приложить вывод)

```sh
cd web
npm run build
npm test
npx eslint src --max-warnings 0   # после появления конфига
```

Финальный отчёт: что сделано, вывод команд, изменённые файлы, что осталось/отклонения.

