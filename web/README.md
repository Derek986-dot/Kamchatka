# web/ — новый SPA

React 18+ / TypeScript / Vite / Gravity UI / MapLibre GL. Дизайн и решения —
[`../docs/WEB_DESIGN.md`](../docs/WEB_DESIGN.md).

## Запуск

```bat
cd web
npm install
npm run dev
:: http://127.0.0.1:5173 (API проксируется на 127.0.0.1:8080)
```

Backend:

```bat
python backend/api/server.py --port 8080 --engine swgi
```

Сборка:

```bat
npm run build
:: dist/ — статика SPA; backend отдаёт её с / (если dist собран, он приоритетнее frontend/)
```

`backend/api/server.py` раздаёт `web/dist`, если он собран (`GET /` и любые
файлы SPA), и падает обратно на `frontend/`, если нет. То есть прод-показ —
это `npm run build` + обычный запуск backend на 8080, без отдельного сервера.
Dev-режим по-прежнему на vite с прокси `/api` и `/data` на backend.

Dev-сервер слушает `127.0.0.1:5173` (`strictPort`, порт занят — vite падает, а
не уезжает на 5174). Адрес backend для прокси переопределяется
`VITE_API_TARGET=http://127.0.0.1:8090`.

## Что уже есть

- две вкладки: «Планировщик» и «Аналитика»;
- сворачиваемая левая панель;
- карта MapLibre с подложкой OSM (локальный кэш `/api/tiles/`), демо-маршрутами
  и синхронизацией с таймлайном;
- кнопка «Схема/OSM» переключает подложку; предзагрузка тайлов:
  `python scripts/fetch_tiles.py --zoom-max 14 --yes` (кэш в `data/tiles/`,
  в git не попадает);
- таймлайн: ось времени, строки машин, выбор времени/машины, инспектор;
- панели-заготовки под подрядчика, регион, снег, экспорт и GPS/девиации;
- индикатор backend через `GET /api/health`.

Демо-данные лежат в `src/demo.ts` и будут заменены ответами API на этапах
W2–W4.
