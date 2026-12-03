"""Общие фикстуры: единая точка разрешения HGS и маркер requires_hgs."""

import pytest

from shiftplan.engines.hgs_cpp import HgsBinaryNotFoundError, resolve_hgs_binary


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "requires_hgs: нужен собранный бинарник HGS (без него тест skip)"
    )


@pytest.fixture(scope="session")
def hgs_binary():
    try:
        return resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        pytest.skip("бинарник HGS не собран (см. docs/algorithms/hgs.md)")
