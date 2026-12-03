#!/usr/bin/env python3
"""Паритет канонических причин между backend и SPA (TZ §2.2).

Читает ``CANONICAL_REASONS`` из ``src/shiftplan/analytics/reasons.py`` и
коды массива ``CANONICAL_REASONS`` из ``web/src/reasons.ts``. Падает при
расхождении, чтобы SPA и backend не разъехались.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

from _console import use_utf8

use_utf8()

ROOT = Path(__file__).resolve().parent.parent
PY_SOURCE = ROOT / "src" / "shiftplan" / "analytics" / "reasons.py"
TS_SOURCE = ROOT / "web" / "src" / "reasons.ts"


def python_reasons() -> list[str]:
    tree = ast.parse(PY_SOURCE.read_text(encoding="utf-8"))
    for node in tree.body:
        target = None
        value = None
        if isinstance(node, ast.Assign):
            for item in node.targets:
                if isinstance(item, ast.Name) and item.id == "CANONICAL_REASONS":
                    target = item
            value = node.value
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "CANONICAL_REASONS"
        ):
            target = node.target
            value = node.value
        if target is not None and value is not None:
            return [str(entry) for entry in ast.literal_eval(value)]
    raise SystemExit("reason-parity: CANONICAL_REASONS не найден в reasons.py")


def web_reasons() -> list[str]:
    text = TS_SOURCE.read_text(encoding="utf-8")
    match = re.search(
        r"CANONICAL_REASONS\s*=\s*\[(.*?)\]\s*as\s+const",
        text,
        re.DOTALL,
    )
    if not match:
        raise SystemExit("reason-parity: CANONICAL_REASONS не найден в web/src/reasons.ts")
    body = re.sub(r"//[^\n]*", "", match.group(1))
    return re.findall(r"[\"']([^\"']+)[\"']", body)


def main() -> int:
    python_codes = python_reasons()
    web_codes = web_reasons()
    if python_codes != web_codes:
        print("reason-parity: расхождение канонических причин", file=sys.stderr)
        print(f"  python: {python_codes}", file=sys.stderr)
        print(f"  web:    {web_codes}", file=sys.stderr)
        return 1
    print(f"reason-parity: OK ({len(python_codes)} кодов)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
