# Kamchatka / Snegoplan — Project Review and Handoff

**Generated:** 2026-12-02
**Repo:** `C:\Users\Kaban4ick\projects\Kamchatka`
**Branch:** `main`
**HEAD:** `26368d2` — `chore(demo): перегенерировать demo_plan_city.json и demo_gps_city.json (#53)` (2026-11-25)
**Working tree:** uncommitted documentation cleanup — 34 tracked `*.md` deleted, `README.md` and `backend/shiftplan/tests/test_version.py` modified, no untracked files.
**Audience:** an LLM that must produce a remediation plan / roadmap. This document is self-contained; it does not assume access to the repository, but cites `file:line` everywhere.

**Confidence markers:** `VERIFIED` = reproduced by running code on 2026-12-02 (commands in §15). `CODE` = read directly from source. `UNVERIFIED` / `UNKNOWN` = plausible but not proven.

---

## 0. How to use this document

1. Read §1–§4 for the domain and architecture.
2. §5–§7 are the technical contract: flows, HTTP API, JSON schemas.
3. §8–§10 describe algorithms, frontend and build/test reality.
4. §11 is the defect list. It is the most important section for planning. Each item has an ID (`F-xx`), severity, evidence and a suggested fix.
5. §12 is the product backlog that already exists in the repo (`docs/product/issues.csv`), extracted verbatim into a table.
6. §13 lists what is still unknown; do not treat those as facts.
7. §14 is a suggested, ordered remediation plan with acceptance criteria.

Severity scale: **S1** = blocker / silent wrong results, **S2** = high (user-visible breakage or security), **S3** = medium (degradation, maintainability, latent bug), **S4** = low (polish, hygiene).

---

## 1. Product summary

**Snegoplan** (repo name: *Kamchatka*) is a local-first dispatcher tool for planning and auditing snow-removal shifts in Petropavlovsk-Kamchatsky. It is a single-workstation pilot, not a multi-tenant service.

Two product halves:

1. **Planning.** Input = city road graph + shift scenario (snow depth, vehicle counts, priorities, calibration policy). Output = per-vehicle timelines for plows, a loader and dump trucks; windrows (snow piles) per road/pass; dump trips; aggregate KPI.
2. **Post-shift analytics.** Input = the issued plan snapshot + GPS tracks (CSV). Output = graph-matched trajectories, plan-vs-fact deviations, operator review reasons, and conservative calibration candidates (approve/rollback).

Primary users: dispatcher (builds a plan), analyst/operator (reviews a shift), engineer (calibrates time profiles).

Deployment model: one Windows workstation, Python standard library HTTP server (`ThreadingHTTPServer`) serving a static UI and a JSON API; optional C++17 HGS optimizer invoked as a subprocess; analytics pilot has a second HTTP server backed by SQLite.

Intended UX: no build step required — `python backend/api/server.py` from the repo root serves either the built React SPA (`web/dist`) or the legacy vanilla-JS frontend (`frontend/`).

---

## 2. Tech stack and code size

| Area | Technology |
|---|---|
| Backend API | Python 3.10+, `http.server.ThreadingHTTPServer`, no framework |
| Optimizer | C++17 (CMake), custom HGS (hybrid genetic search) binary |
| Plan engine | Python package `shiftplan` (SWGI heuristic + HGS adapter) |
| Analytics | Python stdlib + SQLite (`shiftplan.analytics.*`) |
| SPA | React 19, TypeScript 7, Vite 8, MapLibre GL 6, `@gravity-ui/uikit` |
| Legacy UI | vanilla JS modules in `frontend/js/*.js` |
| Tests | pytest 8–9 (178 tests), stdlib `unittest` scenario suites, vitest, headless-Chrome e2e |
| CI | GitHub Actions, 7 jobs, Windows + Ubuntu |
| Data | JSON/JS graph files, XLSX (openpyxl), CSV, SQLite |

Size (worktree, excludes `.git`, `.venv`, `node_modules`, caches): **151 files, 53.2 MiB**, **186 git-tracked files**.

| Extension | Files | Bytes | Lines |
|---|---:|---:|---:|
| `.js` | 19 | 53,590,056 | 25,260 |
| `.py` | 76 | 817,488 | 17,567 |
| `.tsx` | 7 | 91,047 | 2,386 |
| `.ts` | 9 | 68,439 | 1,872 |
| `.cpp` | 3 | 53,118 | 1,217 |
| `.hpp` | 3 | 12,434 | 331 |
| `.html` | 3 | 45,712 | 291 |
| `.css` | 2 | 35,571 | 698 |

The `.js` byte count is dominated by `data/maps/graph_city_data.js` (52,893,254 bytes, Git LFS) and `frontend/js/data-demo.js` (525,518 bytes).

---

## 3. Repository map

| Path | Responsibility |
|---|---|
| `backend/api/server.py` | The entire HTTP API + static file server, 1,173 lines, stdlib only |
| `backend/api/__init__.py` | Package marker / docstring |
| `backend/city_map.py` | Compatibility CLI wrapper around `shiftplan.city_graph` |
| `backend/hgs/core/` | C++17 HGS solver (`main.cpp`, `hgs.cpp`, `instance.cpp`, JSON header) + CMake |
| `backend/hgs/tests/` | Python harness for the solver (`run_tests.py`, `gen.py`, `stubs`, baselines) |
| `backend/shiftplan/shiftplan/` | Core planner package: `model`, `router`, `plows` (SWGI), `hgs_plows`, `loading`, `plan`, `snapshot`, `policy`, `quality`, `city_graph`, `xlsx_io`, `cli`, `timeutil`, `console` |
| `backend/shiftplan/shiftplan/analytics/` | GPS import (`gps`), graph matching (`match`), plan-vs-fact (`compare`), calibration (`calibration`, `policy_learning`), operator workflow (`workflow`), versioned event store (`protocol`), dashboard server (`web`, 1,557 lines), CLI |
| `backend/shiftplan/shiftplan/simulator/` | Synthetic shift generator and end-to-end demo |
| `backend/shiftplan/tests/` | 20 pytest modules, 178 tests |
| `backend/shiftplan/shiftplan/../xlsx_io.py` | Compatibility shim; imports `shiftplan.xlsx_io` and requires `openpyxl` |
| `web/` | React SPA source (`src/App.tsx`, `pages/`, `components/`, `api.ts`, `demo.ts`, `export.ts`), Vite config, lockfile |
| `frontend/` | Legacy vanilla-JS dispatcher UI + city-map page; served when `web/dist` is absent |
| `data/` | `contractors.json`, examples (JSON/XLSX/CSV), maps (52 MB LFS graph + signal JS) |
| `scripts/` | `make_demo_routes.py` (loaded at runtime by the API), `fetch_city_map.py`, `fetch_tiles.py` |
| `tests/backend/` | stdlib scenario suites run by CI (`test_scenarios.py`, `test_server_hardening.py`) |
| `tests/e2e/` | `browser_scenarios.cjs` (Node + headless Chrome) |
| `docs/product/issues.csv` | The only file left under `docs/`; the product backlog |
| `.github/workflows/ci.yml` | 7 CI jobs: HGS build, shiftplan e2e, python compat, legacy UI checks, SPA build, city adapter, scenarios, browser e2e |

