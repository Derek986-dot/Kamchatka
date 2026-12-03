"""T2.12: HgsDistrictConfig из data/contractors.json и один HGS-план района."""

import json
from pathlib import Path

import pytest

from shiftplan.domain.city_map import load_city_graph
from shiftplan.engines.hgs_cpp import HgsBinaryNotFoundError, resolve_hgs_binary
from shiftplan.services import hgs_district
from shiftplan.services.hgs_district import (
    ANALYTICS_NOT_AVAILABLE,
    HgsDistrictConfig,
    UnsupportedParameterError,
)

pytestmark = pytest.mark.requires_hgs

ROOT = Path(__file__).resolve().parents[2]
CONTRACTORS = ROOT / "data" / "contractors.json"
CITY_GRAPH = ROOT / "data" / "maps" / "graph_city_data.js"


@pytest.fixture(autouse=True)
def _require_hgs_binary():
    """Без собранного HGS всё файло скипается по маркеру requires_hgs."""
    try:
        resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        pytest.skip("бинарник HGS не собран (см. docs/algorithms/hgs.md)")


def _contractor(contractor_id: str = "mup") -> dict:
    data = json.loads(CONTRACTORS.read_text(encoding="utf-8"))
    return next(item for item in data["contractors"] if item["id"] == contractor_id)


def test_config_comes_from_contractor_not_hardcoded():
    contractor = _contractor("dorservice")
    config = HgsDistrictConfig.from_contractor(contractor)
    assert (config.plows, config.loaders, config.trucks) == (
        contractor["plows"],
        contractor["loaders"],
        contractor["trucks"],
    )
    assert config.district == tuple(contractor["district"])
    assert config.time_limit_s == 6.0
    assert config.seed == 1
    assert all(1.5 <= step <= 3.0 for step in config.core_radius_steps_km)
    assert config.max_priority_edges <= 450


def test_ways_per_plow_is_unsupported_for_hgs():
    with pytest.raises(UnsupportedParameterError) as error:
        hgs_district.reject_unsupported_parameters({"ways_per_plow": 4})
    assert error.value.code == "unsupported_parameter"


def test_one_district_plan_has_analytics_or_explicit_diagnostic():
    graph = load_city_graph(str(CITY_GRAPH))
    contractor = _contractor("mup")
    response = hgs_district.build_district_demo(graph, contractor)

    assert response["engine"] == "hgs"
    assert response["plan"]["vehicles"], "HGS вернул план без машин"
    assert response["bbox"] == list(contractor["district"])

    analytics = response["analytics"]
    if analytics:
        assert analytics.get("gps"), "analytics объявлен непустым, но gps пуст"
    else:
        codes = {item.get("code") for item in response["diagnostics"]}
        assert ANALYTICS_NOT_AVAILABLE in codes, (
            "analytics пуст без диагностики analytics_not_available"
        )
