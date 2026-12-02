#!/usr/bin/env python3
"""F-33: найти ссылки на документацию, которых нет в репозитории.

Сканирует код, тесты и конфиги (не сами markdown-файлы) на упоминания путей
вида ``docs/...``, ``backend/...``, ``GPS_CSV.md`` и проверяет, что файл
существует. Документация переезжает в ``docs/`` в WP8; этот инструмент нужен,
чтобы переезд не оставил висячих ссылок.

Запуск::

    uv run poe docs-check
    python scripts/check_docs_refs.py --root .

Код возврата 0, если висячих ссылок нет; иначе 1 и список находок.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

# Каталоги, которые не являются исходниками проекта.
SKIP_DIRS = {
    ".git",
    ".venv",
    ".venv.stale",
    ".worktrees",
    "__pycache__",
    "node_modules",
    "_hgs_probe",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
}

# Расширения файлов, в которых ищем ссылки на документацию.
SCAN_EXTS = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".cjs",
    ".mjs",
    ".html",
    ".toml",
    ".yml",
    ".yaml",
    ".json",
    ".css",
    ".cfg",
    ".ini",
}

# Путь с явным префиксом проекта и документным расширением.
PATH_RE = re.compile(
    r"(?<![\w./-])"
    r"((?:docs|backend|native|scripts|tests|web|frontend|data)"
    r"/[\w./%+-]+\.(?:md|json|ya?ml|toml))"
)
# Голое имя известного документа (CONTRACT.md, GPS_CSV.md, ...).
BARE_RE = re.compile(r"(?<![\w./-])((?:CONTRACT|GPS_CSV|SPEC|ANALYTICS)\.md)")


def iter_source_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if os.path.splitext(name)[1].lower() in SCAN_EXTS:
                yield os.path.join(dirpath, name)


def build_basename_index(root: str) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            index.setdefault(name, []).append(os.path.join(dirpath, name))
    return index


def resolve(root: str, source_file: str, ref: str, basenames: dict[str, list[str]]) -> bool:
    if ref.startswith(("http://", "https://", "//")):
        return True
    # Путь от корня проекта.
    if os.path.isfile(os.path.join(root, ref)):
        return True
    # Путь относительно самого файла (для относительных ссылок).
    if os.path.isfile(os.path.join(os.path.dirname(source_file), ref)):
        return True
    # Голое имя: ищем файл с таким basename где угодно в проекте.
    return bool(basenames.get(ref))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="корень проекта")
    parser.add_argument("--quiet", action="store_true", help="печатать только итог")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    basenames = build_basename_index(root)
    dangling: list[tuple[str, int, str]] = []

    for path in iter_source_files(root):
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, 1):
            for match in (*PATH_RE.finditer(line), *BARE_RE.finditer(line)):
                ref = match.group(1)
                if not resolve(root, path, ref, basenames):
                    dangling.append((os.path.relpath(path, root), lineno, ref))

    if dangling:
        if not args.quiet:
            print("Dangling documentation references (F-33):", file=sys.stderr)
            for rel, lineno, ref in dangling:
                print(f"  {rel}:{lineno}: {ref}", file=sys.stderr)
        print(f"docs-check: {len(dangling)} dangling reference(s)", file=sys.stderr)
        return 1

    if not args.quiet:
        print("docs-check: no dangling references")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
