# Stream S1 — WP2: HGS built locally and proven

You are a coding agent. Work **only** in this git worktree:

```
C:\Users\Kaban4ick\projects\Kamchatka\.worktrees\wp2-hgs
```

Branch: `wp2-hgs`. Do **not** push, do **not** touch `main`, do **not** switch branches in
the main working tree. Read this whole prompt and `.orchestration/TZ.txt` (sections `WP2`,
`Appendix A`, `Appendix B`, decisions D9/D11/D12) before coding.

## Environment facts (verified by the orchestrator)

* Windows, shell `sh` (Git Bash). Use `pathlib`, `encoding="utf-8"`, never hardcode `/`.
* Python: the shared venv is `C:\Users\Kaban4ick\projects\Kamchatka\.venv` (Python 3.12).
  Run tests with the worktree source on `PYTHONPATH`:
  ```sh
  PYTHONPATH="C:/Users/Kaban4ick/projects/Kamchatka/.worktrees/wp2-hgs/src" \
    "C:/Users/Kaban4ick/projects/Kamchatka/.venv/Scripts/python.exe" -m pytest -q
  ```
* CMake, Ninja, MSVC are **not installed**. MSYS2 UCRT64 g++ **is** installed at
  `C:\msys64\ucrt64\bin\g++.exe` (16.2.0). A direct static build is proven to work:
  ```sh
  cmd //c "set PATH=C:\msys64\ucrt64\bin;C:\Windows\System32&& C:\msys64\ucrt64\bin\g++.exe -O2 -std=c++17 -static -static-libgcc -static-libstdc++ -o native\hgs\build\hgs.exe native\hgs\main.cpp native\hgs\instance.cpp native\hgs\hgs.cpp"
  ```
  Static linking means the resulting `hgs.exe` does **not** need `ucrt64\bin` in `PATH`.
  Do not install system packages.
* Source layout after foundation: `native/hgs/{main.cpp,instance.cpp,hgs.cpp,*.hpp,CMakeLists.txt}`
  and `native/hgs/tests/`. Python adapter: `src/shiftplan/engines/hgs_cpp.py`.
* Network is available if a Python dev dependency is genuinely needed; report it instead of
  editing `pyproject.toml` (the orchestrator owns it).

## Write scope (do not edit anything else)

Allowed:
* `native/hgs/**` (sources, CMakeLists.txt, tests, new build scripts under `scripts/`)
* `scripts/build_hgs.ps1`, `scripts/build_hgs.sh`, `scripts/bench_engines.py`
* `src/shiftplan/engines/hgs_cpp.py`
* `src/shiftplan/engines/validate.py`
* `src/shiftplan/domain/quality.py`
* `src/shiftplan/services/hgs_district.py` (new; T2.12)
* `tests/contract/test_hgs_io.py`, `tests/contract/test_hgs_timeout.py`
* `tests/unit/test_objective_parity.py`, `tests/unit/test_hgs_*.py`
* `tests/integration/test_hgs_district.py`
* `tests/golden/bench/**`
* `docs/algorithms/hgs.md`, `docs/algorithms/bench-results.md`, `docs/algorithms/hgs-diagnosis.md`
* `native/hgs/build/` (output, ignored)

Forbidden: `pyproject.toml`, `uv.lock`, `data/**`, `web/**`, `src/shiftplan/api/**`,
`src/shiftplan/cli.py`, `src/shiftplan/plan.py`, `src/shiftplan/services/demo.py`,
`tests/integration/test_scenarios.py`, `.github/**`, `README.md`, `docs/**` outside
`docs/algorithms/`. If a dependency or poe task is needed, state it in the report.

## Tasks (in order, one commit each, TZ names)

1. **T2.1 Baseline diagnosis.** Create `docs/algorithms/hgs-diagnosis.md`. Record exact
   outputs of `cmake --version`, `ninja --version`, `where cl`, `where g++`, the build
   attempt, and the harness. Mark each hypothesis (1)–(6) confirmed/refuted based on
   evidence. (You already know: no CMake/MSVC; UCRT64 g++ works.)
2. **T2.2 One-command build.** Implement `scripts/build_hgs.ps1` and `scripts/build_hgs.sh`
   that detect toolchains in this order: MSVC/vswhere → MSYS2 UCRT64 g++ (direct compile)
   → Linux g++. Build to `native/hgs/build/hgs[.exe]` with C++17/O2 and static libgcc/libstdc++
   on Windows. Run `--version` smoke check. Write `native/hgs/build/BUILD_INFO.json`
   `{git_sha, source_hash, compiler, compiler_version, flags, built_at}`. Ensure `native/hgs/build/`
   is ignored (report if `.gitignore` needs a line). Verify: script exits 0, binary exists and runs.
