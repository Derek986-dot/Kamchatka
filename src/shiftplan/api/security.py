"""Write-request origin guard helpers (TZ 4.3, CSRF hardening)."""

from __future__ import annotations

from urllib.parse import urlparse

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})
WRITE_METHODS = frozenset({"POST"})


def is_local_origin(origin: str) -> bool:
    """True for ``http(s)://localhost:port`` and ``http(s)://127.0.0.1:port``."""
    try:
        parsed = urlparse(origin)
    except (AttributeError, ValueError):
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    return parsed.hostname in LOCAL_HOSTS
