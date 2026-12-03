"""Канонические причины backend и SPA не должны расходиться (TZ §2.2)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_reason_codes_match_web() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/check_reason_parity.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
