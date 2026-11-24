"""Compatibility CLI for the canonical shiftplan.city_graph module."""
import os
import sys

PACKAGE_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shiftplan")
if PACKAGE_ROOT not in sys.path:
    sys.path.insert(0, PACKAGE_ROOT)

from shiftplan.city_graph import (  # noqa: E402,F401
    CityMapError, build_shiftplan_input, direction_width, load_city_graph,
    load_scenario, load_signal_points, main, validate_city_graph,
)

if __name__ == "__main__":
    raise SystemExit(main())