Everything else in `docs/`, all root-level `*.md` except `README.md`, and the legacy `src/` tree were deleted in the preceding cleanup (see §11/F-33 and §12).

---

## 4. Runtime topology

```text
┌────────────────────────────── Windows workstation ──────────────────────────────┐
│                                                                                  │
│  Browser (React SPA at web/, or legacy frontend/)                                │
│      │  same-origin fetch("/api/...")                                            │
│      ▼                                                                           │
│  backend/api/server.py :8080  (ThreadingHTTPServer, stdlib)                      │
│      ├─ static: web/dist → fallback frontend/ , /data/*                          │
│      ├─ JSON API: /api/health, /api/plans/build, /api/plan, /api/maps, ...       │
│      ├─ graph cache (single entry, parsed from 52 MB LFS file)                   │
│      ├─ tile proxy → tile.openstreetmap.org, cached under data/tiles             │
│      └─ shiftplan package (in-process)                                           │
│             ├─ SWGI heuristic (default, deterministic)                           │
│             ├─ HGS adapter → subprocess backend/hgs/core/build/hgs[.exe]         │
│             └─ analytics modules (imported), snapshot writer                     │
│                                                                                  │
│  Optional analytics pilot: `python -m shiftplan.analytics.web --db analytics.sqlite`
│      :8080 by default (!! collides with the main API; help text suggests 8090)    │
│      ├─ SQLite: raw GPS files, points, imports, snapshots, events, assignments   │
│      └─ operator dashboard (inline HTML/JS/CSS)                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

Key fact: **there is no framework, no ORM and no auth**. The API is a hand-written router inside `Handler` (`backend/api/server.py:790-1139`). Data storage for planning is read-only files; only analytics uses SQLite.

---

## 5. End-to-end data flows

### 5.1 Demo/district plan (SPA, SWGI default)

1. `web/src/pages/PlannerPanel.tsx` collects contractor, bbox, snow, shift start and a hardcoded engine (`PRODUCT_ENGINE = "swgi"`, line 33).
2. `web/src/App.tsx:272` `handleBuild` clears prior state and calls `buildDemoPlan` (`web/src/api.ts:235`).
3. `POST /api/plans/build` with `{contractor_id, bbox, snow_cm, engine, shift_start}`.
4. `Handler.do_POST` (`server.py:1123`) → `_check_write_request` (`server.py:897`) → `_api_post` (`server.py:1042`) → `_build_demo_plan` (`server.py:695`).
5. `_build_demo_plan`:
   - resolves the contractor from `data/contractors.json` (`server.py:699-702`);
   - bbox = request bbox or `contractor.district` (`server.py:708`);
   - loads and caches the city graph via `_load_graph_cached` (`server.py:199`) → `backend/city_map.py` → `shiftplan.city_graph.load_city_graph` (parses `window.GRAPH_DATA={...}` from `data/maps/graph_city_data.js`);
   - validates counts (`plows` 1–50, `loaders` 0–50, `trucks` 1–200, `ways_per_plow` 1–20, `snow_cm` 0–60) (`server.py:722-740`);
   - **SWGI path**: dynamically imports `scripts/make_demo_routes.py` (`server.py:123-129`), calls `build_plan(graph, plows, loaders, trucks, ways_per_plow, bbox, snow_cm)` and `build_analytics(Router(graph), plan["vehicles"])` (`server.py:764-774`);
   - **HGS path**: `_hgs_district_plan` (`server.py:513`) clips the graph to a 1.5–3 km core, picks up to 450 priority-1 named edges, builds a synthetic scenario with hardcoded vehicle parameters, converts it with `city_map.build_shiftplan_input`, then calls `build_plan(..., engine="hgs", time_limit_s=6, seed=1)` under a global lock (`server.py:632-640`), then patches street names, pass numbers, dump polygon and depot.
6. Response `{ok, engine, contractor, bbox, plan, analytics}`; `App.handleBuild` maps `plan.vehicles` to UI state, `plan.dump|depot|load_points` (also checks `plan.meta` fallbacks), `analytics.gps` / `analytics.deviations`, then persists the plan to `localStorage` (`App.tsx:240-246`).

### 5.2 Excel shift import

1. `PlannerPanel` file input (`.xlsx,.xlsm`) → `App.handleExcelImport` (`App.tsx:366`).
2. `buildPlanFromExcel` (`web/src/api.ts:270`) reads the file, base64-encodes it in 32 KB chunks, calls `POST /api/plan` with `{input_xlsx_base64, filename, engine, options}`.
3. `_api_post` → `_plan_from_payload` (`server.py:409`):
   - base64-decodes with `validate=True` (`server.py:415`);
   - `_input_from_excel` (`server.py:374`) writes the bytes to a fresh temp dir, calls the `xlsx_io` shim → `shiftplan.xlsx_io.import_xlsx` (openpyxl), returns parsed input JSON;
   - alternatively accepts `input` (inline JSON) or `input_path` (must resolve inside `data/examples`, `server.py:419-427`);
   - validates engine ∈ `{swgi, hgs}`, rejects HGS if the binary is absent with HTTP 422 (`server.py:430-442`);
   - constructs `Problem(data)` and calls `build_plan` under `PLAN_LOCK`;
   - returns `{ok, engine, hgs, metrics: plan.metrics.total, input_meta, plan}`.
4. `App.handleExcelImport` maps the plan like the demo flow, derives `shift_start` from `input_meta.scale_start_utc` when present (`App.tsx:399-405`).

### 5.3 Map viewport and tiles

1. `web/src/components/MapView.tsx` creates a MapLibre map with a raster tile source `"/api/tiles/{z}/{x}/{y}.png"` (line 99) and a GeoJSON source loaded from `fetchGraphBbox` (`api.ts:194`).
2. `GET /api/maps/graph_city_data.js?format=geojson&bbox=W,S,E,N&max_edges=12000&priority_max=2&simplify=...&nodes=...`.
3. `Handler._api_get` (`server.py:976-1022`) → `_load_graph_cached` → `_graph_geojson` (`server.py:320`):
   - drops edges above `priority_max`;
   - keeps edges whose polyline intersects the bbox (segment/AABB test, `server.py:247-280`);
   - Douglas–Peucker simplification in degrees with latitude correction (`server.py:283-317`);
   - caps `max_edges`, optionally adds nodes as points;
   - returns `{type:"FeatureCollection", features, truncated, bbox}`.
4. If `?full=1` the whole graph is returned; otherwise graphs larger than 8 MiB are rejected with 413 (`server.py:1013-1022`). `?summary=1` returns node/edge counts and meta.
5. Tiles: `GET /api/tiles/{z}/{x}/{y}.png` (`server.py:944-954`) → `_tile_bytes` (`server.py:140`) reads `data/tiles/z/x/y.png` or fetches OSM with a 20 s timeout, validates PNG/JPEG/WebP magic, atomically writes, caps 5,000 files per `z/x` directory.

### 5.4 Analytics pivot (separate process)

1. `python -m shiftplan.analytics.cli import shift.csv --db analytics.sqlite --shift-id ... --trackers trackers.csv [--snapshot plan.json]` (`analytics/cli.py:42`).
2. `gps.import_gps` parses UTF-8 CSV (required columns `tracker_id,timestamp,lat,lon`), stores raw bytes, normalizes, classifies rows as `accepted | duplicate | conflict | invalid | unassigned`, resolves tracker→vehicle intervals, and is idempotent on `(shift_id, config_hash, sha256(file))`.
3. `match.match_points` maps points to directed graph edges; `compare` diffs against the snapshot (missing passes, lateness, off-route).
4. `workflow` stores operator review events, proposes calibration candidates; `calibration` produces time-profile multipliers; only `status == "approved"` profiles affect planning (`model.py:32-41`, `model.py:78-88`).
5. `python -m shiftplan.analytics.web --db analytics.sqlite --port 8090` serves the operator dashboard and a JSON protocol (`analytics/protocol.py`).

---

## 6. HTTP API reference (`backend/api/server.py`)

All JSON errors have the shape `{"ok": false, "error": {"message": str, "details": any}}` (`server.py:1088-1100`). CORS is echoed only for `http://localhost|127.0.0.1|::1` origins (`server.py:83-91`, `794-805`).

