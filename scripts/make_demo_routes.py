#!/usr/bin/env python3
"""Backward-compatible demo generator entry point.

The implementation moved to ``shiftplan.services.demo`` (T3.5). This module
stays so existing scripts and tests that import ``make_demo_routes`` keep
working; new code should import ``shiftplan.services.demo``.
"""

from shiftplan.services.demo import (
    DEFAULT_GRAPH,
    Router,
    build_analytics,
    build_plan,
    graph_version,
    load_graph,
    main,
    snow_profile,
)

__all__ = [
    "DEFAULT_GRAPH",
    "Router",
    "build_analytics",
    "build_plan",
    "graph_version",
    "load_graph",
    "main",
    "snow_profile",
]


if __name__ == "__main__":
    raise SystemExit(main())
