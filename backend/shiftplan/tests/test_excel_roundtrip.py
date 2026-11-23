# -*- coding: utf-8 -*-
"""Excel roundtrip: approved-калибровка не теряется (F-07 / ALG-05)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import xlsx_io  # noqa: E402
from shiftplan.model import Problem  # noqa: E402
from shiftplan.snapshot import cost_profile_fingerprint  # noqa: E402

INPUT = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "examples",
                                      "input.json"))

PROFILE = {
    "schema_version": "shiftplan-calibration/1",
    "version": "CP-roundtrip",
    "status": "approved",
    "groups": {
        "plow:work": {"multiplier": 1.25},
        "plow:work:steep": {"multiplier": 1.5},
    },
}


def _with_profile(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    data["meta"]["calibration_profile"] = PROFILE
    return data


def test_excel_roundtrip_preserves_approved_profile(tmp_path):
    src = tmp_path / "input_profile.json"
    src.write_text(json.dumps(_with_profile(INPUT), ensure_ascii=False),
                   encoding="utf-8")
    xlsx = tmp_path / "input.xlsx"
    out = tmp_path / "imported.json"

    assert xlsx_io.export(str(src), str(xlsx)) == 0
    assert xlsx_io.import_xlsx(str(xlsx), str(out)) == 0

    imported = json.loads(out.read_text(encoding="utf-8"))
    assert imported["meta"]["calibration_profile"] == PROFILE

    before = Problem(_with_profile(INPUT))
    after = Problem(imported)
    assert cost_profile_fingerprint(before) == cost_profile_fingerprint(after)
    baseline = Problem(json.load(open(INPUT, encoding="utf-8")))
    edge = before.edges[0]
    assert before.work_speed_ms(before.plows[0], edge) != \
        baseline.work_speed_ms(baseline.plows[0], edge)
    assert after.work_speed_ms(after.plows[0], edge) == \
        before.work_speed_ms(before.plows[0], edge)