### GET

| Path | Query / behaviour | Response |
|---|---|---|
| `/api/health` | — | `{status, api_version, default_engine, engines, hgs:{available,path}, max_body_mb}` |
| `/api/contractors` | reads `data/contractors.json` | `{ok, contractors:[{id,name,district,plows,loaders,trucks,color?}]}` |
| `/api/plans/demo` | serves `data/examples/demo_plan_city.json` (~820 KB), 404 if absent | `{ok, name:"city", plan}` |
| `/api/analytics/demo` | serves `data/examples/demo_gps_city.json`, 404 if absent | `{ok, demo:{vehicles,gps,deviations}}` |
| `/api/tiles/{z}/{x}/{y}.png` | z 0–19, x/y in range; disk cache + OSM proxy | `image/png` or 400/502 |
| `/api/maps` | lists `data/maps/*.js|*.json` | `{ok, maps:[{name,kind,size_bytes}]}` |
| `/api/maps/{name}` | `?summary=1` → counts; `?format=geojson&bbox=&max_edges=&priority_max=&simplify=&nodes=` → viewport; `?full=1` → full; default → full if ≤8 MiB else 413 | object / FeatureCollection |
| `/api/examples` | lists `data/examples/*` | `{ok, examples:[{name,size_bytes}]}` |
| `/api/examples/{name}` | `.json` parsed, other files raw | `{ok,name,data}` / file |

Static: `/` → `web/dist/index.html` if present, else `frontend/index.html`; `/data/*` → `data/`; any other path → `web/dist/*` if present, else `frontend/*` (`server.py:1069-1082`).

`HEAD /api/*` returns **405** with `Allow: GET, POST, OPTIONS` (deliberate, tested). `PUT/PATCH/DELETE` return 405.

### POST

Content type must be `application/json` when an `Origin` header is present; non-local origins are rejected with 403 (`server.py:897-910`).

| Path | Body | Response |
|---|---|---|
| `/api/plan` | `{input?, input_xlsx_base64?+filename?, input_path?, engine?, options?:{hgs?,time_limit_s?,seed?}}` | `{ok, engine, hgs, metrics, input_meta, plan}` |
| `/api/city/adapt` | `{graph, scenario, snow_cm?}` | `{ok, input, diagnostics}` |
| `/api/plans/build` | `{contractor_id, bbox?, snow_cm?, engine?, shift_start?, plows?, loaders?, trucks?, ways_per_plow?}` | `{ok, engine, contractor, bbox, plan, analytics, diagnostics?}` |

Status codes used: 200, 204 (`OPTIONS`), 400 (validation), 403 (foreign Origin), 404, 405, 413 (body/graph too large), 415 (wrong content type), 422 (HGS missing / infeasible input), 500 (unexpected), 502 (HGS process error / tile upstream).

---

## 7. Data contracts

### 7.1 Planner input JSON (`data/examples/input.json`)

```jsonc
{
  "meta": {
    "name": "synthetic-shiftplan-demo",
    "zone": "kamchatka-demo",
    "tz": "Asia/Kamchatka",
    "scale_start_utc": "2026-11-23T00:00:00+12:00",
    "priority_weights": {"1": 10.0, "2": 3.0, "3": 1.0},
    "clearance_m": 0.5,
    "calibration_profile": {"status": "approved|candidate", "mode": "work",
                            "groups": {"plow:work": {"multiplier": 1.1, "support": 40}}},
    "edge_policy": {"skip": [], "priority": {}, "travel": {}}
  },
  "nodes": [{"id": 0, "lon": 158.6, "lat": 53.0}],
  "edges": [{"id": "A1", "from_node": 0, "to_node": 1, "length_m": 380,
             "lanes": 2, "width_m": 9.0, "snow_cm": 3, "slope_pct": 0,
             "priority": 1, "required": true, "name": "...", "geometry": [[lon,lat],...]}],
  "traffic_lights": [{"node": 2, "cycle_s": 90.0, "avg_delay_s": 30.0}],
  "load_points": [{"node": 0, "name": "База"}],
  "dump": {"node": 11, "name": "Снежный полигон", "unload_s": 120.0,
           "polygon": [[lon,lat],...]},
  "vehicles": {
    "plows":   [{"id","blade_width_m","width_m","v_work_kmh","v_empty_kmh","snow_ref_cm","start_node","end_node","shift_start_s","shift_end_s"}],
    "loaders": [{"id","width_m","v_empty_kmh","bucket_m3","cycle_s","base_node","shift_start_s","shift_end_s"}],
    "trucks":  [{"id","capacity_m3","width_m","v_empty_kmh","start_node","shift_start_s","shift_end_s"}]
  }
}
```

Validation is in `model.validate_problem` (`model.py:184-309`): duplicate ids, missing node refs, non-numeric length/width/snow/slope, unknown priority, non-positive vehicle parameters, missing `plows` or `loaders`, dump/traffic-light node refs.

### 7.2 Plan JSON (`shiftplan.plan.build_plan`, returned by `/api/plan` and embedded in snapshots)

```jsonc
{
  "meta": {"name":"shiftplan", "input":"...", "shift_s":[0.0,28800.0],
           "algorithm":"<human-readable note>", "dump":{...},
           "load_points":[...], "skipped_edges":[]},
  "unreachable": [...],
  "road_events": [{"edge_id","pass","priority","cleared_at_s","windrow_id","status":"cleared"}],
  "windrows": [{"id":"В-<edge>-<pass>","edge_id","pass","priority","ready_s",
                "volume_m3","loaded_m3","leftover_m3","geometry":{...}}],
  "leftovers": [{"windrow_id","edge_id","volume_m3","reason"}],
  "loads": [{"event_id":"З-001","windrow_id","edge_id","loader_id","truck_id",
             "start_s","end_s","volume_m3"}],
  "vehicles": [{"id","class":"plow|loader|truck","timeline":[
      {"kind":"travel|work|load|dump|wait|return","start_s","end_s",
       "from_node?","to_node?","edge_id?","edge_ids?","purpose?","volume_m3?",
       "geometry":{"type":"LineString|Point","coordinates":...}}]}],
  "metrics": {
    "objective_weights": {...},
    "plows": {"<plow id>": {"latency","deadhead_s","wait_s","return_s","overtime_s","tasks"}},
    "total": {"windrow_volume_m3","loaded_m3","leftover_m3","loads","windrows",
              "unreachable","makespan_s"}
  }
}
```

