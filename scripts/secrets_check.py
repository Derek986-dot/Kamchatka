#!/usr/bin/env python3
"""Secrets scan (T5.3).

Runs ``gitleaks`` when it is installed (the strongest check, including git
history). Otherwise falls back to a lightweight working-tree scan for
high-signal credential formats: a missing tool must not hide a committed key,
but the fallback never pretends to be history-aware.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

from _console import use_utf8

use_utf8()

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 2 * 1024 * 1024
SKIP_DIRS = {
    ".git",
    ".venv",
    ".venv.stale",
    "node_modules",
    "dist",
    "build",
    ".worktrees",
    "__pycache__",
}

# Match real-looking values, not bare mentions of a variable name. The pattern
# text itself does not match this rule (a backslash follows the name).
PATTERNS = [
    ("polza", re.compile(r"POLZA_API_KEY\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}")),
    ("sk_token", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github_token", re.compile(r"ghp_[A-Za-z0-9]{30,}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
]


def _mask(token: str) -> str:
    if len(token) <= 8:
        return "*" * len(token)
    return token[:4] + "*" * (len(token) - 8) + token[-4:]


def _tracked_files() -> list[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        result = None
    if result is not None and result.stdout:
        names = result.stdout.decode("utf-8", "replace").split("\0")
        return [ROOT / name for name in names if name]

    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        files.append(path)
    return files


def scan() -> list[tuple[Path, int, str, str]]:
    hits: list[tuple[Path, int, str, str]] = []
    own = Path(__file__).resolve()
    for path in _tracked_files():
        try:
            if path.resolve() == own:
                continue
            if path.stat().st_size > MAX_BYTES:
                continue
            data = path.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:8192]:
            continue
        text = data.decode("utf-8", "ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, pattern in PATTERNS:
                for match in pattern.finditer(line):
                    hits.append((path.relative_to(ROOT), lineno, name, _mask(match.group())))
    return hits


def main() -> int:
    gitleaks = shutil.which("gitleaks")
    if gitleaks:
        print("secrets-check: using gitleaks", flush=True)
        return subprocess.run(
            [gitleaks, "detect", "--no-banner", "--redact", "--source", str(ROOT)]
        ).returncode

    print(
        "secrets-check: gitleaks not installed; using the built-in working-tree "
        "scan (install gitleaks for a history-wide check)",
        flush=True,
    )
    hits = scan()
    if not hits:
        print("secrets-check: OK (no gitleaks installed; built-in scan clean)")
        return 0

    print("secrets-check: potential secrets found:", file=sys.stderr)
    for path, lineno, name, masked in sorted(hits):
        print(f"  {path}:{lineno}: [{name}] {masked}", file=sys.stderr)
    print("Remove the secret and rotate it. Do not commit it.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
