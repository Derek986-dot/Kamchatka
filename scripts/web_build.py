#!/usr/bin/env python3
"""Build the SPA (T6.1): npm ci + npm run build in web/."""

import os
import shutil
import subprocess
import sys

from _console import use_utf8

use_utf8()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def _npm():
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        raise SystemExit("npm не найден в PATH: установите Node.js/npm")
    return npm


def run(*args):
    command = [_npm(), *args]
    print("+", " ".join(command), flush=True)
    return subprocess.run(command, cwd=WEB).returncode


def main():
    if not os.path.isdir(WEB):
        raise SystemExit(f"нет каталога web/: {WEB}")
    if run("ci", "--no-audit", "--no-fund"):
        return 1
    if run("run", "build"):
        return 1
    index = os.path.join(WEB, "dist", "index.html")
    if not os.path.isfile(index):
        print(f"сборка не создала {index}", file=sys.stderr)
        return 1
    print("web-build: OK ->", index)
    return 0


if __name__ == "__main__":
    sys.exit(main())