Note: `timeline` segments always carry `geometry` (`plan._clean_leg`, `plan.py:47-50`), and the `path`/`geometry` input arrays are stripped.

### 7.3 Demo plan JSON (`data/examples/demo_plan_city.json`)

Produced by `scripts/make_demo_routes.py`, not by `shiftplan.plan`. Shape: `{meta:{name,snow_cm,passes,truck_cycles,demo_note,comment}, depot, dump, load_points, vehicles}`. There is **no `metrics` object** (it is `{}` or absent), unlike `/api/plan` output.

### 7.4 Snapshot (`shiftplan.snapshot`, CLI `--snapshot`)

`shiftplan-snapshot/1` + `shiftplan-snapshot-store/1` (`snapshot.py:38-39`). Contains:

- identity/versioning: `zone`, `schema_version`, `graph_version` (SHA-1 over normalized graph topology/geometry/classification), `planner_version`, `cost_profile_version`;
- `time`: scale origin and UTC bounds;
- `engine`: name, HGS binary build hash, seed, time limit, profile;
- `vehicles`: all vehicles of the shift;
- `steps`: stable `step_id`, vehicle, order, kind, planned start/end in scale and UTC, direction, ordered directed `edge_ids`, `task_id = "Т-<edge>-<pass>"`;
- `assignments`: versioned assignments with effective time and affected tasks/steps.

The snapshot file is an append-only version store: the first issued plan is immutable; re-issuing appends a version (`snapshot.py:23-26`).

### 7.5 GPS CSV and tracker registry (`shiftplan.analytics.gps`)

- Required headers: `tracker_id, timestamp, lat, lon`.
- Optional: `source_point_id, accuracy_m, speed_kmh, heading_deg, ignition, equipment_state`.
- `timestamp` must be ISO 8601 with an explicit UTC offset.
- Tracker registry CSV: `tracker_id, vehicle_id, valid_from_utc, valid_to_utc`; intervals may be re-bound mid-day.
- Row states: `accepted`, `duplicate`, `conflict`, `invalid`, `unassigned`.
- Import is idempotent on `(shift_id, config_hash, sha256(file))`; raw bytes are retained in SQLite.

### 7.6 Analytics SQLite

Schema version `shiftplan-analytics/1` (`gps.py:51`). Tables include raw files, imports, normalized points, tracker bindings, snapshots, operator events and assignments (see `gps.py`, `protocol.py`). The DB path is a CLI argument; the server does not create it implicitly.

### 7.7 Contractors (`data/contractors.json`)

`{contractors:[{id,name,district:[minlon,minlat,maxlon,maxlat],plows,loaders,trucks,color?}]}`; `_contractors()` tolerates either a top-level array or `{contractors:[...]}` (`server.py:490-496`).

---

## 8. Algorithms

### 8.1 SWGI (plow routing, `shiftplan/plows.py`)

Deterministic static weighted greedy insertion:
- tasks = (edge, pass); static order by descending `priority_weight × length_m`;
- insert each task at the position minimizing the objective increment;
- objective = Σ w·completion + deadhead + wait + overtime; lexicographic tie-break;
- no randomness, so identical inputs produce identical plans (important for snapshots and tests).

### 8.2 HGS (C++17, `backend/hgs/core/`)

Heterogeneous vehicle routing with time windows and multiple depots:
- objective weights (defaults, `instance.hpp:20`): latency 1.0, deadhead 1.0, waiting 0.5, overtime 1000.0, makespan 0.0;
- per-class distance matrices, task ready times/deadlines, vehicle availability windows;
- parameters (`instance.hpp:22-31`): `timeLimit=10 s`, `seed=1`, `popMin=25`, `popGen=40`, `maxIterNoImprove=20000`, `granularK=20`, `nbElite=4`, `nbClose=5`;
- `solve(Instance)` → routes, unassigned tasks, objective components, iterations, trajectory;
- process contract: `hgs - -` (JSON on stdin/stdout), fallback to `hgs in.json out.json` in an ASCII temp dir;
- the Python adapter (`hgs_plows.py`) builds one HGS class per plow, validates width feasibility, sentinel-protects unreachable legs, and post-validates that every task is visited exactly once and that times agree with the Router within tolerance.

### 8.3 Loading/removal simulation (`loading.py`)

Event-driven deterministic simulation:
- a windrow appears when a plow pass completes; volume = length × effective pass width × snow depth;
- queue sorted by readiness, then priority corridor, then id;
- **only `problem.loaders[0]` is used** (see F-01);
- trucks selected by earliest arrival; trip must fit before shift end; dump/unload modelled explicitly;
- leftovers are reported with a reason.

### 8.4 Passes and speed model (`model.py`)

- `passes = ceil(width_m / blade_width_m)`; the last pass is clipped to the remaining width so coverage equals `width_m` exactly.
- work speed = `v_work × min(1, snow_ref/snow) × 1/(1+0.03·|slope|)`, then divided by the approved calibration multiplier.
- clearance constraint: `vehicle_width + clearance_m <= edge.width_m`.

### 8.5 Policies and calibration

- `meta.edge_policy` (or an approved `calibration_profile.edge_policy`) can skip service, reweight priority, or scale travel time (`policy.py`).
- Calibration groups are keyed `"{class}:{mode}"` with an optional `":steep"` suffix; only `status == "approved"` profiles are applied; multipliers above 1 slow the baseline.

### 8.6 GPS analytics

- Import → normalize → classify → tracker binding.
- Map-matching to directed graph edges (`match.py`); comparison against snapshot steps (`compare.py`); operator reasons become calibration signals (`policy_learning.py`); approved profiles are written back into the input `meta` (`workflow.py`).

---

## 9. Frontend

### 9.1 React SPA (`web/`)

- `App.tsx` (787 lines) owns global state: plan, vehicles, GPS, deviations, dump/depot, timeline playback, localStorage persistence, toasts, Excel import.
- `pages/PlannerPanel.tsx` — contractor/bbox/snow/shift form, engine hardcoded to `swgi`, file picker for `.xlsx/.xlsm`, template download `/api/examples/demo_input.xlsx`.
- `pages/AnalyticsPanel.tsx` — GPS/deviations review and reasons.
- `components/MapView.tsx` — MapLibre map, raster tiles `/api/tiles/{z}/{x}/{y}.png`, GeoJSON source from `/api/maps/...?format=geojson&bbox=...`.
- `components/Timeline.tsx`, `components/KpiBar.tsx` — playback and KPI.
- `api.ts` — typed client, per-endpoint timeouts (health 5 s, demo 20 s, graph 30 s, contractors 10 s, build 180 s); demo/contractors/graph calls return `null`/`[]` on error.
- `demo.ts` (28 KB) — plan→UI transforms, GPS deviation derivation, formatting.
- `export.ts` — CSV export.
- Tests: `api.test.ts`, `demo.test.ts`, `features.test.ts` (vitest, not run here — `node_modules` absent).

