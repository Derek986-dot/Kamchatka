# -*- coding: utf-8 -*-
"""Общие фикстуры: единая точка разрешения HGS и маркер requires_hgs."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.hgs_plows import HgsBinaryNotFoundError, resolve_hgs_binary


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "requires_hgs: нужен собранный бинарник HGS (без него тест skip)")


@pytest.fixture(scope="session")
def hgs_binary():
    try:
        return resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        pytest.skip("бинарник HGS не собран (см. backend/hgs/core/README.md)")
