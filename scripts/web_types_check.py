#!/usr/bin/env python3
"""Generated SPA types check (T6.2).

Regenerates TypeScript types from docs/openapi.json and fails on diff. Until the
FastAPI app lands (WP4) there is no committed OpenAPI file, so the check reports
SKIP instead of failing a task that cannot exist yet.
"""

import os
import shutil
import subprocess
import sys
import tempfile

from _console import use_utf8

use_utf8()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
SPEC = os.path.join(ROOT, "docs", "openapi.json")
OUTPUT = os.path.join(WEB, "src", "api", "generated.ts")


def main():
    if not os.path.isfile(SPEC):
        print("web-types-check: SKIP -- docs/openapi.json missing (WP4 not merged yet)")
        return 0
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise SystemExit("npx не найден в PATH: установите Node.js/npm")
    fd, staged = tempfile.mkstemp(prefix="generated-", suffix=".ts", dir=os.path.dirname(OUTPUT))
    os.close(fd)
    try:
        code = subprocess.run([npx, "openapi-typescript", SPEC, "-o", staged], cwd=WEB).returncode
        if code:
            return code
        with open(staged, encoding="utf-8") as stream:
            fresh = stream.read()
        existing = ""
        if os.path.isfile(OUTPUT):
            with open(OUTPUT, encoding="utf-8") as stream:
                existing = stream.read()
        if fresh != existing:
            print(
                "web-types-check: docs/openapi.json и web/src/api/generated.ts расходятся; "
                "запустите npm run gen:api",
                file=sys.stderr,
            )
            return 1
    finally:
        if os.path.exists(staged):
            os.unlink(staged)
    print("web-types-check: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
