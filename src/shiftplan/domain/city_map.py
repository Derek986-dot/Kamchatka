"""Backward-compatible exports for the canonical city graph adapter."""

from .city_graph import (
    CityMapError,
    build_shiftplan_input,
    direction_width,
    load_city_graph,
    load_scenario,
    load_signal_points,
    main,
    validate_city_graph,
)

__all__ = [
    "CityMapError",
    "build_shiftplan_input",
    "direction_width",
    "load_city_graph",
    "load_scenario",
    "load_signal_points",
    "main",
    "validate_city_graph",
]

if __name__ == "__main__":
    raise SystemExit(main())
