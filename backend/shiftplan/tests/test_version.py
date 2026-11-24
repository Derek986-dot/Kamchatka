# -*- coding: utf-8 -*-
"""WEB-12: версия продукта в одном источнике и в /api/health."""
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan import __version__  # noqa: E402


def test_pyproject_and_package_version_match():
    with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
        text = f.read()
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match, "в pyproject.toml нет [project] version"
    assert match.group(1) == __version__


def test_api_version_comes_from_package():
    server_path = os.path.normpath(
        os.path.join(ROOT, "..", "api", "server.py"))
    spec = importlib.util.spec_from_file_location(
        "kamchatka_api_server_version_test", server_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.API_VERSION == __version__
    assert module.Handler.server_version == "SnegoplanAPI/" + __version__


def test_release_doc_exists_and_mentions_version():
    path = os.path.normpath(os.path.join(ROOT, "..", "..", "docs",
                                         "RELEASE.md"))
    assert os.path.isfile(path), "нет docs/RELEASE.md (WEB-12)"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    assert f"v{__version__}" in text
    assert "/api/health" in text
    assert "v0.1.0" in text