### 9.2 Legacy frontend (`frontend/`)

Vanilla JS (`app.js`, `api.js`, `plan.js`, `map.js`, `analytics.js`, `gps.js`, `util.js`) plus `index.html` and `city-map.html`. It calls `/api/health`, `/api/maps`, `/api/examples`, `/api/plan`, `/api/city/adapt`. It is still served as a fallback when `web/dist` is missing (`server.py:1071-1073`), and CI checks its syntax and DOM smoke tests (`ci.yml:115-136`).

Important consequence: because `web/dist` was deleted during cleanup, **`http://127.0.0.1:8080/` currently serves the legacy UI, not the React SPA** (F-26).

---

## 10. Build, run, test — verified reality

### 10.1 Run

```bat
pip install -e "backend/shiftplan[test]"
python backend/api/server.py --port 8080 --engine swgi
:: http://127.0.0.1:8080/
```

SPA dev mode (needs network):

```bat
cd web && npm ci && npm run dev   :: http://127.0.0.1:5173, proxy /api and /data to :8080
```

HGS build (optional):

```bat
cmake -S backend/hgs/core -B backend/hgs/core/build -DCMAKE_BUILD_TYPE=Release
cmake --build backend/hgs/core/build --config Release
```

### 10.2 Test results on 2026-12-02

Environment: `.venv` is Python **3.15.2** (created for another project, `hello-python`), with a stale editable `.pth` pointing at the deleted `src/`. `openpyxl` is **not installed**; PyPI is unreachable from the sandbox.

| Command | Result |
|---|---|
| `pytest tests -q -m "not requires_hgs"` (no ignores) | **exit 2**, 2 collection errors (`test_edge_cases.py`, `test_excel_roundtrip.py`) — `ModuleNotFoundError: openpyxl` |
| same, `--ignore=tests/test_edge_cases.py --ignore=tests/test_excel_roundtrip.py` | **162 passed, 1 failed, 4 skipped, 11 deselected** in 12.26 s. The failure is `test_snapshot.py::test_cli_snapshot_from_xlsx_swgi` — `SystemExit: для Excel-входа нужен openpyxl` |
| `pytest tests --collect-only` | **178 tests** across 20 modules; 11 carry `requires_hgs` |
| `python tests/backend/test_server_hardening.py -v` | **15 tests OK** (CORS, HEAD/405, graph full=1 413, HGS path escape, tiles, cp1252 stdout) |
| `python tests/backend/test_scenarios.py -v` | **13 tests OK** (`/api/plans/build` scenarios, generator edge cases) |
| `git lfs ls-files` | `graph_city_data.js` is an LFS pointer; content is present (file starts with `window.GRAPH_DATA=`) |
| HGS binary | **absent** (`backend/hgs/core/build` does not exist) → `requires_hgs` tests skipped, `engine=hgs` returns 422 |
| SPA build/test | **not run** (`web/node_modules` absent; `npm ci` needs network) |

CI (`ci.yml`) installs `[test]` extras, builds HGS on Windows+Ubuntu, runs pytest e2e, python 3.10/3.12 compat, legacy UI checks, SPA build+vitest, city adapter, scenario suites and optional browser e2e. So CI covers more than the local environment, but only CI proves the HGS path.

---

## 11. Findings

### 11.1 Summary table

| ID | Sev | Area | One-line |
|---|---|---|---|
| F-01 | S1 | correctness | Extra loaders are silently ignored; only `loaders[0]` is scheduled |
| F-02 | S2 | API contract | `loaders=0` accepted by `/api/plans/build` but always fails downstream |
| F-03 | S2 | API contract | `ways_per_plow` silently ignored when `engine=hgs` |
| F-04 | S3 | product | Engine is hardcoded to `swgi` in UI; HGS district mode unreachable from UI |
| F-05 | S3 | UX | Excel result always says "движок HGS" regardless of engine |
| F-06 | S4 | UX | HGS demo returns empty analytics arrays |
| F-07 | S3 | correctness | HGS demo hardcodes vehicle params and ignores contractor config |
| F-08 | S2 | security | Request `filename` is joined into a temp path unsanitized (`../` write) |
| F-09 | S3 | security/ops | Excel and HGS temp directories are never deleted |
| F-10 | S3 | security | No auth/rate limit; `0.0.0.0` exposes data tree, planning, tile proxy |
| F-11 | S4 | security | 500 responses leak internal exception text |
| F-12 | S4 | security | Content-type check only runs when `Origin` is present |
| F-13 | S4 | security | CORS trusts any localhost port |
| F-14 | S3 | security | XLSX is parsed without decompression limits (zip-bomb DoS) |
| F-15 | S3 | security | `options.hgs` may point at any executable inside the repo |
| F-16 | — | security | No secrets in the tree; historical Polza key cannot be verified |
| F-17 | S3 | performance | Global `PLAN_LOCK` serializes every plan build |
| F-18 | S3 | performance | Linear nearest-node and full edge scans per HGS demo request |
| F-19 | S3 | performance | 52 MB graph parsed on first request; single-entry cache |
| F-20 | S4 | performance | 820 KB demo JSON + 525 KB duplicate demo JS shipped on every call |
| F-21 | S4 | performance | Tile cache capped per-directory, not globally |
| F-22 | S3 | UX | Excel import has no timeout/abort; UI can hang forever |
| F-23 | S4 | UX | Most API client failures are silent (`null`/`[]`) |
| F-24 | S4 | robustness | Excel client does not validate `ok`/`engine` |
| F-25 | S4 | types | Frontend metrics typing does not match demo-plan payload |
| F-26 | S3 | deployment | Missing `web/dist` silently serves the legacy UI |
| F-27 | S3 | deployment | Two servers default to port 8080 |
| F-28 | S4 | maintainability | Analytics dashboard is a 1,557-line inline HTML/JS/CSS monolith |
| F-29 | S4 | data | Demo plan and demo GPS are separate artifacts that can drift |
| F-30 | S2 | packaging | `openpyxl` only in extras; base install silently loses Excel support |
| F-31 | S3 | environment | Local `.venv` belongs to another project (Python 3.15), stale `.pth` |
| F-32 | S3 | build | `web/node_modules`/`web/dist` absent; build needs network |
| F-33 | S2 | docs | Code/docstrings/tests reference deleted docs (`docs/API.md`, `CONTRACT.md`, ...) |
| F-34 | S4 | repo | Large JSON/JS demo artifacts are committed outside LFS |
| F-35 | S4 | quality | No ESLint config/script for the SPA |
| F-36 | S4 | quality | No ruff/mypy/format config or console scripts for Python |
| F-37 | S4 | quality | Dev scripts are untested and unused by CI |
| F-38 | S2 | tests | `pytest` cannot collect without the `[test]` extra |
| F-39 | S3 | tests | HGS path is only exercised in CI; no local binary |
| F-40 | S3 | CI | No coverage gate, no Python lint job, e2e skipped without Chrome |
| F-41 | S4 | CI | SPA tests have no count/coverage gate |
| F-42 | S4 | CI | Browser e2e is optional → regressions can pass CI |
| F-43 | S4 | tests | No cross-file version consistency test (currently 0.1.0 everywhere) |
| F-44 | S4 | data | Backlog CSV has no status column; 36 rows, labels encode priority/stage/type |
| F-45 | — | docs | Docs were moved to Obsidian; 40 verbatim sources, 13 thematic notes |
| F-46 | S4 | docs | `data/` has no in-repo description after `data/README.md` deletion |

