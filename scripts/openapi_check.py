#!/usr/bin/env python3
"""Regenerate and verify the committed OpenAPI snapshot (T4.8).

``docs/openapi.json`` is generated from ``app.openapi()``. Running this script
without flags validates the current document and fails when it is stale:

    PYTHONPATH=src python scripts/openapi_check.py

Use ``--update`` to rewrite the snapshot after an intentional schema change.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from _console import use_utf8
from openapi_spec_validator import validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
OUTPUT = os.path.join(ROOT, "docs", "openapi.json")


def _build_schema() -> dict:
    if SRC not in sys.path:
        sys.path.insert(0, SRC)
    from shiftplan.api.app import create_app

    return create_app().openapi()


def _render(schema: dict) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    use_utf8()
    parser = argparse.ArgumentParser(description="Validate docs/openapi.json against the app")
    parser.add_argument(
        "--update",
        action="store_true",
        help="rewrite docs/openapi.json with the current schema",
    )
    args = parser.parse_args(argv)

    schema = _build_schema()
    try:
        validate(schema)
    except Exception as exc:  # noqa: BLE001 - report any validator failure as a failed check
        print(f"openapi-check: схема невалидна: {exc}", file=sys.stderr)
        return 1

    rendered = _render(schema)
    current = None
    if os.path.isfile(OUTPUT):
        with open(OUTPUT, encoding="utf-8") as stream:
            current = stream.read()

    if current == rendered:
        print(f"openapi-check: OK -> {os.path.relpath(OUTPUT, ROOT)}")
        return 0

    if args.update:
        os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
        with open(OUTPUT, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(rendered)
        print(f"openapi-check: обновлён {os.path.relpath(OUTPUT, ROOT)}")
        return 0

    print("openapi-check: docs/openapi.json устарел.", file=sys.stderr)
    print(
        "Подсказка: если схема изменилась намеренно, перегенерируйте снимок:",
        file=sys.stderr,
    )
    print("  PYTHONPATH=src python scripts/openapi_check.py --update", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
