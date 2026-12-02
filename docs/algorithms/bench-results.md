# Benchmark Results

| engine | wall_s | makespan_s | loaded_m3 | status |
|--------|--------|------------|-----------|--------|

Файл перегенерируется командой `uv run poe bench --write-doc`
(`scripts/bench_engines.py`): по умолчанию сравниваются `swgi` и `hgs` на
`data/examples/input.json`. Строки появляются после прогона; без собранного
HGS соответствующий движок показывает статус недоступности.