### 11.2 Detailed notes for the high-impact items

#### F-01 — Extra loaders are silently ignored (S1, silent wrong results)

Evidence:
- `backend/shiftplan/shiftplan/loading.py:49-52` — `if not problem.loaders: raise ...; loader = problem.loaders[0]`.
- `backend/shiftplan/shiftplan/plan.py:94` — `loader = problem.loaders[0]` and exactly one loader timeline is emitted.
- `backend/api/server.py:738` — the UI/API accepts `loaders` in `[0, 50]`.

Verified reproduction: duplicate the single loader in `data/examples/input.json` (ids `Погрузчик-01`, `Погрузчик-02`) and call `server._plan_from_payload({"input": data, "engine": "swgi"})`. Output contains only `Погрузчик-01`; metrics are byte-identical to the single-loader run (`loaded_m3=1909.8`, `leftover_m3=1354.2`, `loads=144`). The second loader is dropped without warning.

Impact: any multi-loader plan misrepresents capacity and KPI. The UI exposes up to 50 loaders, so this is reachable by a normal user.

Suggested fix: either schedule every loader (queue per loader, earliest-free assignment, merge timelines) or reject `len(loaders) != 1` explicitly in `validate_problem` and in `/api/plans/build` (with a clear message). Add a regression test with two loaders.

#### F-08 — Unsanitized `filename` in the Excel temp path (S2)

Evidence: `backend/api/server.py:379-385`:
```python
tmpdir = tempfile.mkdtemp(prefix="snegoplan_xlsx_")
xlsx_path = os.path.join(tmpdir, filename or "input.xlsx")
...
with open(xlsx_path, "wb") as handle:
    handle.write(raw)
```
`filename` comes directly from the request body (`server.py:418`). A value like `../../probe.bin` escapes `tmpdir`. Runtime reproduction was blocked because `openpyxl` is missing (the function imports `xlsx_io` before writing), so this is **CODE-verified, not runtime-verified**.

Fix: `safe_name = os.path.basename(filename or "input.xlsx")` and reject names with separators; also consider writing to a fixed name (`input.xlsx`) since the original name is irrelevant after parsing.

#### F-30 / F-38 — `openpyxl` is not a base dependency (S2)

Evidence: `backend/shiftplan/pyproject.toml:12-16` — base `dependencies = ["tzdata; sys_platform == 'win32'"]`; `openpyxl` only in `[excel]` and `[test]`. The README installs `[test]`, so the documented path works, but `pip install .` or a container built from `pyproject` silently loses Excel support. The SPA advertises "Импорт Excel" (`PlannerPanel.tsx:227`), and `/api/plan` returns 422 "для Excel нужен openpyxl".

Verified: without `openpyxl`, `pytest` exits 2 at collection and `test_snapshot::test_cli_snapshot_from_xlsx_swgi` fails.

Fix options: move `openpyxl` to base dependencies (simplest; ~small pure-Python package), or make the UI feature-detect and hide the Excel button when `/api/health` reports no Excel support. Add `excel: bool` to `/api/health`.

#### F-33 — Dangling references to deleted documentation (S2 for maintainability)

After moving docs to Obsidian, the repo still references non-existent files. Verified hits (non-exhaustive):

- `backend/api/server.py:6` — `docs/API.md`; `:440`, `:747` — `backend/hgs/core/README.md`
- `backend/api/__init__.py:6` — `docs/API.md`
- `backend/hgs/tests/gen.py:2` — `../SPEC.md`
- `backend/shiftplan/shiftplan/plan.py:19` — `hgs/SPEC.md`
- `backend/shiftplan/shiftplan/hgs_plows.py:2,77,101,163` — `hgs/SPEC.md`, `backend/hgs/core/README.md`
- `backend/shiftplan/shiftplan/city_graph.py:7,29,301,676` — `CONTRACT.md`
- `backend/shiftplan/shiftplan/analytics/gps.py:4,395`; `analytics/cli.py:16,43`; `analytics/__init__.py:26` — `GPS_CSV.md`
- `backend/shiftplan/shiftplan/simulator/simulate.py:560` — `GPS_CSV.md`
- `backend/shiftplan/tests/conftest.py:26`, `test_hgs_engine.py:43`, `test_snapshot.py:47` — `backend/hgs/core/README.md`
- `backend/shiftplan/tests/test_algorithm_acceptance.py:4` — `docs/legacy/ANALYTICS.md`
- `frontend/index.html:56,58`; `frontend/js/plan.js:73` — `CONTRACT.md`

Fix: update comments/docstrings to the Obsidian path, or add a short `docs/README.md` that says "documentation lives in `C:\Users\Kaban4ick\Knowledge\Projects\Снегоплан\`" so textual references resolve to something. Prefer updating the ~20 references; they are cheap.

#### F-26 — Legacy UI is served silently (S3)

`server.py:1071-1073` prefers `web/dist/index.html`, else `frontend/index.html`. Since `web/dist` was deleted in cleanup and `node_modules` is absent, the running server currently serves the legacy vanilla UI. There is no signal in the response or logs. Fix: either build the SPA in the documented run path, or make the fallback explicit (log a warning, add `X-UI: legacy` header), or remove the legacy fallback once the SPA is mandatory.

#### F-17/F-18/F-19 — Planning scalability (S3)

- A single global `PLAN_LOCK` (`server.py:64`) wraps both SWGI and HGS builds (`server.py:449-456`, `633-640`). With `ThreadingHTTPServer`, two users cannot plan concurrently, and an HGS demo (~6 s + graph clipping) blocks all other builds.
- `_nearest_node` (`server.py:499-510`) is O(N) over ~80k nodes per HGS demo; `_hgs_district_plan` rescans every edge and every geometry point for up to four radius steps (`server.py:528-546`) per request.
- The 52 MB graph is parsed on first use and cached as a single entry (`server.py:195-215`); a cold `/api/maps` or `/api/plans/build` pays the full parse and memory cost.

Fix: spatial index (grid or R-tree) for nodes/edges; precompute coarse edge bboxes; cache the clipped core per (bbox, radius); replace the global lock with per-graph or per-contractor locks, or a small worker queue.

---

## 12. Product backlog (`docs/product/issues.csv`)

Format: `title,description,labels,milestone`. There is **no `status` column**, so "open" cannot be derived from the file; treat all rows as open unless the team says otherwise. Labels encode `track::`, `prio::`, `stage::`, `type::`.

- Rows: **36**
- `track`: map 10, algorithm 12, web 12, infra 2 (some rows carry multiple tracks)
- `prio`: P0 5, P1 16, P2 9 (some rows carry multiple priorities across tracks)
- `type`: docs 7, feature 8, bug 8, chore 5, test 2, security 1
- Milestones: M0–M7

P0 items: `MAP-03`, `MAP-04`, `ALG-03`, `ALG-04`, `WEB-07` (plus `WEB-08` is P1 security).

