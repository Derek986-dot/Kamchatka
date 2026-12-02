# Stream S4 — WP6: React SPA only

You are a coding agent. Work **only** in this git worktree:

```
C:\Users\Kaban4ick\projects\Kamchatka\.worktrees\wp6-web
```

Branch: `wp6-web`. Do **not** push, do **not** touch `main`, do **not** switch branches in
the main working tree. Read `.orchestration/TZ.txt` section `WP6` (T6.1–T6.7), plus `F-04`,
`F-05`, `F-22`–`F-26`, `F-32`, `F-35`, `F-42` before coding.

## Environment

* Windows, `sh` (Git Bash). Node v26, npm 11; network to registry is available.
* `web/node_modules` and `web/dist` are absent; run `npm ci` once in your worktree.
* Python/API work is out of scope. If you need `docs/openapi.json`, it may not exist until
  stream S3 is merged; in that case generate types from a locally dumped schema or keep
  hand-written types with a `// TODO(openapi)` and report it. Do not block on S3.

## Write scope

Allowed:
* `web/**` (source, `package.json`, `package-lock.json`, config, tests)
* `tests/e2e/browser_scenarios.cjs`
* `docs/legacy-parity.md`
* `docs/WEB_DESIGN.md` only if you need to correct stale content

Forbidden: `pyproject.toml`, `uv.lock`, `data/**`, `src/**`, `.github/**`, root `README.md`,
other `docs/**` (S5 owns them). Report needed poe tasks/deps; do not edit `pyproject.toml`.

## Tasks

1. **T6.1 Buildable locally.** `cd web && npm ci && npm run build && npm test`.
   Verify the pins resolve (React 19, TypeScript 7, Vite 8, MapLibre 6, `@gravity-ui/uikit`).
   If a pin does not exist or fails, move to the nearest working published version, update
   `package.json` + lockfile, and record the change. Report the poe tasks:
   `web-build = npm ci + npm run build`, `web-check = tsc --noEmit + eslint + vitest run + build`.
2. **T6.2 Generated API types (F-24/F-25).** Add `openapi-typescript` dev dependency and
   `npm run gen:api` producing `web/src/api/generated.ts` from `docs/openapi.json`. Replace
   hand-written response types in `web/src/api.ts`. Make `buildDemoPlan` and
   `buildPlanFromExcel` validate `ok` and `engine`, surface `error.message`. Report
   `web-types-check`.
3. **T6.3 Engine selector (F-04/F-05).** Remove `PRODUCT_ENGINE = "swgi"` (currently
   `web/src/components/PlannerPanel.tsx`). Load `/api/health`, show a selector with only
   `available: true` engines; unavailable ones disabled with reason; default `default_engine`;
   send the chosen engine. The Excel result label shows `plan.engine`, never a hardcoded "HGS".
4. **T6.4 Errors, timeouts, cancel (F-22/F-23).** Every API call uses `AbortController` with
   per-endpoint timeout (health 5 s, demo 20 s, graph 30 s, contractors 10 s, build 180 s,
   Excel import 180 s). Show a Cancel button during build/import. Failures show a toast with
   `error.message` + copyable `request_id`; no silent `null`/`[]`. Handle `analytics: null`
   (HGS district) by hiding the analytics panel with a note.
5. **T6.5 Legacy removal with parity (D2/F-26).** Before deleting `frontend/`, produce
   `docs/legacy-parity.md`: table of every legacy feature (calls `/api/health`, `/api/maps`,
   `/api/examples`, `/api/plan`, `/api/city/adapt`; pages `index.html`, `city-map.html`) with
   SPA equivalent or DROPPED + reason. Implement missing must-haves (city-map viewing and city
   adapter if used in practice; otherwise DROPPED + ADR note). Then delete `frontend/` (in your
   worktree) and report it. `GET /` with no `web/dist` must return the 503 build-hint page,
   not a UI (server side is S3; verify only the SPA side).
6. **T6.6 ESLint (F-35).** Flat-config ESLint with `typescript-eslint` and
   `eslint-plugin-react-hooks`; `--max-warnings 0` on `web/src`. Fix findings mechanically.
7. **T6.7 Browser e2e.** `tests/e2e/browser_scenarios.cjs` runs against `poe run` with
   headless Chrome. Make `poe e2e` mandatory (fails, not skips, if Chrome is missing) and
   print installation instructions. Update scenarios for the SPA only.

## Rules

* No `any`/`@ts-ignore` to silence errors; fix types.
* No hardcoded engine names, ports, or API paths.
* No secrets; no `console.log` left in production paths.
* Commit style `type(scope): message`.
* If blocked > 30 min, record and continue.

## Final report (mandatory)

Tasks completed, `npm ci/build/test` output summary, files changed, poe/deps needs, parity
table status, deviations, remaining. Answer in Russian.
