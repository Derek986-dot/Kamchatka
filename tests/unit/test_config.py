"""Движок один — HGS; LNS и прочие удалены."""

import pytest
from pydantic import ValidationError

from shiftplan.core.config import ENGINES, Settings


def test_only_hgs_engine_is_supported():
    assert ENGINES == ("hgs",)
    assert "lns" not in ENGINES
    assert "swgi" not in ENGINES


def test_default_engine_rejects_removed_lns():
    with pytest.raises(ValidationError):
        Settings(default_engine="lns")


def test_default_engine_accepts_supported_engines():
    for engine in ENGINES:
        assert Settings(default_engine=engine).default_engine == engine


def test_serve_cli_rejects_lns_engine():
    from shiftplan.cli import _serve

    with pytest.raises(SystemExit):
        _serve(["--engine", "lns"])