| ID | Prio | Stage | Type | Track | Title |
|---|---|---|---|---|---|
| MAP-01 | P1 | M0 | docs | map | Инвентаризация источников карты |
| MAP-02 | P1 | M1 | feature | map | JSON-схема и валидатор городского графа |
| MAP-03 | P0 | M2 | bug | map | Канонический city_map с JS-обёрткой |
| MAP-04 | P0 | M3 | bug | map | City -> snapshot: meta + атомарная запись |
| MAP-05 | P1 | M3 | feature | map | Polyline-геометрия рёбер end-to-end |
| MAP-06 | P1 | M3 | feature | map | Snapshot хранит geometry и версию схемы |
| MAP-07 | P1 | M4 | feature | map | Пространственный индекс GPS-матчера |
| MAP-08 | P2 | M4 | feature | map | Светофоры signals_osm/ksodd в роутере |
| MAP-09 | P2 | M6 | chore | map | 52 МБ граф: LFS/артефакт/генератор |
| MAP-10 | P1 | M5 | test | map | Regression-тесты карты и GPS |
| ALG-01 | P1 | M0 | docs | algorithm | Модель задачи, KPI и ограничения |
| ALG-02 | P2 | M1 | feature | algorithm | Семантика truck.shift_end_s |
| ALG-03 | P0 | M2 | bug | algorithm | Тесты без HGS (fixture/marker/swgi) |
| ALG-04 | P0 | M2 | bug | algorithm | Совместимость Python 3.10 (Z-время) |
| ALG-05 | P1 | M3 | bug | algorithm | Excel roundtrip сохраняет калибровку |
| ALG-06 | P1 | M3 | bug | algorithm | Параметризовать target edges в simulate |
| ALG-07 | P1 | M3 | bug | algorithm | Идентичность заданий в compare/audit |
| ALG-08 | P1 | M4 | bug | algorithm | HGS и не-ASCII пути Windows |
| ALG-09 | P1 | M4 | feature | algorithm | Валидация HGS: таймауты, ошибки, качество |
| ALG-10 | P2 | M5 | chore | algorithm | Упаковка: pyproject, extras, lock |
| ALG-11 | P2 | M5 | chore | algorithm | Развести пакеты analytics |
| ALG-12 | P1 | M5 | test | algorithm | Приёмочные и нагрузочные тесты алгоритма |
| WEB-01 | P1 | M0 | docs | web | Пользовательские сценарии, роли, приёмка |
| WEB-02 | P1 | M1 | feature | web | UX/дизайн диспетчерской и city-map |
| WEB-03 | P1 | M1 | docs | web | Зафиксировать HTTP API контракт |
| WEB-04 | P0 | M0 | chore | infra | Репозиторий, метки, milestones, доска |
| WEB-05 | P1 | M4 | feature | web | Большой граф в UI: canvas/LOD/culling |
| WEB-06 | P2 | M4 | security | web | Frontend-аналитика: без XSS/CSV-инъекций |
| WEB-07 | P0 | M5 | security | infra | Отозвать ключ Polza, убрать секрет |
| WEB-08 | P1 | M5 | security | web | Web API hardening (SQLite/XSS/GPS) |
| WEB-09 | P2 | M5 | docs | web | Docs source of truth по entry points |
| WEB-10 | P2 | M6 | test | infra | CI: web/city/lint/python-matrix |
| WEB-11 | P2 | M6 | chore | infra | Cleanup: мёртвый код, ruff/vulture |
| WEB-12 | P1 | M6 | feature | infra | Релиз: версия, запуск, чеклист |
| WEB-13 | P2 | M7 | docs | infra | Post-release: мониторинг и поддержка |
| WEB-14 | P2 | M1 | docs | infra | Onboarding, CONTRIBUTING, шаблоны |

---

## 13. Unknowns / do not assume

1. **Multi-loader was intended?** The data model and validation allow N loaders, the UI exposes N, but the simulation uses one. Is this a deliberate "one loader per shift" constraint or an unfinished feature? Decide before "fixing".
2. **HGS district parameters** (radius, 450 required edges, hardcoded vehicle specs, 6 s budget) are not in any spec now that `backend/hgs/SPEC.md` was moved. Confirm intended values with the owner.
3. **XSS in the analytics dashboard** (`analytics/web.py` builds HTML with inline JS and user-supplied review text). Not audited in depth. Treat as UNKNOWN and test with `<script>`/CSV-injection payloads.
4. **Polza key** (`WEB-07`): no secret exists in the current tree; `git log -S "polza"` only matches commit messages/backlog text. Whether a key was ever committed and needs revocation is a manual/history question.
5. **SPA build/test**: not run here (`node_modules` absent, network blocked). The SPA may or may not compile with the pinned TS 7 / Vite 8.
6. **HGS correctness**: the binary was not built here; CI is the only evidence that it works.
7. **Legacy `frontend/`**: is it scheduled for deletion, or is it the supported fallback? This determines F-26's fix.
8. **Deployment target**: localhost-only pilot vs LAN server. This changes the severity of F-10 (no auth) and F-13 (CORS).

---

## 14. Suggested remediation plan for the next agent

Ordered by risk reduction per unit of work. Each item lists files and acceptance criteria.

### Phase 0 — Make the repo honest (0.5–1 day)

1. **Commit the doc cleanup** (34 deletions, README, test change) or revert it deliberately. The tree is dirty; every later diff is noisy.
2. **Fix dangling doc references** (F-33): update the ~20 `file:line` hits listed in §11.2 to point at the Obsidian vault, or add `docs/README.md` as a pointer. Acceptance: `grep -rn "CONTRACT.md\|GPS_CSV.md\|docs/API.md\|hgs/SPEC.md"` returns only intentional vault references.
3. **Make the test suite collectable from a clean env** (F-30/F-38): either add `openpyxl` to base deps or add a skip guard in the two Excel test modules and make `/api/health` report `excel: false`. Acceptance: `python -m pytest tests -q -m "not requires_hgs"` passes on a venv with only the documented install command.
4. **Sanitize the Excel filename** (F-08): `os.path.basename`, reject separators. Add a unit test that `../../x` cannot escape `tmpdir`.
5. **Delete temp dirs** (F-09): wrap `_input_from_excel` and `_asgi_tempdir`/`run_hgs` in `try/finally: shutil.rmtree(..., ignore_errors=True)`.
6. **Fix the misleading engine label** (F-05) and **min/max loader validation** (F-02): `loaders` min 1 in `_build_demo_plan`, or support 0 explicitly.

### Phase 1 — Correctness (1–2 days)

7. **Resolve F-01.** Preferred: schedule all loaders (per-loader event queues, earliest-free assignment, merge `loader_tl` per loader). Minimum: reject `len(loaders) > 1` with a clear 400 and document the limitation. Acceptance: two loaders produce two timelines and strictly more `loaded_m3` than one loader on `data/examples/input.json`; a regression test asserts both.
8. **Decide the engine policy** (F-04): if HGS is a supported product mode, expose an engine selector and pass `params.engine`; otherwise remove the unreachable HGS district branch or gate it behind a `--engine hgs` API-only path. Acceptance: UI and API agree; no hardcoded `PRODUCT_ENGINE`.
9. **Honor `ways_per_plow` for HGS** (F-03) or remove it from the HGS branch's accepted contract.
10. **Add a plan-schema test** for `/api/plan` and `/api/plans/build` responses (timeline geometry, metrics keys, dump/depot placement) to prevent drift between `plan.py` and `demo.ts`.

