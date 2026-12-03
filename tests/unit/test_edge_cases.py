"""Стресс-тесты: пустые/битые входы дают понятный результат, не падение.

Покрывают план (нет плугов/погрузчиков, нулевые ставки, дубли id),
GPS-импорт (NaN/inf, наивное время, дубли колонок) и Excel (битый JSON,
пустые числа, текстовые булевы значения).
"""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.analytics import gps  # noqa: E402
from shiftplan.analytics.compare import compare_plan  # noqa: E402
from shiftplan.domain.model import Problem  # noqa: E402
from shiftplan.services import excel as xlsx_io  # noqa: E402
from tests.support.greedy_planner import build_greedy_plan  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "data", "examples", "input.json"))


def _base():
    with open(INPUT, encoding="utf-8") as f:
        return json.load(f)


def _with(path, value):
    data = _base()
    keys = path.split(".")
    cur = data
    for key in keys[:-1]:
        cur = cur[int(key)] if isinstance(cur, list) else cur[key]
    last = keys[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value
    return data


def _plan(data):
    return build_greedy_plan(Problem(data))


# ------------------------------------------------------------------ план
def test_empty_edges_gives_empty_plan():
    plan = _plan(_with("edges", []))
    assert plan["road_events"] == []
    assert plan["metrics"]["total"]["makespan_s"] == 0.0


def test_no_plows_is_clear_error():
    with pytest.raises(ValueError, match="плуг"):
        _plan(_with("vehicles.plows", []))


def test_no_loaders_is_clear_error():
    with pytest.raises(ValueError, match="погрузчик"):
        _plan(_with("vehicles.loaders", []))


def test_zero_loader_rate_is_clear_error():
    with pytest.raises(ValueError, match="cycle_s"):
        _plan(_with("vehicles.loaders.0.cycle_s", 0))


def test_zero_truck_capacity_is_clear_error():
    with pytest.raises(ValueError, match="capacity_m3"):
        _plan(_with("vehicles.trucks.0.capacity_m3", 0))


def test_shift_bounds_are_validated():
    with pytest.raises(ValueError, match="shift_end_s"):
        _plan(_with("vehicles.plows.0.shift_end_s", -1))


def test_duplicate_ids_and_bad_numbers_are_validated():
    with pytest.raises(ValueError, match="повторно"):
        _plan(_with("edges.1.id", "A1"))
    with pytest.raises(ValueError, match="length_m"):
        _plan(_with("edges.0.length_m", -5))
    with pytest.raises(ValueError, match="width_m"):
        _plan(_with("edges.0.width_m", None))


def test_priority_weight_must_cover_edges():
    with pytest.raises(ValueError, match="priority"):
        _plan(_with("meta.priority_weights", {"1": 10.0}))


def test_no_trucks_means_all_leftovers():
    plan = _plan(_with("vehicles.trucks", []))
    assert plan["loads"] == []
    assert plan["metrics"]["total"]["leftover_m3"] > 0


# ------------------------------------------------------------------ GPS
def _gps_import(tmp_path, text):
    csv_path = tmp_path / "g.csv"
    csv_path.write_bytes(text.encode("utf-8"))
    trk = tmp_path / "t.csv"
    trk.write_text(
        "tracker_id,vehicle_id,valid_from_utc,valid_to_utc\nT,V,2026-11-22T00:00:00Z,\n",
        encoding="utf-8",
    )
    return gps.import_gps(
        str(tmp_path / "a.sqlite"), str(csv_path), shift_id="zone/2026-11-23", trackers=str(trk)
    )


def test_gps_empty_and_duplicate_headers(tmp_path):
    with pytest.raises(gps.ImportError_):
        _gps_import(tmp_path, "")
    with pytest.raises(gps.ImportError_, match="дублирующиеся"):
        _gps_import(
            tmp_path, "tracker_id,tracker_id,timestamp,lat,lon\nT,X,2026-11-23T09:00:00Z,53,158\n"
        )


def test_gps_nan_inf_and_naive_are_invalid(tmp_path):
    report = _gps_import(
        tmp_path,
        "tracker_id,timestamp,lat,lon\n"
        "T,2026-11-23T09:00:00Z,nan,158\n"
        "T,2026-11-23T09:01:00Z,53,inf\n"
        "T,2026-11-23T09:02:00Z,53,158\n"
        "T,2026-11-23T09:03:00,53,158\n",
    )
    assert report["counts"] == {
        "accepted": 1,
        "duplicate": 0,
        "conflict": 0,
        "invalid": 3,
        "unassigned": 0,
    }


def test_gps_header_only_is_empty_not_crash(tmp_path):
    report = _gps_import(tmp_path, "tracker_id,timestamp,lat,lon\n")
    assert report["counts"]["accepted"] == 0
    assert report["total_rows"] == 0


# ------------------------------------------------------------------ compare
def test_compare_empty_store_is_clear_error():
    with pytest.raises(ValueError, match="versions"):
        compare_plan({"observed_passages": [], "fragments": [], "gaps": []}, {"versions": []})


def test_compare_tolerates_missing_times():
    store = {
        "versions": [
            {
                "plan_version_id": "pv-1",
                "effective_from_utc": "2026-11-23T00:00:00Z",
                "steps": [{"step_id": "s1", "vehicle_id": "v", "type": "work", "edge_ids": ["A1"]}],
            }
        ]
    }
    result = compare_plan(
        {
            "observed_passages": [
                {
                    "vehicle_id": "v",
                    "edge_id": "A1",
                    "confidence": 0.9,
                    "fragment_id": "f",
                },  # нет entry_utc
                {
                    "vehicle_id": "v",
                    "edge_id": "A1",
                    "confidence": 0.9,
                    "fragment_id": "f",
                    "entry_utc": "2026-11-23T01:00:00Z",
                },
            ],
            "fragments": [{"point_count": 2}],
            "gaps": [],
        },
        store,
    )
    assert result["metrics"]["assigned_passes"] == 0
    assert result["schema_version"] == "shiftplan-analysis/1"


# ------------------------------------------------------------------ Excel
def test_excel_bad_calibration_json(tmp_path):
    data = _base()
    data["meta"]["calibration_profile"] = {"status": "approved", "version": "x", "groups": {}}
    src = tmp_path / "i.json"
    src.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    xlsx = tmp_path / "i.xlsx"
    xlsx_io.export(str(src), str(xlsx))

    from openpyxl import load_workbook

    wb = load_workbook(xlsx)
    ws = wb["meta"]
    for row in ws.iter_rows(min_row=2):
        if row[0].value == "calibration_profile_json":
            row[1].value = "{bad"  # pyright: ignore[reportAttributeAccessIssue]
    wb.save(xlsx)

    with pytest.raises(ValueError, match="calibration_profile_json"):
        xlsx_io.import_xlsx(str(xlsx), str(tmp_path / "o.json"))


def test_excel_empty_number_and_text_boolean(tmp_path):
    xlsx = tmp_path / "i.xlsx"
    out = tmp_path / "o.json"
    xlsx_io.export(INPUT, str(xlsx))
    from openpyxl import load_workbook

    wb = load_workbook(xlsx)
    edges = wb["edges"]
    header = [c.value for c in edges[1]]
    id_col = header.index("id") + 1
    length_col = header.index("length_m") + 1
    required_col = header.index("required") + 1
    for row in edges.iter_rows(min_row=2):
        if row[id_col - 1].value == "A1":
            row[length_col - 1].value = None
            row[required_col - 1].value = "FALSE"  # pyright: ignore[reportAttributeAccessIssue]
    wb.save(xlsx)
    with pytest.raises(ValueError, match="length_m"):
        xlsx_io.import_xlsx(str(xlsx), str(out))


def test_all_edges_unreachable_gives_explicit_plan():
    data = _base()
    data["edges"] = [
        {
            "id": "ISO",
            "from_node": 8,
            "to_node": 9,
            "length_m": 300.0,
            "width_m": 6.0,
            "snow_cm": 4,
            "slope_pct": 0,
            "priority": 3,
            "required": True,
        }
    ]
    plan = _plan(data)
    assert plan["road_events"] == []
    assert {u["edge_id"] for u in plan["unreachable"]} == {"ISO"}
    assert plan["unreachable"][0]["reason"]


def test_zero_snow_plan_has_zero_volume():
    data = _base()
    for edge in data["edges"]:
        edge["snow_cm"] = 0
    plan = _plan(data)
    assert plan["metrics"]["total"]["windrow_volume_m3"] == 0
    assert plan["metrics"]["total"]["loaded_m3"] == 0
    assert all(w["volume_m3"] == 0 for w in plan["windrows"])


def test_zero_length_shift_means_no_loading():
    data = _base()
    data["vehicles"]["loaders"][0]["shift_end_s"] = 0.0
    plan = _plan(data)
    assert plan["loads"] == []
    assert plan["metrics"]["total"]["leftover_m3"] > 0


def test_cli_bad_json_is_clean(tmp_path, capsys):
    from shiftplan import cli

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    rc = cli.main([str(bad), str(tmp_path / "out.json")])
    assert rc == 2
    assert "ошибка" in capsys.readouterr().err


@pytest.mark.requires_hgs
def test_cli_negative_hgs_limit_is_clean(tmp_path, capsys, hgs_binary):
    from shiftplan import cli

    rc = cli.main([INPUT, str(tmp_path / "out.json"), "--hgs", hgs_binary, "--hgs-time-limit", "0"])
    assert rc == 2
    assert "time_limit" in capsys.readouterr().err
