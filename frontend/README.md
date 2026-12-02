# Kamchatka frontend (stage 7 shell)

Каркас фронтенда из этапа 7 руководства: карта MapLibre, боковая панель-мастер
с шагами 1–6 (шаги 2–6 пока заглушки) и индикатор связи с backend.

Стек: Vite + React + TypeScript + Tailwind CSS + MapLibre GL JS + Zustand.

## Запуск

Сначала поднимите backend из корня репозитория:

```sh
PYTHONPATH=src .venv/Scripts/python.exe -m kamchatka.api
```

Backend слушает `http://127.0.0.1:8000`. Затем в отдельном терминале:

```sh
cd frontend
npm install
npm run dev
```

Откройте `http://localhost:5173`.

Другие команды:

- `npm run build` — проверка типов и production-сборка в `dist/`;
- `npm run preview` — локальный просмотр собранной версии.

## Прокси

В `vite.config.ts` настроен dev-прокси: все запросы `/api/*` уходят на
`http://127.0.0.1:8000`. Поэтому фронтенд обращается к своему origin и CORS не
нужен. Если backend не запущен, внизу панели будет красное
«backend: нет связи».

## Используемые эндпоинты

Проверено по `src/kamchatka/api.py`:

- `GET /api/profiles` — список профилей машин
  (`{ id, name, service_speed_kmh, transit_speed_kmh }[]`);
- `GET /api/map` — дороги снимка карты
  (`{ map_sha256, center, bbox, ways: [{ way_id, vertices }] }`);
- `POST /api/route` — кратчайший маршрут между двумя вершинами
  (тело `{ profile_id, start: { way_id, vertex_index }, finish: { way_id, vertex_index } }`;
  ответ `{ status: "complete", distance_m, duration_s, coordinates }` или
  `{ status: "no_route" }`).

Индикатор связи использует `/api/profiles`, потому что эндпоинта `/health`
в текущем backend нет.

## Структура

```
src/
  api/client.ts        типизированные запросы к backend, класс ApiError
  components/Sidebar.tsx   мастер шагов 1–6 + статус backend
  components/VehicleType.ts TypeScript-интерфейс типа машины
  map/MapView.tsx      карта MapLibre, подложка OSM, слой дорог
  store/scenario.ts    Zustand-хранилище ScenarioState
```

## Известные допущения

- `MapWay.slope` не отдаётся текущим backend; если поле появится, слой дорог
  раскрасится по уклону, иначе линии рисуются одним цветом.
- Интерфейс `SolveResult` в `store/scenario.ts` — заготовка под будущий экран
  результата; эндпоинта расчёта сценария в backend пока нет.
