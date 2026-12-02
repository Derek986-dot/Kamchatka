"""Проверки пакетного импорта GPS (shiftplan/analytics/gps.py, cli.py).

Запуск из shiftplan:  python -m pytest tests -q
Покрывают приёмку задания №2: повтор файла (идемпотентность), точки вне
порядка (нормализация по времени фиксации), неверные координаты,
конфликт строк, пустые опциональные поля, перепривязка трекера в середине
дня, переход через календарную дату, непривязанные записи, сохранение
сырых байт и сверку ключей со снимком плана (контракт с №1).
"""

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.analytics import cli, gps  # noqa: E402

SHIFT_ID = "kamchatka-demo/2026-11-23"

# справочник: TRK-1 → П-01 до 21:00 UTC, далее → П-02 (перепривязка);
# TRK-2 → Самосвал-01 всегда; TRK-3 нет (непривязанный).
TRACKERS_CSV = (
    "tracker_id,vehicle_id,valid_from_utc,valid_to_utc\n"
    "TRK-1,П-01,2026-11-22T12:00:00Z,2026-11-23T21:00:00Z\n"
    "TRK-1,П-02,2026-11-23T21:00:00Z,\n"
    "TRK-2,Самосвал-01,2026-11-22T12:00:00Z,\n"
)

SNAPSHOT_STORE = {
    "store_schema": "shiftplan-snapshot-store/1",
    "zone": "kamchatka-demo",
    "graph": {"version": "g" * 40, "nodes": [], "edges": []},
    "versions": [
        {
            "plan_version_id": "PV-000000000001",
            "shift_id": SHIFT_ID,
            "vehicles": [{"id": "П-01"}, {"id": "П-02"}, {"id": "Самосвал-01"}],
        }
    ],
}

# +12:00 — календарная дата в файле на день позже UTC.
GPS_CSV = (
    "tracker_id,timestamp,lat,lon,source_point_id,accuracy_m,speed_kmh,"
    "heading_deg,ignition,equipment_state\n"
    # out-of-order: сначала более поздняя точка
    "TRK-1,2026-11-23T09:00:20+12:00,53.0010,158.6010,P-2,,13.1,92,on,plowing\n"
    "TRK-1,2026-11-23T09:00:00+12:00,53.0000,158.6000,P-1,5.0,12.5,90,on,plowing\n"
    # дубль принятой строки
    "TRK-1,2026-11-23T09:00:00+12:00,53.0000,158.6000,P-1,5.0,12.5,90,on,plowing\n"
    # конфликт: тот же трекер и момент, другие координаты
    "TRK-1,2026-11-23T09:00:00+12:00,53.0099,158.6099,P-9,5.0,12.5,90,on,plowing\n"
    # невалидные координаты
    "TRK-1,2026-11-23T09:00:40+12:00,91.0,158.6,,,,,,\n"
    "TRK-2,2026-11-23T09:01:00+12:00,53.0100,158.6100,P-3,7.0,0.0,,off,\n"
    # непривязанный трекер
    "TRK-9,2026-11-23T09:01:30+12:00,53.02,158.62,,,,,,\n"
)


@pytest.fixture()
def paths(tmp_path):
    gps_path = tmp_path / "gps.csv"
    gps_path.write_bytes(GPS_CSV.encode("utf-8"))  # байт-в-байт, без \r\n
    trk_path = tmp_path / "trackers.csv"
    trk_path.write_text(TRACKERS_CSV, encoding="utf-8")
    snap_path = tmp_path / "snapshot.json"
    snap_path.write_text(json.dumps(SNAPSHOT_STORE, ensure_ascii=False), encoding="utf-8")
    return {
        "gps": str(gps_path),
        "trackers": str(trk_path),
        "db": str(tmp_path / "analytics.sqlite"),
        "snapshot": str(snap_path),
        "raw": GPS_CSV.encode("utf-8"),
    }


def _import(paths, **kw):
    kw.setdefault("snapshot_store", SNAPSHOT_STORE)
    return gps.import_gps(
        paths["db"], paths["gps"], shift_id=SHIFT_ID, trackers=paths["trackers"], **kw
    )


# ------------------------------------------------------------------ приёмка
def test_import_counts_and_states(paths):
    report = _import(paths)
    assert report["reused"] is False
    assert report["counts"] == {
        "accepted": 3,
        "duplicate": 1,
        "conflict": 1,
        "invalid": 1,
        "unassigned": 1,
    }
    assert report["total_rows"] == 7
    assert report["shift_id"] == SHIFT_ID
    # конфликт диагностируем: виден в отчёте с причиной
    conf = report["problems"]["conflict"]
    assert conf[0]["row"] == 5
    assert "координаты" in conf[0]["problem"]
    assert "отсутствует в справочнике" in report["problems"]["unassigned"][0]["problem"]
    assert "lat" in report["problems"]["invalid"][0]["problem"]


