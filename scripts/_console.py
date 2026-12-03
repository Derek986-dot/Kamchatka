"""Shared console setup for the developer scripts.

Windows consoles default to cp1252, which cannot encode the Russian messages
these scripts print. Reconfigure the standard streams to UTF-8 where the
interpreter supports it.
"""

import contextlib
import sys


def use_utf8():
    """Force UTF-8 output, tolerating streams without ``reconfigure``."""
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding="utf-8", errors="replace")  # pyright: ignore[reportAttributeAccessIssue]
