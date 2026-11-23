# -*- coding: utf-8 -*-
"""Python 3.10+: суффикс ``Z`` разбирается так же, как ``+00:00``."""
import os
import sys
from datetime import timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.analytics.gps import parse_timestamp  # noqa: E402
from shiftplan.timeutil import parse_iso8601  # noqa: E402


def test_z_suffix_is_utc():
    dt = parse_iso8601("2026-11-22T12:00:00Z")
    assert dt.tzinfo is not None
    assert dt.utcoffset().total_seconds() == 0
    assert dt.astimezone(timezone.utc).hour == 12


def test_lowercase_z_and_offset_agree():
    assert parse_iso8601("2026-11-22T12:00:00z") == \
        parse_iso8601("2026-11-22T12:00:00+00:00")


def test_gps_timestamp_accepts_z():
    assert parse_timestamp("2026-11-22T12:00:00Z").isoformat() == \
        "2026-11-22T12:00:00+00:00"


def test_gps_timestamp_rejects_naive():
    try:
        parse_timestamp("2026-11-22T12:00:00")
    except ValueError as exc:
        assert "UTC" in str(exc) or "смещ" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("наивное время должно отклоняться")