def test_repeat_import_is_idempotent(paths):
    first = _import(paths)
    second = _import(paths)
    assert second["reused"] is True
    assert second["import_id"] == first["import_id"]
    db = gps.open_db(paths["db"])
    try:
        n = db.execute(
            "SELECT COUNT(*) c FROM gps_points WHERE import_id=?", (first["import_id"],)
        ).fetchone()["c"]
        assert n == 7  # точки не задублировались
    finally:
        db.close()


def test_same_file_other_shift_is_new_package(paths):
    first = _import(paths)
    other = gps.import_gps(
        paths["db"], paths["gps"], shift_id="kamchatka-demo/2026-11-24", trackers=paths["trackers"]
    )
    assert other["import_id"] != first["import_id"]


def test_config_change_is_new_package(paths):
    first = _import(paths)
    other = _import(paths, config={"profile": "v2"})
    assert other["reused"] is False
    assert other["import_id"] != first["import_id"]
    assert other["config"] == {"profile": "v2"}


def test_points_normalized_by_fix_time(paths):
    report = _import(paths)
    pts = gps.list_points(open_db_close(paths), report["import_id"])
    assert [p["seq"] for p in pts] == [0, 1, 2]
    times = [p["fix_utc"] for p in pts]
    assert times == sorted(times)
    # +12:00 → UTC: 09:00:00+12:00 == 2026-11-22T21:00:00Z
    assert pts[0]["fix_utc"] == "2026-11-22T21:00:00Z"
    # порядок файла: P-2 была первой строкой, P-1 — второй; после
    # нормализации P-1 идёт раньше
    assert pts[0]["source_point_id"] == "P-1"
    assert pts[1]["source_point_id"] == "P-2"


def open_db_close(paths):
    return gps.open_db(paths["db"])


def test_midday_tracker_rebinding(paths, tmp_path):
    csv_text = (
        "tracker_id,timestamp,lat,lon\n"
        # до 21:00 UTC → П-01
        "TRK-1,2026-11-23T20:59:59Z,53.0,158.6\n"
        # с 21:00 UTC → П-02 (перепривязка)
        "TRK-1,2026-11-23T21:00:00Z,53.0001,158.6001\n"
    )
    p = tmp_path / "rebind.csv"
    p.write_text(csv_text, encoding="utf-8")
    report = gps.import_gps(paths["db"], str(p), shift_id=SHIFT_ID, trackers=paths["trackers"])
    db = gps.open_db(paths["db"])
    try:
        rows = gps.list_points(db, report["import_id"])
    finally:
        db.close()
    assert [r["vehicle_id"] for r in rows] == ["П-01", "П-02"]


def test_calendar_rollover_utc_order(paths, tmp_path):
    # точки по обе стороны от UTC-полуночи; локальная дата (+12) уже
    # следующая. Порядок — строго по моменту фиксации в UTC.
    csv_text = (
        "tracker_id,timestamp,lat,lon\n"
        "TRK-2,2026-11-23T23:59:50Z,53.0,158.6\n"
        "TRK-2,2026-11-24T00:00:10Z,53.0002,158.6002\n"
        "TRK-2,2026-11-23T23:59:30Z,53.0001,158.6001\n"
    )
    p = tmp_path / "rollover.csv"
    p.write_text(csv_text, encoding="utf-8")
    report = gps.import_gps(paths["db"], str(p), shift_id=SHIFT_ID, trackers=paths["trackers"])
    db = gps.open_db(paths["db"])
    try:
        rows = gps.list_points(db, report["import_id"])
    finally:
        db.close()
    assert [r["fix_utc"] for r in rows] == [
        "2026-11-23T23:59:30Z",
        "2026-11-23T23:59:50Z",
        "2026-11-24T00:00:10Z",
    ]


def test_optional_fields_empty_become_null(paths):
    report = _import(paths)
    db = gps.open_db(paths["db"])
    try:
        rows = gps.list_points(db, report["import_id"])
    finally:
        db.close()
    p2 = next(r for r in rows if r["source_point_id"] == "P-2")
    assert p2["accuracy_m"] is None  # пустое опциональное поле
    assert p2["speed_kmh"] == 13.1 and p2["heading_deg"] == 92.0
    assert p2["ignition"] == "on" and p2["equipment_state"] == "plowing"
    p3 = next(r for r in rows if r["source_point_id"] == "P-3")
    assert p3["heading_deg"] is None and p3["equipment_state"] is None


def test_raw_bytes_stored(paths):
    report = _import(paths)
    db = gps.open_db(paths["db"])
    try:
        blob = db.execute(
            "SELECT content FROM raw_files WHERE import_id=?", (report["import_id"],)
        ).fetchone()["content"]
    finally:
        db.close()
    assert blob == paths["raw"]


