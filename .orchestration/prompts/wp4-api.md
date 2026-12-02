# Stream S3 — WP4 + WP5: FastAPI migration, security, contracts

You are a coding agent. Work **only** in this git worktree:

```
C:\Users\Kaban4ick\projects\Kamchatka\.worktrees\wp4-api
```

Branch: `wp4-api`. Do **not** push, do **not** touch `main`, do **not** switch branches in the
main working tree. Read `.orchestration/TZ.txt` sections `WP4`, `WP5`, `4.3`, `T3.2`, `T3.3`,
`T3.4`, `T5.2`, `T5.5`–`T5.7` before coding.

## Environment

* Windows, `sh` (Git Bash). `pathlib`, `encoding="utf-8"`, no `/`/`make`/`bash`/`sed` in code.
* Shared venv: `C:\Users\Kaban4ick\projects\Kamchatka\.venv` (Python 3.12). Run tests with:
  ```sh
  PYTHONPATH="C:/Users/Kaban4ick/projects/Kamchatka/.worktrees/wp4-api/src" \
    "C:/Users/Kaban4ick/projects/Kamchatka/.venv/Scripts/python.exe" -m pytest -q
  ```
* Foundation already installed `fastapi`, `uvicorn[standard]`, `pydantic>=2`,
  `pydantic-settings`, `httpx`, `openpyxl`, `typer` in the shared venv.
* The old server is preserved temporarily at `src/shiftplan/legacy_server.py`, and the old
  stdlib contract suites at `tests/integration/test_server_hardening.py` and
  `tests/integration/test_scenarios.py`.
* Do not install dependencies; report needs.

## Write scope

Allowed:
* `src/shiftplan/api/**` (app, deps, errors, security, schemas, routers, templates, static)
* `src/shiftplan/core/config.py` (new; `pydantic-settings`, prefix `SNEGOPLAN_`)
* `src/shiftplan/services/planning.py`, `graph_store.py`, `tiles.py`, `contractors.py` (new)
* `src/shiftplan/cli.py`
* `src/shiftplan/api/templates/**`, `src/shiftplan/api/static/**`
* `tests/integration/test_server_*.py`, `tests/integration/test_security.py`,
  `tests/integration/test_concurrency.py`, `tests/contract/test_plan_schema.py`
* `docs/openapi.json` (generated), `docs/security.md`
* deletion of `src/shiftplan/legacy_server.py`, `backend/api/**` remnants, old re-export shims

Forbidden: `pyproject.toml`, `uv.lock`, `data/**`, `web/**`, `src/shiftplan/domain/**`,
`src/shiftplan/engines/**` (S1), `src/shiftplan/services/demo.py` (S2),
`src/shiftplan/services/hgs_district.py` (S1), `tests/integration/test_scenarios.py` if S2 is
using it — instead create new test files, `.github/**`, `README.md`.

## Plan (port behavior first, then replace)

### 1. Freeze behavior (T4.1)

Read `tests/integration/test_server_hardening.py` (15 tests) and `test_scenarios.py` (13).
Rewrite them against `fastapi.testclient.TestClient` and the new app, keeping every assertion.
These are the contract. Do not weaken assertions.

### 2. Skeleton (T4.2)

`api/app.py::create_app(settings=None)` with lifespan: GraphStore warm-up thread, tile cache,
PlanningService, lazy analytics repo. Middleware order: request-id → body-size → CORS →
auth/rate-limit → gzip (>1 KB JSON). `core/config.py` with all fields from section 4.3 and
env prefix `SNEGOPLAN_`.

### 3. Routers (T4.3), in order, running contract tests after each

`health`, `contractors`, `examples`, `maps`, `tiles`, `plans`, `city`, `analytics`.
Notes:
* `GET /api/health` additive fields exactly as section 4.3.
* `/api/plans/build` ranges plows 1–50, loaders 1–50, trucks 1–200, ways_per_plow 1–20,
  snow_cm 0–60; `engine` enum; `input_path` restricted to `data/examples`.
* `loaders=0` → 400 `invalid_request` (T3.2).
* `engine=hgs` + `ways_per_plow` → 400 `unsupported_parameter` (T3.3/D11).
* Response `engine` is the engine actually used, including fallback; add diagnostics.
* `/api/plans/demo` and `/api/analytics/demo`: gzip + ETag/`Cache-Control: max-age=300` (T5.6).
* If `web/dist/index.html` is missing: app still starts; `GET /` returns 503 HTML
  "SPA is not built: run uv run poe web-build"; `/api/health` `ui:false`. No legacy fallback.
* Mount `web/dist` with `StaticFiles(html=True)` at `/` when present.

### 4. Endpoint style (T4.4)

Heavy endpoints are plain `def` (threadpool); only tile proxying / pure I/O are `async def`.
Every route declares `response_model` and `responses={...}` for the error envelope. HEAD on
`/api/*` → 405 with `Allow: GET, POST, OPTIONS`; PUT/PATCH/DELETE → 405.

### 5. Analytics dashboard (T4.5, D5)

Merge the analytics server into `/api/analytics/*` (one process, one port). Split the 1,557-line
inline HTML/JS/CSS from `analytics/web.py` into Jinja2 templates (autoescape ON) + static, or
rebuild as an SPA page if cheaper. Escape all user-supplied text. Tests: post
`<script>alert(1)</script>` and `=HYPERLINK(...)` through operator review; rendered/exported
output inert (CSV cells starting `= + - @` prefixed with `'`). SQL only through
`analytics/repo.py` with parameterized queries; add a grep test for string-formatted SQL.

### 6. CLI (T4.6)

`shiftplan serve|plan|snapshot|analytics import|demo-regen|openapi` via typer, mapping flags to
settings. Register `[project.scripts]` is owned by the orchestrator: report the exact line.
Delete the old `python backend/api/server.py` entry.

### 7. Security (WP5 / T5.2)

`api/security.py`: token required for non-loopback bind; JSON content-type enforced on POST;
exact-origin CORS from settings; body limit; in-memory token-bucket rate limit (30 plan/min,
600 tiles/min per IP); generic 500 + request_id; XLSX limits; fixed temp filename +
`TemporaryDirectory`; no client-controlled executable path (`options.hgs` → 400).
Tests in `tests/integration/test_security.py` for every row of the T5.2 table.

### 8. Concurrency / caches (T5.5–T5.7)

Replace `PLAN_LOCK` with `threading.BoundedSemaphore(plan_concurrency)`; parallel SWGI and
parallel HGS allowed. `GraphStore` grid index + per-edge bboxes + LRU `core_clip` cache.
Tile cache global cap (LRU by mtime). Add the tests from T5.4/T5.5.

### 9. Delete old server + OpenAPI (T4.7/T4.8)

After all contract tests pass: delete `legacy_server.py`, `backend/api/**` remnants, re-export
shims. `poe openapi-check` dumps `app.openapi()` to `docs/openapi.json`, validates with
`openapi-spec-validator`, fails on diff. Report the exact poe definition.

## Rules

* Public contracts frozen: HTTP paths, `/api/plan`, `/api/plans/build`, snapshot
  `shiftplan-snapshot/1`, GPS CSV. Only additive fields.
* Do not modify `domain/` or `engines/`; call them through services. If a needed domain change
  is unavoidable, stop and report it.
* Tests first for defects; no weakened assertions.
* No `print` debugging or commented-out code; no secrets in code.
* Commit style `type(scope): message`.
* If blocked > 30 min, record and continue.

## Final report (mandatory)

Completed tasks, commands + results, files changed, ported-test status (28 expected), poe/deps
needs, deviations, remaining. Answer in Russian.
