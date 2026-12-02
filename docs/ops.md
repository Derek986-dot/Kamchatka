# Запуск и эксплуатация

Сервис не требует внешних зависимостей (только стандартная библиотека Python)
и запускается из пакета `src/kamchatka`.

## Локальный запуск без Docker

Требуется Python 3.11+.

```sh
PYTHONPATH=src python -m kamchatka.api
```

По умолчанию сервер слушает `127.0.0.1:8000` и загружает карту
`data/input/khabarovsk.geojson`.

Флаги `kamchatka.api`:

| Флаг | По умолчанию | Назначение |
|---|---|---|
| `--host` | `127.0.0.1` | адрес, на котором слушает сервер |
| `--port` | `8000` | порт |
| `--map` | `data/input/khabarovsk.geojson` | путь к GeoJSON-карте |
| `--max-states` | без ограничения | предел состояний в поиске маршрута |

Тесты и линтер (dev-зависимости из extra `dev`):

```sh
python -m pytest -q
python -m ruff check .
```

## Запуск в Docker

Сборка образа (базовый образ `python:3.12-slim`, PyVRP в образ не
устанавливается):

```sh
docker build -t kamchatka-backend .
```

Запуск через Compose:

```sh
docker compose up --build
```

Сервис `backend` публикует порт `8000`, монтирует `./data` в `/app/data`
(карты сохраняются между перезапусками), имеет политику перезапуска
`unless-stopped` и healthcheck по `http://127.0.0.1:8000/` (через `urllib`,
без `curl`). Фоновый режим: `docker compose up -d --build`; остановка:
`docker compose down`.

Без Compose:

```sh
docker run --rm -p 8000:8000 -v "$(pwd)/data:/app/data" kamchatka-backend
```

Проверка состояния контейнера: `docker inspect --format '{{.State.Health.Status}}' <container>`.

## Эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/` | статическая страница планировщика (`/index.html`, `/static/app.css`, `/static/app.js` — те же ассеты) |
| GET | `/api/profiles` | доступные профили транспорта |
| GET | `/api/map` | GeoJSON текущей карты |
| POST | `/api/route` | расчёт маршрута (JSON-тело запроса) |
| POST | `/api/fleet/plan` | планирование парка; требует extra `hgs` (PyVRP), в Docker-образе недоступен |

## Другая карта (`--map`)

Локально:

```sh
PYTHONPATH=src python -m kamchatka.api --map data/input/other.geojson
```

В Docker положите карту в `./data/input` (каталог смонтирован) и переопределите
команду:

```sh
docker compose run --rm backend \
  python -m kamchatka.api --host 0.0.0.0 --port 8000 --map /app/data/input/other.geojson
```

Через `docker run` команда передаётся после имени образа:

```sh
docker run --rm -p 8000:8000 -v "$(pwd)/data:/app/data" kamchatka-backend \
  python -m kamchatka.api --host 0.0.0.0 --port 8000 --map /app/data/input/other.geojson
```
