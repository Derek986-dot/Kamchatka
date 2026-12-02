#!/usr/bin/env python3
"""HGS local quality gate (T2.9): harness + requires_hgs contract tests.

Fails (non-zero) when the binary is missing or any check fails, so it can be a
mandatory local task (``uv run poe hgs-check``).
"""

import os
import subprocess
import sys

from _console import use_utf8

use_utf8()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "native", "hgs", "tests", "run_tests.py")


def _binary():
    configured = os.environ.get("SNEGOPLAN_HGS_BIN") or os.environ.get("SHIFTPLAN_HGS")
    if configured and os.path.isfile(configured):
        return configured
    build_dir = os.path.join(ROOT, "native", "hgs", "build")
    for name in ("hgs.exe", "hgs"):
        candidate = os.path.join(build_dir, name)
        if os.path.isfile(candidate):
            return candidate
    return None


def _run(command):
    print("+", " ".join(command), flush=True)
    return subprocess.run(command, cwd=ROOT).returncode


def main():
    binary = _binary()
    if binary is None:
        print(
            "HGS binary not found. Build it first: uv run poe hgs-build",
            file=sys.stderr,
        )
        return 1

    failed = _run([sys.executable, HARNESS, "--hgs", binary, "--quick"])
    env = dict(os.environ)
    env["SNEGOPLAN_HGS_BIN"] = binary
    contract = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-m", "requires_hgs"],
        cwd=ROOT,
        env=env,
    ).returncode
    if failed or contract:
        print(f"hgs-check failed (harness={failed}, contract={contract})", file=sys.stderr)
        return 1
    print("hgs-check: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
