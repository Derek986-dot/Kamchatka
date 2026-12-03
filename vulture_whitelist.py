"""Vulture whitelist: names used dynamically or only from tests/CLI entry points.

Vulture reads this file as a plain module; referencing a name here marks it as
used. Keep it small and document every entry.

The gate runs with ``min_confidence = 90`` (see ``[tool.vulture]``). Only
definite (100%) findings need an entry here; the noisy 60% bucket (FastAPI
route handlers, pydantic fields/validators, ``http.server`` overrides) is
intentionally below the threshold. Deeper 60%-level cleanup is tracked as
WEB-11 in docs/product/BACKLOG.md.
"""

from __future__ import annotations

# FastAPI path parameter of the catch-all ``/api/{full_path:path}`` route. The
# value is supplied by the framework, not read in the handler body.
full_path  # pyright: ignore[reportUndefinedVariable, reportUnusedExpression]

# ``BaseHTTPRequestHandler.log_message(self, fmt, *args)`` override: ``fmt`` is
# part of the stdlib signature and must stay unused for a quiet local server.
fmt  # pyright: ignore[reportUndefinedVariable, reportUnusedExpression]
