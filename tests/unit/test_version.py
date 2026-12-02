"""WEB-12/F-43: версия продукта в одном источнике."""

import json
import re
from pathlib import Path

from shiftplan import __version__

ROOT = Path(__file__).resolve().parents[2]


def test_pyproject_and_package_version_match():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match, "в pyproject.toml нет [project] version"
    assert match.group(1) == __version__


def test_web_package_version_matches():
    package = json.loads((ROOT / "web" / "package.json").read_text(encoding="utf-8"))
    assert package["version"] == __version__