3. **T2.3 Compiler hygiene.** Add `-Wall -Wextra` (or CMake equivalents), fix warnings that
   indicate UB/narrowing; do not chase cosmetic warnings. Document the flags.
4. **T2.4 Solver harness.** Run `python native/hgs/tests/run_tests.py --hgs native/hgs/build/hgs.exe`.
   Baseline mismatches must be explained, never silently regenerated.
5. **T2.5 Windows I/O hardening.** In `main.cpp`, under `_WIN32`, set stdin/stdout to binary
   mode before I/O; read stdin fully as bytes; write UTF-8. Define exit codes (0 ok, 2 invalid
   JSON/schema, 3 infeasible, 4 internal) and one-line JSON to stderr on error. Keep file mode
   as fallback only, in an ASCII temp dir. Add `tests/contract/test_hgs_io.py`: Cyrillic ids,
   non-ASCII TEMP, no `\r` in stdout.
6. **T2.6 Time limit + process control.** Check wall clock in construction, every local-search
   pass, and between generations. Support optional `params.maxIter` for determinism. Adapter
   uses `Popen` with hard timeout `time_limit_s + 5`, `CREATE_NEW_PROCESS_GROUP` on Windows,
   terminate→wait 2 s→kill, raises `EngineError(code="hgs_timeout")`, never orphans.
   Add `tests/contract/test_hgs_timeout.py` asserting no `hgs.exe` remains (psutil in tests).
7. **T2.7 Single objective.** Implement `domain/quality.py::objective(plan, weights)` from
   produced timelines only (latency, deadhead, wait, overtime, makespan). Add solver
   `mode: "evaluate"`. Test parity ≤ 1e-6 relative. If it fails, fix the cost model before
   any quality tuning.
8. **T2.8 Adapter as PlanEngine.** `engines/hgs_cpp.py`: discovery order
   `SNEGOPLAN_HGS_BIN` → `native/hgs/build/hgs[.exe]` → `native/hgs/build/Release/hgs.exe`
   → `hgs` on PATH. `available()` returns version/path from `BUILD_INFO.json`. Remove
   `options.hgs`. Keep width checks; call shared `post_validate`. Verify all `requires_hgs`
   tests pass with zero skips.
9. **T2.9 Bench + quality gate.** `scripts/bench_engines.py`, five instances B1–B5
   (`tests/golden/bench/`), SWGI and HGS at 10 s seeds 1–3, table + `docs/algorithms/bench-results.md`.
   Implement G1–G7. Wire `hgs-check` = harness + contract + bench quick (B1/B2, G1/G2/G4/G5).
   Do not edit `pyproject.toml`; report the exact poe task definitions.
10. **T2.10 Tuning** only if a gate fails: warm start (`initial_routes` from SWGI) first,
    then small grid on `granularK/popMin/popGen/nbElite/nbClose`. Timebox 1 day.
11. **T2.11 Decision.** If all gates pass, HGS is supported; write `docs/adr/0005-hgs.md`
    with measurements. If G1–G5 fail, record it, mark HGS unavailable unless
    `SNEGOPLAN_ENABLE_EXPERIMENTAL=1`, and implement the Python LNS engine per Appendix B
    in `engines/lns.py` behind the same interface.
12. **T2.12 District demo config.** New `services/hgs_district.py` (Pydantic model
    `HgsDistrictConfig`) holding radius steps, 450-edge cap, `time_limit_s=6`, seed,
    synthetic specs; vehicle counts from `data/contractors.json`; `ways_per_plow` + hgs →
    `unsupported_parameter`; demo response returns `analytics: null` + diagnostic
    `analytics_not_available` instead of empty GPS data. Add `tests/integration/test_hgs_district.py`.

## Rules

* Tests first for every defect (write failing test, then fix).
* Never modify `data/**` or commit binaries.
* No `print` debugging or commented-out code.
* Commit style `type(scope): message`; body only for useful info.
* If blocked > 30 min, write the blocker in the report and continue with the next task.

## Final report (mandatory)

List: tasks completed, exact commands + results, files changed, gates G1–G7 status, poe tasks /
dependencies the orchestrator must add, deviations, and what remains. Answer in Russian.