def test_source_point_id_conflict(paths, tmp_path):
    csv_text = (
        "tracker_id,timestamp,lat,lon,source_point_id\n"
        "TRK-2,2026-11-23T09:00:00Z,53.0,158.6,X-1\n"
        "TRK-2,2026-11-23T09:00:30Z,53.1,158.7,X-1\n"
    )
    p = tmp_path / "src_conflict.csv"
    p.write_text(csv_text, encoding="utf-8")
    report = gps.import_gps(paths["db"], str(p), shift_id=SHIFT_ID, trackers=paths["trackers"])
    assert report["counts"]["conflict"] == 1
    db = gps.open_db(paths["db"])
    try:
        rows = gps.list_points(db, report["import_id"], state="conflict")
    finally:
        db.close()
    assert "source_point_id" in rows[0]["problem"]


# ------------------------------------------------------------------ контракт с №1
def test_snapshot_key_validation(paths):
    _import(paths)  # совпадающий shift_id — ок
    bad = dict(SNAPSHOT_STORE)
    bad["versions"] = [dict(SNAPSHOT_STORE["versions"][0], shift_id="kamchatka-demo/2026-11-24")]
    with pytest.raises(gps.ImportError_):
        gps.import_gps(
            paths["db"],
            paths["gps"],
            shift_id=SHIFT_ID,
            trackers=paths["trackers"],
            snapshot_store=bad,
        )
    # машина справочника не из снимка — отклонить
    trk = tmp_path_trk(paths)
    with pytest.raises(gps.ImportError_):
        gps.import_gps(
            paths["db"],
            paths["gps"],
            shift_id=SHIFT_ID,
            trackers=trk,
            snapshot_store=SNAPSHOT_STORE,
        )


def tmp_path_trk(paths):
    import tempfile

    d = tempfile.mkdtemp()
    p = os.path.join(d, "t.csv")
    with open(p, "w", encoding="utf-8") as f:
        f.write(
            "tracker_id,vehicle_id,valid_from_utc,valid_to_utc\n"
            "TRK-1,НЕТ-В-ПЛАНЕ,2026-11-22T12:00:00Z,\n"
        )
    return p


# ------------------------------------------------------------------ CLI
def test_cli_roundtrip(paths, capsys):
    rc = cli.main(
        [
            "import",
            paths["gps"],
            "--db",
            paths["db"],
            "--shift-id",
            SHIFT_ID,
            "--trackers",
            paths["trackers"],
            "--snapshot",
            paths["snapshot"],
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    imp = out["import_id"]
    assert out["counts"]["accepted"] == 3

    rc = cli.main(["report", imp, "--db", paths["db"]])
    assert rc == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["import_id"] == imp

    rc = cli.main(["points", imp, "--db", paths["db"]])
    assert rc == 0
    pts = json.loads(capsys.readouterr().out)
    assert [p["seq"] for p in pts] == [0, 1, 2]

    rc = cli.main(["points", imp, "--db", paths["db"], "--state", "conflict"])
    assert rc == 0
    conf = json.loads(capsys.readouterr().out)
    assert len(conf) == 1 and conf[0]["state"] == "conflict"


def test_cli_bad_csv_returns_2(paths, capsys):
    bad = os.path.join(os.path.dirname(paths["gps"]), "bad.csv")
    with open(bad, "w", encoding="utf-8") as f:
        f.write("a,b,c\n1,2,3\n")
    rc = cli.main(
        [
            "import",
            bad,
            "--db",
            paths["db"],
            "--shift-id",
            SHIFT_ID,
            "--trackers",
            paths["trackers"],
        ]
    )
    assert rc == 2
    assert "ошибка" in capsys.readouterr().err


# ------------------------------------------------------------------ справочник
def test_tracker_directory_errors(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text(
        "tracker_id,vehicle_id,valid_from_utc,valid_to_utc\n"
        "T,V,2026-11-23T21:00:00Z,2026-11-23T20:00:00Z\n",
        encoding="utf-8",
    )
    with pytest.raises(gps.ImportError_):
        gps.load_tracker_directory(str(p))
    p2 = tmp_path / "no_to.csv"
    p2.write_text("tracker_id,vehicle_id,valid_from_utc\n", encoding="utf-8")
    with pytest.raises(gps.ImportError_):
        gps.load_tracker_directory(str(p2))


def test_overlapping_intervals_unassigned(paths, tmp_path):
    csv_text = (
        "tracker_id,vehicle_id,valid_from_utc,valid_to_utc\n"
        "TRK-5,П-01,2026-11-22T12:00:00Z,2026-11-24T12:00:00Z\n"
        "TRK-5,П-02,2026-11-23T00:00:00Z,\n"
    )
    trk = tmp_path / "overlap.csv"
    trk.write_text(csv_text, encoding="utf-8")
    gps_text = "tracker_id,timestamp,lat,lon\nTRK-5,2026-11-23T09:00:00Z,53,158\n"
    g = tmp_path / "o.csv"
    g.write_text(gps_text, encoding="utf-8")
    report = gps.import_gps(paths["db"], str(g), shift_id=SHIFT_ID, trackers=str(trk))
    assert report["counts"]["unassigned"] == 1
    assert "перекрытие" in report["problems"]["unassigned"][0]["problem"]
