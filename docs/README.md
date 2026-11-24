# docs/ — документация

| Файл | Назначение |
|---|---|
| `PRODUCT.md` | продукт и кейс: проблема, роли, сценарии, критерии готовности, демо |
| `ARCHITECTURE.md` | компоненты, потоки, границы, решения, техдолг |
| `API.md` | HTTP-контракт backend'а (запросы/ответы/типы/коды) |
| `RELEASE.md` | версия, чеклист релиза, заметки к `v0.1.0` |
| `PROJECT_ANALYSIS.md` | исторический аудит, дефекты F-01…F-23, backlog T-01…T-20 |
| `product/` | командный бэклог по предметам Карта/Алгоритм/Сайт, roadmap, метки, CSV для GitLab |
| `legacy/` | старые README/START_HERE/CONTRACT/CITY_MAP/ANALYTICS/WORKLOG |

Продуктовые документы (актуальный источник правды по задачам):

- `product/README.md` — правила работы, роли, DoR/DoD, GitLab/GitHub;
- `product/BACKLOG.md` — мастер-доска `MAP-xx` / `ALG-xx` / `WEB-xx`;
- `product/ROADMAP.md` — этапы M0…M7 и критерий «момент продукта»;
- `product/labels.md` — метки и milestones; `product/issues.csv` — импорт в GitLab.

Актуальные контракты папок:

- `data/README.md` — карты, сценарии, примеры, GPS, snapshot;
- `backend/README.md` — конвейер, city-адаптер, Excel, HGS, API;
- `backend/api/README.md` — запуск и ручки API;
- `frontend/README.md` — UI, импорт/экспорт, вызов API.

Документ-истина по файловым контрактам — `legacy/CONTRACT.md`; при изменении
схемы сначала обновляйте `data/README.md`/`backend/README.md`, затем код и
тесты.
