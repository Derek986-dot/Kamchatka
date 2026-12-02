# Kamchatka / Снегоплан

Планирование смены снегоуборки: граф и сценарий → план колонны, GPS → факт
против плана, калибровка.

Вся документация, история и решения перенесены в Obsidian:
`C:\Users\Kaban4ick\Knowledge\Projects\Снегоплан\` (начните с заметки
`Снегоплан.md`, дословный архив — в `Источники/`).

## Запуск

```bat
pip install -e "backend/shiftplan[test]"
python backend/api/server.py --port 8080 --engine swgi
:: http://127.0.0.1:8080/
```

SPA (опционально): `cd web && npm ci && npm run dev`.
