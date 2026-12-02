# Stream S2 — WP3: correctness (silent wrong results)

You are a coding agent. Work **only** in this git worktree:

```
C:\Users\Kaban4ick\projects\Kamchatka\.worktrees\wp3-domain
```

Branch: `wp3-domain`. Do **not** push, do **not** touch `main`, do **not** switch branches in
the main working tree. Read `.orchestration/TZ.txt` sections `WP3`, `T3.1`, `T3.5`, `T3.6`,
`D1`, `D11` before coding.

## Environment

* Windows, `sh` (Git Bash). Use `pathlib`, `encoding="utf-8"`, no `/`/`make`/`bash`/`sed` in code.
* Shared venv: `C:\Users\Kaban4ick\projects\Kamchatka\.venv` (Python 3.12). Run tests with:
  ```sh
  PYTHONPATH="C:/Users/Kaban4ick/projects/Kamchatka/.worktrees/wp3-domain/src" \
    "C:/Users/Kaban4ick/projects/Kamchatka/.venv/Scripts/python.exe" -m pytest -q
  ```
* Layout after foundation: `src/shiftplan/domain/{model,router,policy,quality,loading,plows,city_graph,snapshot}.py`,
  `src/shiftplan/plan.py` (facade), `src/shiftplan/services/`, `tests/unit/`.
* Do not install dependencies; report needs.

## Write scope

Allowed:
* `src/shiftplan/domain/loading.py`
* `src/shiftplan/plan.py`
* `src/shiftplan/domain/snapshot.py`
* `src/shiftplan/services/demo.py`
* `scripts/make_demo_routes.py`
* `tests/unit/test_multi_loader.py`
* `tests/unit/test_snapshot_atomic.py`
* `tests/unit/test_demo_artifacts.py`
* `tests/integration/test_multi_loader_api.py` (only if it does not require the new FastAPI app;
  otherwise leave it to S3 and report)

Forbidden: `pyproject.toml`, `uv.lock`, `data/**` (except a deliberate `poe demo-regen` run,
which the orchestrator reviews), `src/shiftplan/api/**`, `src/shiftplan/engines/**`,
`src/shiftplan/services/hgs_district.py` (owned by S1), `web/**`, `.github/**`,
`tests/integration/test_scenarios.py` (owned by S3), `docs/**` except a short note in
`docs/BLOCKERS.md` if needed.

## Tasks

### T3.1 Multi-loader scheduling (F-01, D1) — the main task

Evidence: `domain/loading.py` and `plan.py` use only `problem.loaders[0]`.

1. **Golden first.** Before editing, record the current single-loader plan for
   `data/examples/input.json` as `tests/golden/single_loader_plan.json` (compact JSON,
   stable formatting) and add a test that regenerates and compares it byte-for-byte.
2. **Failing tests first** in `tests/unit/test_multi_loader.py`:
   (a) two loaders → two non-empty loader timelines;
   (b) with enough trucks (≈3×), two loaders load strictly more m³ and leave strictly less
       leftover than one;
   (c) no windrow is loaded twice: `sum(loads[].volume_m3 per windrow_id) <= volume_m3`;
   (d) no loader has overlapping load events;
   (e) single-loader output stays byte-identical to the golden.
3. **Algorithm.** Keep the event-driven simulation. Replace the single loader with a pool:
   per-loader state `{free_at_s, position_node}`; windrow queue order unchanged (readiness,
   priority corridor, id). For the next windrow pick the loader minimizing
   `start = max(loader.free_at_s, windrow.ready_s, ...)`, tie-break by loader id. Reuse the
   existing load-duration formula and truck selection. Each load event carries `loader_id`.
   Respect each loader's shift window.
4. **Output.** In `plan.py`, emit one `vehicles[]` entry per loader (`class: "loader"`);
   keep `metrics.total` keys unchanged; add optional
   `metrics.loaders = {id: {loads, loaded_m3, busy_s, idle_s}}`.
5. Add the reproduction as a test (two loaders). Verify: `pytest tests/unit/test_multi_loader.py -q`
   and the full non-HGS suite.

### T3.5 Demo artifacts cannot drift (F-29)

Move the logic of `scripts/make_demo_routes.py` into `services/demo.py` and expose a single
regeneration entry point (report the poe task the orchestrator must add:
`demo-regen = ...`). Regenerate `data/examples/demo_plan_city.json` and
`data/examples/demo_gps_city.json` **together** from one seed and write a shared
`graph_version` + `generated_at` into both. Add a test asserting both files share
`graph_version`, and that it equals the current graph hash. Do not hand-edit the data files;
run the generator and report the diff for review.

### T3.6 Atomic snapshot writes (MAP-04)

In `domain/snapshot.py`, write to a temp file in the same directory, `flush` + `os.fsync`,
then `os.replace`. Snapshot carries `meta` `{zone, engine, seed, graph_version}`. Keep the
append-only rule. Test: monkeypatch `os.replace` to raise; the previous file stays intact,
no partial file remains.

## Rules

* Tests first; no behavior change without a regression test.
* Preserve deterministic SWGI output (byte-identical golden).
* No `print` debugging or commented-out code; no changes under `data/` unless produced by
  the generator and explicitly reported.
* Commit style `type(scope): message`.
* If blocked > 30 min, record and move on.

## Final report (mandatory)

Tasks completed, commands + output, files changed, golden/test results, poe task/dependency
needs, deviations, remaining work. Answer in Russian.
