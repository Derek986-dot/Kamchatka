#!/usr/bin/env python3
"""SPA quality gate (T6.1): typecheck, unit tests, production build."""

import os
import shutil
import subprocess
import sys

from _console import use_utf8

use_utf8()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def _tool(name):
    found = shutil.which(name) or shutil.which(name + ".cmd")
    if not found:
        raise SystemExit(f"{name} не найден в PATH: установите Node.js/npm")
    return found


def run(command):
    print("+", " ".join(command), flush=True)
    return subprocess.run(command, cwd=WEB).returncode


def main():
    npm = _tool("npm")
    npx = _tool("npx")
    failed = 0
    failed |= run([npx, "tsc", "--noEmit"])
    failed |= run([npx, "eslint", "src", "--max-warnings", "0"])
    failed |= run([npm, "test"])
    failed |= run([npm, "run", "build"])
    index = os.path.join(WEB, "dist", "index.html")
    if not os.path.isfile(index):
        print(f"сборка не создала {index}", file=sys.stderr)
        failed = 1
    if failed:
        print("web-check: FAILED", file=sys.stderr)
        return 1
    print("web-check: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
