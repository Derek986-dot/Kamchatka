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
:: dist/ — отдаётся backend'ом на / (интеграция в WEB-17)
```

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
