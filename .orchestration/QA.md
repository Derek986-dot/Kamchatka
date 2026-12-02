# QA / review checklist

Оркестратор прогоняет этот список для каждой ветки до мержа и для интеграционной ветки.
Правило: **не считать задачу сделанной, пока не seen passing output**.

## A. Санитарные проверки ветки

```sh
git -C <worktree> status --short
git -C <worktree> diff --stat <base>...HEAD
git -C <worktree> diff <base>...HEAD -- data/        # должно быть пусто
git -C <worktree> grep -n "print(" -- "src/**/*.py"   # только законные CLI-выводы
git -C <worktree> grep -nE "TODO\(remove-shim\)|PLAN_LOCK|PRODUCT_ENGINE|http\.server|frontend/" -- src web
```

* [ ] нет изменений под `data/**` (кроме разрешённого `demo-regen`, если задача это явно требует)
* [ ] нет секретов, ключей, `.env`
* [ ] нет «move + logic» в одном коммите
* [ ] нет закомментированного кода и отладочных `print`
* [ ] коммиты в стиле `type(scope): message`, тело — только полезное

## B. Python-потоки (S1/S2/S3)

```sh
PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m pytest -q
PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m pytest -q -m requires_hgs   # S1/S3
PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m ruff check <worktree>
PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m mypy <worktree>/src
```

* [ ] все тесты зелёные; нет новых skip без причины
* [ ] регрессионный тест на каждый S1/S2-дефект (F-01, F-02, F-03, F-08, F-30, F-33, F-38)
* [ ] публичные контракты не переименованы (только additive)
* [ ] на Windows не хардкодятся `/`, `make`, `bash`, `sed`

## C. S1 HGS

```sh
uv run poe hgs-build
uv run poe hgs-check
uv run pytest -q -m requires_hgs
uv run python native/hgs/tests/run_tests.py --hgs native/hgs/build/hgs.exe --quick
```

* [ ] бинарник собирается одной командой на чистой машине (UCRT64 g++)
* [ ] `BUILD_INFO.json` записан, бинарник не закоммичен
* [ ] I/O: кириллические id и не-ASCII `TEMP` проходят; в stdout нет `\r`
* [ ] таймаут процесса не оставляет `hgs.exe`
* [ ] objective parity: `|cpp - python| <= 1e-6 * max(1, python)`
* [ ] бенч-таблица и `docs/algorithms/bench-results.md` записаны
* [ ] гейты G1–G7: pass, или ADR-0005 с честным fallback на LNS

## D. S3 API

```sh
PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m pytest -q tests/integration tests/contract
PYTHONPATH=<worktree>/src .venv/Scripts/python.exe -m pytest -q tests/integration/test_security.py
uv run poe openapi-check
```

* [ ] 28 портированных тестов старых серверов зелёные
* [ ] `GET /api/health`, `/api/docs`, `/api/openapi.json` работают
* [ ] при отсутствии `web/dist` — 503 с подсказкой, без legacy-fallback
* [ ] security controls T5.2 покрыты тестами
* [ ] SQL только параметризованный; XSS/CSV-injection тесты
* [ ] `docs/openapi.json` совпадает с `app.openapi()`

## E. S4 Web

```sh
cd <worktree>/web && npm ci && npm run build && npm test
npx tsc --noEmit
npx eslint src --max-warnings 0
```

* [ ] SPA собирается; `web/dist/index.html` есть
* [ ] селектор движков берёт `/api/health`, показывает недоступные disabled с причиной
* [ ] лейбл движка — из ответа, не хардкод
* [ ] AbortController + таймауты; Cancel во время build/import
* [ ] ошибки показывают `error.message` + `request_id`
* [ ] `docs/legacy-parity.md` заполнен до удаления `frontend/`

## F. S5 Docs/Ops

```sh
uv run poe docs-check
uv run pre-commit run --all-files
python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml', encoding='utf-8'))"
```

* [ ] нет ссылок на удалённые/несуществующие `*.md`
* [ ] README quickstart исполним дословно
* [ ] CI вызывает только `uv run poe ...`
* [ ] ADR-0001…0005, `docs/BLOCKERS.md`, `docs/typing-ratchet.md`
* [ ] gitleaks чист (или STOP + доклад человеку)

## G. Финальный DoD (интеграционная ветка)

* [ ] `uv sync --all-extras`
* [ ] `uv run poe check`
* [ ] `uv run poe hgs-build` && `uv run poe hgs-check`
* [ ] `uv run pytest -q` (0 skip из-за отсутствия HGS)
* [ ] `uv run poe web-check`
* [ ] `uv run poe e2e`
* [ ] `uv run poe openapi-check`, `docs-check`, `secrets-check`
* [ ] `git grep -n "http.server\|frontend/\|PRODUCT_ENGINE\|PLAN_LOCK"` — пусто в коде
* [ ] README quickstart выполнен на чистом venv