### Phase 2 — Security and performance (1–2 days)

11. **Threat-model the deployment** (F-10): document that the server is localhost-only; if LAN is required, add a token/basic auth, bind checks, request size limits and rate limiting for `/api/plan`, `/api/plans/build`, `/api/tiles`.
12. **Stop leaking exception text** in 500 responses (F-11); log server-side, return a generic message.
13. **Add XLSX decompression limits** (F-14): cap entries/total uncompressed size before openpyxl; reject suspicious files.
14. **Spatial index + clipped-core cache** (F-18): precompute node grid and edge bboxes; cache the HGS core per `(bbox, radius)`.
15. **Replace the global `PLAN_LOCK`** with a bounded worker pool or per-graph lock (F-17); keep determinism by serializing only HGS runs that share the same binary/temp state.

### Phase 3 — Product backlog (per the P0 list)

16. `MAP-03` / `MAP-04`: one canonical `load_city_graph` for JSON and `window.GRAPH_DATA`, and city→snapshot with `meta` + atomic write.
17. `ALG-03`: tests without HGS (fixtures/markers/SWGI) so the project is green out of the box.
18. `ALG-04`: Python 3.10 compatibility for `...Z` timestamps; add 3.10 to the local matrix.
19. `WEB-07`: confirm/revoke the leaked key and add a secret-scanning CI step.
20. `WEB-08`: API hardening (SQLite/XSS/GPS) — pair with the XSS audit above.

### Phase 4 — Quality gates

21. Add `ruff` (and optionally `mypy` on `shiftplan`) plus an ESLint config; add jobs to CI (F-35/F-36/F-40).
22. Add a coverage report and a minimum threshold for `shiftplan` (not for the UI).
23. Make browser e2e mandatory (or explicitly `allow_failure`) and fail CI when Chrome is missing on the designated job (F-42).
24. Add a version-sync test across `pyproject.toml`, `shiftplan.__version__`, and `web/package.json` (F-43).

### Acceptance gate for the whole plan

- `python -m pytest tests -q -m "not requires_hgs"` → all pass in a clean documented env.
- `python -m pytest tests -q` → all pass where HGS is built (CI).
- `npm ci && npm run build && npm test` → pass.
- `python tests/backend/test_server_hardening.py` and `test_scenarios.py` → pass.
- No dangling references to deleted files; `README` matches the actual run path.
- No S1/S2 finding left without either a fix or a documented, deliberate exception.

---

## 15. Appendix — verified commands and outputs

All commands were run from the repo root unless noted.

```text
$ git branch --show-current
main

$ git --no-pager log -3 --format="%h %ad %s" --date=short
26368d2 2026-11-25 chore(demo): перегенерировать demo_plan_city.json и demo_gps_city.json (#53)
fbcb522 2026-11-25 test(e2e): пережить холодный старт headless-Chrome в CI (#52)
c76dacc 2026-11-25 test(e2e): дождаться слоя маршрутов до проверки «стартуем без маршрутов» (#51)
```

```text
$ cd backend/shiftplan
$ ../../.venv/Scripts/python.exe -m pytest tests -q -m "not requires_hgs" --maxfail=15
...
ERROR tests/test_edge_cases.py
ERROR tests/test_excel_roundtrip.py
!!! Interrupted: 2 errors during collection !!!
11 deselected, 2 errors in 0.23s        # exit code 2
```

```text
$ cd backend/shiftplan
$ ../../.venv/Scripts/python.exe -m pytest tests -q -m "not requires_hgs" \
    --ignore=tests/test_edge_cases.py --ignore=tests/test_excel_roundtrip.py --maxfail=15
...
FAILED tests/test_snapshot.py::test_cli_snapshot_from_xlsx_swgi - SystemExit: для Excel-входа нужен openpyxl: ...
1 failed, 162 passed, 4 skipped, 11 deselected in 12.26s
```

```text
$ .venv/Scripts/python.exe tests/backend/test_server_hardening.py -v
...
Ran 15 tests in 2.620s
OK
```

```text
$ .venv/Scripts/python.exe tests/backend/test_scenarios.py -v
...
Ran 13 tests in 14.078s
OK
```

```text
$ .venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'backend/shiftplan'); import shiftplan; print(shiftplan.__version__)"
0.1.0
```

```text
$ python -c "import csv; rows=list(csv.reader(open('docs/product/issues.csv',encoding='utf-8-sig'))); print(len(rows)-1)"
36
```

```text
$ git lfs ls-files
c188006ab4 * data/maps/graph_city_data.js
```

```text
$ python -c "import os; print(os.path.exists('web/dist'), os.path.exists('web/node_modules'), os.path.exists('backend/hgs/core/build'))"
False False False
```

```text
$ .venv/Scripts/python.exe -c "... duplicate loader in input.json, call server._plan_from_payload ..."
loaders in input: ['Погрузчик-01', 'Погрузчик-02']
loaders in plan: ['Погрузчик-01']
metrics: {'windrow_volume_m3': 3264.0, 'loaded_m3': 1909.8, 'leftover_m3': 1354.2,
          'loads': 144, 'windrows': 64, 'unreachable': 2, 'makespan_s': 29092.04}
# identical to the single-loader run -> silent drop
```

```text
$ .venv/Scripts/python.exe -c "... server._build_demo_plan with loaders=0 ..."
ERROR ApiError для погрузки нужен хотя бы один погрузчик
# accepted by count() but rejected downstream (make_demo_routes.py:503)
```

---

## 16. One-paragraph executive summary

Snegoplan is a working local pilot with a surprisingly broad surface: a stdlib HTTP API, a deterministic SWGI planner, a C++ HGS adapter, a snapshot/versioning layer, a GPS analytics pipeline with SQLite and a calibration workflow, plus two frontends (React SPA and legacy vanilla JS) and a 52 MB LFS city graph. The main risks are not crashes but **silent semantic errors**: multiple loaders are ignored (F-01), engine/`ways_per_plow` parameters are ignored (F-03/F-04), the UI labels every Excel plan as HGS (F-05), and Excel support is missing from the base install (F-30). Security is acceptable for a localhost pilot (no secrets, localhost-only CORS, path-traversal-safe reads) but has two real gaps: an unsanitized temp filename (F-08) and a complete absence of auth/rate limits if the server is ever exposed (F-10). The codebase is cleanly layered and heavily tested (178 pytest tests, plus scenario suites, plus CI that builds HGS), but the local environment cannot reproduce CI because `openpyxl` and the HGS binary are missing and the checked-in `.venv` belongs to another project. The highest-leverage next steps are: make the repo honest (fix dangling doc refs, sanitize the filename, delete temp dirs), resolve the loader/engine semantics, and only then continue with the existing P0 backlog (city_map canonicalization, snapshot atomicity, HGS-free tests, Python 3.10 Z-time, key revocation, hardening).
