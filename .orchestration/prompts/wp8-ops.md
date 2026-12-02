# Stream S5 — WP7 + WP8: quality gates, docs, release

You are a coding agent. Work **only** in this git worktree:

```
C:\Users\Kaban4ick\projects\Kamchatka\.worktrees\wp8-ops
```

Branch: `wp8-ops`. Do **not** push, do **not** touch `main`, do **not** switch branches in
the main working tree. Read `.orchestration/TZ.txt` sections `WP7`, `WP8`, `T0.4`, `T8.2`,
`T8.3`, `T8.4`, `T8.5`, `D10`, `F-33`, `F-37`, `F-44`, `WEB-12` before coding.

## Environment

* Windows, `sh` (Git Bash). Shared venv: `C:\Users\Kaban4ick\projects\Kamchatka\.venv`.
* Network is available.
* Other streams are editing code in parallel. Documentation may reference target paths that
  do not exist yet. `docs-check` may list known offenders until S1/S3/S4 merge; that is
  expected — report the list, do not "fix" it by deleting true content.
* The orchestrator owns `pyproject.toml` and `uv.lock`. Report needed poe tasks/deps; do not
  edit them.

## Write scope

Allowed:
* `docs/**` **except** `docs/algorithms/hgs*.md` and `docs/algorithms/bench-results.md`
  (owned by S1)
* `README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `SECURITY.md` (optional)
* `.pre-commit-config.yaml`, `.gitleaks.toml`, `.github/workflows/ci.yml`
* `scripts/check_docs_refs.py`
* `tests/unit/test_timeutil_z.py`
* `docs/BLOCKERS.md`, `docs/typing-ratchet.md`, `docs/release-checklist.md`

Forbidden: `pyproject.toml`, `uv.lock`, `src/**`, `web/**`, `data/**`, `native/**`,
`tests/**` except `tests/unit/test_timeutil_z.py`.

## Tasks

1. **T0.4 docs-check tool.** `scripts/check_docs_refs.py`: scan text files for backticked or
   plain references to `*.md`, resolve against the repo, exit 1 if a referenced markdown file
   does not exist. Report the poe task (`docs-check = python scripts/check_docs_refs.py`).
   Run it; list the known offenders from the handoff.
2. **T8.2 Docs restore/fix.** Build `docs/` with:
   `README.md` (index), `architecture.md` (section 4 + Mermaid), `api.md` (points to
   `/api/docs` + `docs/openapi.json`), `contract.md` (city graph contract),
   `gps-csv.md`, `data.md` (contractors/examples/maps/LFS), `runbook.md` (run, troubleshoot,
   rebuild HGS, regenerate demo, common errors), `algorithms/{swgi,loading,calibration}.md`,
   `adr/0000-template.md`, `adr/0001..0004` (D1, D2, D4, D9), `adr/0005-hgs-toolchain.md`
   (record the MSYS2 UCRT64 g++ deviation).
   Move/merge the KEEP files: `docs/API.md`, `docs/legacy/CONTRACT.md`,
   `backend/hgs/SPEC.md` (S1 owns the new hgs doc), `backend/hgs/core/README.md`,
   `backend/shiftplan/shiftplan/analytics/GPS_CSV.md`, `data/README.md`.
   Update every code/test reference to the new paths (only docs and non-owned files; for
   `src/**` references, report them).
3. **T7.1–T7.6 gates.** Add:
   * `docs/typing-ratchet.md` with the remaining mypy `ignore_errors` overrides (one line each);
   * coverage policy note and the target (≥80% for engines/services/api), report the measured
     baseline (the orchestrator wires `fail_under`);
   * `.pre-commit-config.yaml`: ruff, ruff-format, gitleaks, check-added-large-files
     (1,500 KB, allow `data/maps/*` LFS and known demo JSON), end-of-file-fixer,
     trailing-whitespace, check-merge-conflict;
   * `.gitleaks.toml` only for documented false positives;
   * `docs/BLOCKERS.md` with the known blockers (HGS toolchain deviation, anything else);
   * `tests/unit/test_timeutil_z.py` (ALG-04: `...Z` timestamps parse on 3.10).
4. **T7.5 CI mirrors local.** Rewrite `.github/workflows/ci.yml` to call only
   `uv run poe ...` tasks (check, hgs-build, hgs-check, test-all, web-check, openapi-check,
   docs-check, secrets-check, e2e). Python matrix 3.10, 3.12, latest. e2e required.
   Validate YAML syntax locally.
5. **T8.1 README.** Product summary, Windows PowerShell 5-command quickstart
   (`uv sync --all-extras`, `uv run poe hgs-build`, `uv run poe web-build`, `uv run poe run`,
   `uv run poe check`), Mermaid architecture, engine table (swgi/hgs/lns: when, determinism,
   speed), links to docs.
6. **T8.3 Contributor docs.** `CONTRIBUTING.md` (setup, poe tasks, commit style, how to add an
   engine), `CHANGELOG.md` (Keep a Changelog; 0.2.0), PR template.
7. **T8.4 Release checklist.** `docs/release-checklist.md` with the exact DoD commands from
   section 1; note the 0.2.0 bump (orchestrator applies it).
8. **T8.5 Backlog.** Add a status column to `docs/product/issues.csv`; mark covered items
   done (with task/PR ref), keep the rest open.
9. **T7.6** Review `scripts/` and report dead/uncovered scripts; do not delete code outside
   your scope. Add `vulture`/`deadcode`/vitest threshold recommendations to the report.

## Rules

* Docs are the source of truth; the Obsidian vault is a mirror (D10).
* Do not delete content that exists only in a doc; merge it.
* No fabricated paths/facts; verify with the repo or write `UNKNOWN` + blocker.
* Commit style `type(scope): message`.
* If blocked > 30 min, record and continue.

## Final report (mandatory)

Tasks completed, commands + output, files changed, docs-check offender list, poe/deps needs,
deviations, remaining. Answer in Russian.
