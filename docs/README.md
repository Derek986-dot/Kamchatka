# docs/ — документация

| Файл | Назначение |
|---|---|
| `PRODUCT.md` | продукт и кейс: проблема, роли, сценарии, критерии готовности, демо |
| `ARCHITECTURE.md` | компоненты, потоки, границы, решения, техдолг |
| `API.md` | HTTP-контракт backend'а (запросы/ответы/типы/коды) |
| `WEB_DESIGN.md` | дизайн SPA: стек, экраны, контракты, API, этапы W1…W5 |
| `RELEASE.md` | версия, чеклист релиза, заметки к `v0.1.0` |
| `PROJECT_ANALYSIS.md` | исторический аудит, дефекты F-01…F-23, backlog T-01…T-20 |
| `AUDIT_2026-11-24.md` | аудит 2026-11-24: что исправлено (56 пунктов с тестами), порядок мержа, ручная приёмка |
| `BLOCKERS.md` | ограничения окружения и сознательные отклонения от ТЗ (HGS, PyPI, mypy) |
| `typing-ratchet.md` | план поэтапного ужесточения mypy/ruff |
| `adr/` | ADR-0000 шаблон, 0001–0004 по решениям D1, D2, D4, D9 |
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
- `frontend/README.md` — старый UI, импорт/экспорт, вызов API;
- `../web/README.md` — новый SPA: запуск, сборка, текущее состояние.

Документ-истина по файловым контрактам — `legacy/CONTRACT.md`; при изменении
схемы сначала обновляйте `data/README.md`/`backend/README.md`, затем код и
тесты.
