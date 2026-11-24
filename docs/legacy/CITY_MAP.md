# City-map adapter

`shiftplan.city_graph` is the single implementation for turning the city graph and a shift scenario into planner input. `shiftplan.city_map` and `backend/city_map.py` are CLI and compatibility wrappers. The loader accepts JSON and the `window.GRAPH_DATA={...};` wrapper without executing JavaScript.

## Run

```bat
cd backend\shiftplan
python -m shiftplan.city_map ..\..\data\maps\graph_city_data.js ^
  ..\..\data\examples\city_map_scenario_smoke.json out\input_city.json ^
  --diag out\diag_city.json ^
  --signals ..\..\data\maps\signals_osm.js ^
  --signals ..\..\data\maps\signals_ksodd.js
python -m shiftplan.cli out\input_city.json out\plan_city.json ^
  --engine swgi --snapshot out\snapshot_city.json
```

The root compatibility command is:

```bat
python backend\city_map.py data\maps\graph_city_data.js ^
  data\examples\city_map_scenario_smoke.json out\input_city.json
```

The city CLI accepts `--snow-cm`, `--bbox`, `--edges-file`, repeatable
`--signals FILE`, `--signal-radius-m`, `--zone`, `--tz`, `--scale-start-utc`,
and `--diag`. Signals may be JS arrays, JSON arrays, GeoJSON points, or CSV.
Coordinate points snap to the nearest graph node within 30 m by default;
duplicates collapse by node. Delay is explicit `avg_delay_s`, else `cycle_s/2`,
else 20 s. Unmatched items (including KSODD address rows without coordinates)
are reported in `diag.signals`.

The graph validator checks unique node/edge IDs, WGS84 coordinates, valid edge
endpoints, positive lengths/lanes/widths, valid `oneway`, and optional polyline
geometry. Invalid edges report their ID and field. Use `data/README.md` for the
schema and Git LFS fallback instructions for the large graph.

The planner requires `meta.scale_start_utc` when `--snapshot` is requested.
Pass `zone`, `tz`, and `scale_start_utc` in the scenario's `meta` or via the
city CLI. Plan and snapshot files are staged and validated before either final
path is replaced; a failed second replacement restores the first output.
