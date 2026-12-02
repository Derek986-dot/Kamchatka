"""Ядро пакетного импорта GPS (аналитика смены).

Формат входа — UTF-8 CSV (описание см. ``GPS_CSV.md`` в этом пакете):

- обязательные колонки: ``tracker_id, timestamp, lat, lon``;
- опциональные: ``source_point_id, accuracy_m, speed_kmh, heading_deg,
  ignition, equipment_state`` — неизвестные значения пустые (NULL);
- время — ISO 8601 с обязательным UTC-смещением (например
  ``2026-11-23T08:00:00+12:00`` или ``...Z``).

Справочник трекер → машина — CSV с колонками ``tracker_id, vehicle_id,
valid_from_utc, valid_to_utc`` (интервалы действия в UTC; пустой
``valid_to_utc`` — открытый интервал). Перепривязка трекера в середине
дня задаётся вторым интервалом: точка привязывается к машине интервала,
покрывающего момент фиксации.

Классификация строк одного файла (состояние ``gps_points.state``):

- ``accepted``     — валидна, привязана; участвует в нормализованном
                     порядке (``seq`` по времени фиксации, UTC);
- ``duplicate``    — точная копия уже принятой строки импорта
                     (тот же трекер, момент и координаты);
- ``conflict``     — тот же ключ (трекер, момент) или тот же
                     ``source_point_id``, но другое содержимое;
- ``invalid``      — невалидные координаты/время/обязательные поля;
- ``unassigned``   — трекер не найден в справочнике или интервал
                     не покрывает момент фиксации (либо перекрытие
                     интервалов — неоднозначная привязка).

Сырые байты файла сохраняются в ``raw_files`` — повторная обработка
возможна без исходника. Отчёт — счётчики по состояниям и причины
отбраковки (поле ``problem``), конфликтующие строки диагностируемы.

Идемпотентность: уникальный ключ пакета — ``(shift_id, config_hash,
sha256 файла)``. Повтор импорта возвращает существующий пакет
(``reused=True``), ничего не перезаписывая. Конфигурация импорта —
произвольный JSON-объект (версии обработки, пороги), хэшируется
канонически.
"""

import csv
import hashlib
import io
import json
import os
import sqlite3
from datetime import datetime, timezone

from ..core.timeutil import parse_iso8601

SCHEMA_VERSION = "shiftplan-analytics/1"

REQUIRED_HEADERS = ("tracker_id", "timestamp", "lat", "lon")
OPTIONAL_HEADERS = (
    "source_point_id",
    "accuracy_m",
    "speed_kmh",
    "heading_deg",
    "ignition",
    "equipment_state",
)
FLOAT_FIELDS = ("accuracy_m", "speed_kmh", "heading_deg")
TEXT_FIELDS = ("source_point_id", "ignition", "equipment_state")

TRACKER_HEADERS = ("tracker_id", "vehicle_id", "valid_from_utc", "valid_to_utc")

STATES = ("accepted", "duplicate", "conflict", "invalid", "unassigned")


class ImportError_(RuntimeError):
    """Импорт не выполнен: понятная ошибка без внутренних деталей."""


# ------------------------------------------------------------------ время
def _iso(dt):
    """Нормализация в UTC, формат с ``Z`` (единый вид для SQLite)."""
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_timestamp(value):
    """ISO 8601 с обязательным UTC-смещением -> datetime в UTC.

    Без смещения время неоднозначно — строка невалидна."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("пустая метка времени")
    try:
        dt = parse_iso8601(value)
    except (TypeError, ValueError):
        raise ValueError(f"не ISO 8601: {value!r}") from None
    if dt.tzinfo is None:
        raise ValueError(f"нет UTC-смещения: {value!r}")
    return dt.astimezone(timezone.utc)


# ------------------------------------------------------------------ SQLite
_SCHEMA = """
CREATE TABLE IF NOT EXISTS imports (
    import_id     TEXT PRIMARY KEY,
    shift_id      TEXT NOT NULL,
    source_name   TEXT NOT NULL,
    sha256        TEXT NOT NULL,
    config_hash   TEXT NOT NULL,
    config_json   TEXT NOT NULL,
    imported_at_utc TEXT NOT NULL,
    counts_json   TEXT NOT NULL,
    UNIQUE (shift_id, config_hash, sha256)
);
CREATE TABLE IF NOT EXISTS raw_files (
    import_id TEXT PRIMARY KEY REFERENCES imports(import_id),
    content   BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS tracker_bindings (
    import_id     TEXT NOT NULL REFERENCES imports(import_id),
    tracker_id    TEXT NOT NULL,
    vehicle_id    TEXT NOT NULL,
    valid_from_utc TEXT NOT NULL,
    valid_to_utc   TEXT
);
CREATE TABLE IF NOT EXISTS gps_points (
    point_pk        INTEGER PRIMARY KEY AUTOINCREMENT,
    import_id       TEXT NOT NULL REFERENCES imports(import_id),
    row_no          INTEGER NOT NULL,
    state           TEXT NOT NULL,
    seq             INTEGER,
    tracker_id      TEXT,
    fix_utc         TEXT,
    lat             REAL,
    lon             REAL,
    source_point_id TEXT,
    accuracy_m      REAL,
    speed_kmh       REAL,
    heading_deg     REAL,
    ignition        TEXT,
    equipment_state TEXT,
    vehicle_id      TEXT,
    problem         TEXT
);
CREATE INDEX IF NOT EXISTS idx_points_import ON gps_points(import_id, state);
"""


def open_db(path):
    """Подключение к SQLite-хранилищу аналитики (схема создаётся при
    первом обращении)."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


# ------------------------------------------------------------------ хэши
def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _config_hash(config):
    canon = json.dumps(config or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ справочник
def load_tracker_directory(path):
    """CSV справочник трекер → машина с интервалами действия в UTC.

    Колонки: ``tracker_id, vehicle_id, valid_from_utc, valid_to_utc``
    (пустой ``valid_to_utc`` — открытый интервал). Возвращает список
    интервалов ``{tracker_id, vehicle_id, valid_from, valid_to}``.
    """
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise ImportError_(f"{path}: пустой справочник трекеров")
    header = [h.strip().lower() for h in rows[0]]
    missing = [h for h in TRACKER_HEADERS if h not in header]
    if missing:
        raise ImportError_(f"{path}: нет колонок {missing}; ожидаются {list(TRACKER_HEADERS)}")
    dupes = sorted({h for h in header if header.count(h) > 1 and h})
    if dupes:
        raise ImportError_(f"{path}: дублирующиеся колонки {dupes}")
    col = {h: header.index(h) for h in TRACKER_HEADERS}
    intervals = []
    for i, row in enumerate(rows[1:], start=2):

        def cell(name):
            v = row[col[name]].strip() if col[name] < len(row) else ""
            return v or None

        tracker, vehicle = cell("tracker_id"), cell("vehicle_id")
        if not tracker or not vehicle:
            raise ImportError_(f"{path}: строка {i}: пустые tracker_id/vehicle_id")
        try:
            frm = parse_timestamp(cell("valid_from_utc"))
        except ValueError as e:
            raise ImportError_(f"{path}: строка {i}: valid_from_utc: {e}")
        to_raw = cell("valid_to_utc")
        try:
            to = parse_timestamp(to_raw) if to_raw else None
        except ValueError as e:
            raise ImportError_(f"{path}: строка {i}: valid_to_utc: {e}")
        if to is not None and to <= frm:
            raise ImportError_(f"{path}: строка {i}: valid_to_utc не позже valid_from_utc")
        intervals.append(
            {"tracker_id": tracker, "vehicle_id": vehicle, "valid_from": frm, "valid_to": to}
        )
    if not intervals:
        raise ImportError_(f"{path}: справочник без интервалов")
    return intervals


def _bind(intervals, tracker_id, fix_utc):
    """Машина по справочнику на момент фиксации. None + причина, если
    привязки нет (неизвестный трекер, интервал не покрывает, перекрытие)."""
    by_tracker = [b for b in intervals if b["tracker_id"] == tracker_id]
    if not by_tracker:
        return None, "трекер отсутствует в справочнике"
    cover = [
        b
        for b in by_tracker
        if b["valid_from"] <= fix_utc and (b["valid_to"] is None or fix_utc < b["valid_to"])
    ]
    if not cover:
        return None, "интервал привязки не покрывает момент фиксации"
    if len(cover) > 1:
        return None, "перекрытие интервалов привязки, неоднозначная машина"
    return cover[0]["vehicle_id"], None


# ------------------------------------------------------------------ строки CSV
def _parse_rows(data):
    """Разбор CSV-байт в список словарей (значения — строки, strip).

    Проверяет наличие обязательных колонок; пустые строки пропускает."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportError_("файл не UTF-8") from None
    try:
        reader = csv.reader(io.StringIO(text))
        rows = [r for r in reader if any(c.strip() for c in r)]
    except csv.Error as e:
        raise ImportError_(f"не разобран как CSV: {e}") from None
    if not rows:
        raise ImportError_("CSV без строк")
    header = [h.strip().lower() for h in rows[0]]
    missing = [h for h in REQUIRED_HEADERS if h not in header]
    if missing:
        raise ImportError_(
            f"нет обязательных колонок {missing}; ожидаются "
            f"{list(REQUIRED_HEADERS)} + опциональные "
            f"{list(OPTIONAL_HEADERS)}"
        )
    dupes = sorted({h for h in header if header.count(h) > 1 and h})
    if dupes:
        raise ImportError_(f"дублирующиеся колонки: {dupes}")
    col = {h: header.index(h) for h in header}

    def parse(row):
        rec = {}
        for name in list(REQUIRED_HEADERS) + list(OPTIONAL_HEADERS):
            idx = col.get(name)
            v = row[idx].strip() if idx is not None and idx < len(row) else ""
            rec[name] = v or None
        return rec

    return [parse(r) for r in rows[1:]]


def _classify(records, intervals):
    """Классификация строк файла по состояниям.

    Возвращает список записей gps_points (без import_id/seq) в исходном
    порядке файла. Ключи дублей/конфликтов: (tracker_id, fix_utc) и
    source_point_id."""
    out = []
    seen_fix = {}  # (tracker, fix_utc) -> (lat, lon)
    seen_source = {}  # source_point_id -> (lat, lon)
    for row_no, rec in enumerate(records, start=2):  # +1 на заголовок
        item = {
            "row_no": row_no,
            "state": None,
            "seq": None,
            "tracker_id": rec["tracker_id"],
            "fix_utc": None,
            "lat": None,
            "lon": None,
            "source_point_id": rec["source_point_id"],
            "accuracy_m": None,
            "speed_kmh": None,
            "heading_deg": None,
            "ignition": rec["ignition"],
            "equipment_state": rec["equipment_state"],
            "vehicle_id": None,
            "problem": None,
        }
        out.append(item)

        # --- валидация
        problem = None
        if not rec["tracker_id"]:
            problem = "пустой tracker_id"
        fix = None
        if problem is None:
            try:
                fix = parse_timestamp(rec["timestamp"])
            except ValueError as e:
                problem = f"timestamp: {e}"
        lat = lon = None
        if problem is None:
            try:
                lat, lon = float(rec["lat"]), float(rec["lon"])
            except (TypeError, ValueError):
                problem = "lat/lon не числа"
        if problem is None and not (-90.0 <= lat <= 90.0):
            problem = f"lat вне [-90, 90]: {lat}"
        if problem is None and not (-180.0 <= lon <= 180.0):
            problem = f"lon вне [-180, 180]: {lon}"
        if problem is None:
            for name in FLOAT_FIELDS:
                raw = rec[name]
                if raw is None:
                    continue
                try:
                    item[name] = float(raw)
                except ValueError:
                    problem = f"{name} не число: {raw!r}"
                    break
        if problem is not None:
            item["state"] = "invalid"
            item["problem"] = problem
            continue

        item["fix_utc"] = _iso(fix)
        item["lat"], item["lon"] = lat, lon

        # --- дубли и конфликты
        key_fix = (rec["tracker_id"], item["fix_utc"])
        coords = (lat, lon)
        src = rec["source_point_id"]
        prev_fix = seen_fix.get(key_fix)
        prev_src = seen_source.get(src) if src else None
        if prev_fix is not None and prev_fix != coords:
            item["state"] = "conflict"
            item["problem"] = "тот же трекер и момент, другие координаты"
            continue
        if src and prev_src is not None and prev_src != coords:
            item["state"] = "conflict"
            item["problem"] = "тот же source_point_id, другое содержимое"
            continue
        if (prev_fix is not None and prev_fix == coords) or (
            src and prev_src is not None and prev_src == coords
        ):
            # точная копия уже принятой строки импорта
            item["state"] = "duplicate"
            item["problem"] = "точная копия принятой строки импорта"
            continue
        seen_fix.setdefault(key_fix, coords)
        if src:
            seen_source.setdefault(src, coords)

        # --- привязка трекера
        vehicle, reason = _bind(intervals, rec["tracker_id"], fix)
        if vehicle is None:
            item["state"] = "unassigned"
            item["problem"] = reason
            continue
        item["vehicle_id"] = vehicle
        item["state"] = "accepted"

    # --- нормализация порядка по времени фиксации (среди принятых)
    accepted = [i for i in out if i["state"] == "accepted"]
    accepted.sort(key=lambda i: (i["fix_utc"], i["tracker_id"], i["row_no"]))
    for seq, item in enumerate(accepted):
        item["seq"] = seq
    return out


# ------------------------------------------------------------------ снимок (контракт с №1)
def _check_snapshot(store, shift_id):
    """Проверить согласованность со снимком плана (задание №1).

    Совпадение shift_id и существование машин справочника в снимке —
    через явные ключи контракта: ``versions[-1].shift_id`` и
    ``versions[-1].vehicles[].id``."""
    if store.get("store_schema") != "shiftplan-snapshot-store/1":
        raise ImportError_("файл снимка: неизвестный store_schema")
    versions = store.get("versions") or []
    if not versions:
        raise ImportError_("файл снимка: нет версий плана")
    snap_shift = versions[-1].get("shift_id")
    if snap_shift != shift_id:
        raise ImportError_(f"shift_id импорта {shift_id!r} != shift_id снимка {snap_shift!r}")
    return {v["id"] for v in versions[-1].get("vehicles", [])}


# ------------------------------------------------------------------ импорт
def import_gps(
    db,
    gps_csv,
    *,
    shift_id,
    trackers,
    config=None,
    source_name=None,
    snapshot_store=None,
    imported_at_utc=None,
):
    """Импорт одного GPS-файла в хранилище аналитики.

    Параметры:
        db            — путь к SQLite или открытое подключение open_db();
        gps_csv       — путь к CSV или байты файла;
        shift_id      — ключ смены по контракту снимка "<zone>/<дата>";
        trackers      — путь к CSV справочнику или список интервалов
                        load_tracker_directory();
        config        — JSON-объект конфигурации импорта (по умолчанию {});
        source_name   — имя источника (по умолчанию — имя файла);
        snapshot_store — словарь хранилища снимка (п. 7 CONTRACT.md) для
                        сверки shift_id и vehicle_id; опционально;
        imported_at_utc — время импорта (ISO), по умолчанию — текущее.

    Возвращает отчёт; ``reused=True`` — пакет уже существовал (повтор
    того же файла для той же смены и конфигурации), данные не тронуты."""
    close = False
    if isinstance(db, (str, os.PathLike)):
        db = open_db(db)
        close = True
    try:
        return _import(
            db,
            gps_csv,
            shift_id=shift_id,
            trackers=trackers,
            config=config or {},
            source_name=source_name,
            snapshot_store=snapshot_store,
            imported_at_utc=imported_at_utc,
        )
    finally:
        if close:
            db.close()


def _import(
    db, gps_csv, *, shift_id, trackers, config, source_name, snapshot_store, imported_at_utc
):
    if isinstance(gps_csv, (str, os.PathLike)):
        with open(gps_csv, "rb") as f:
            data = f.read()
        if source_name is None:
            source_name = os.path.basename(str(gps_csv))
    else:
        data = bytes(gps_csv)
        if source_name is None:
            source_name = "<bytes>"
    if not shift_id or not isinstance(shift_id, str):
        raise ImportError_(
            'shift_id должен быть непустой строкой (контракт снимка: "<zone>/<дата>")'
        )
    if isinstance(trackers, (str, os.PathLike)):
        intervals = load_tracker_directory(trackers)
    else:
        intervals = list(trackers)
    cfg_hash = _config_hash(config)
    file_hash = _sha256_bytes(data)

    known_vehicles = None
    if snapshot_store is not None:
        known_vehicles = _check_snapshot(snapshot_store, shift_id)
        known = {b["vehicle_id"] for b in intervals}
        unknown = sorted(known - known_vehicles)
        if unknown:
            raise ImportError_(f"машины справочника отсутствуют в снимке смены: {unknown}")

    # --- идемпотентность: тот же файл, смена и конфигурация
    row = db.execute(
        "SELECT import_id FROM imports WHERE shift_id=? AND config_hash=? AND sha256=?",
        (shift_id, cfg_hash, file_hash),
    ).fetchone()
    if row is not None:
        report = get_report(db, row["import_id"])
        report["reused"] = True
        return report

    records = _parse_rows(data)
    items = _classify(records, intervals)

    import_id = (
        "IMP-" + hashlib.sha1(f"{shift_id}|{cfg_hash}|{file_hash}".encode()).hexdigest()[:12]
    )
    imported_at = (
        _iso(parse_timestamp(imported_at_utc))
        if imported_at_utc
        else _iso(datetime.now(timezone.utc))
    )
    counts = {s: sum(1 for i in items if i["state"] == s) for s in STATES}

    with db:
        db.execute(
            "INSERT INTO imports (import_id, shift_id, source_name, sha256,"
            " config_hash, config_json, imported_at_utc, counts_json) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                import_id,
                shift_id,
                source_name,
                file_hash,
                cfg_hash,
                json.dumps(config, sort_keys=True, ensure_ascii=False),
                imported_at,
                json.dumps(counts, sort_keys=True),
            ),
        )
        db.execute("INSERT INTO raw_files (import_id, content) VALUES (?,?)", (import_id, data))
        db.executemany(
            "INSERT INTO tracker_bindings (import_id, tracker_id, vehicle_id,"
            " valid_from_utc, valid_to_utc) VALUES (?,?,?,?,?)",
            [
                (
                    import_id,
                    b["tracker_id"],
                    b["vehicle_id"],
                    _iso(b["valid_from"]),
                    _iso(b["valid_to"]) if b["valid_to"] is not None else None,
                )
                for b in intervals
            ],
        )
        db.executemany(
            "INSERT INTO gps_points (import_id, row_no, state, seq,"
            " tracker_id, fix_utc, lat, lon, source_point_id, accuracy_m,"
            " speed_kmh, heading_deg, ignition, equipment_state, vehicle_id,"
            " problem) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    import_id,
                    i["row_no"],
                    i["state"],
                    i["seq"],
                    i["tracker_id"],
                    i["fix_utc"],
                    i["lat"],
                    i["lon"],
                    i["source_point_id"],
                    i["accuracy_m"],
                    i["speed_kmh"],
                    i["heading_deg"],
                    i["ignition"],
                    i["equipment_state"],
                    i["vehicle_id"],
                    i["problem"],
                )
                for i in items
            ],
        )

    report = get_report(db, import_id)
    report["reused"] = False
    return report


# ------------------------------------------------------------------ отчёт
def get_report(db, import_id):
    """Отчёт об импорте: метаданные пакета, счётчики по состояниям и
    диагностика отбраковки (причины по строкам, кроме принятых)."""
    row = db.execute("SELECT * FROM imports WHERE import_id=?", (import_id,)).fetchone()
    if row is None:
        raise ImportError_(f"пакет не найден: {import_id}")
    counts = json.loads(row["counts_json"])
    problems = {}
    for r in db.execute(
        "SELECT state, row_no, problem FROM gps_points "
        "WHERE import_id=? AND state != 'accepted' "
        "ORDER BY row_no",
        (import_id,),
    ):
        problems.setdefault(r["state"], []).append({"row": r["row_no"], "problem": r["problem"]})
    return {
        "import_id": row["import_id"],
        "shift_id": row["shift_id"],
        "source_name": row["source_name"],
        "sha256": row["sha256"],
        "config": json.loads(row["config_json"]),
        "imported_at_utc": row["imported_at_utc"],
        "counts": counts,
        "total_rows": sum(counts.values()),
        "problems": problems,
    }


def list_points(db, import_id, state="accepted"):
    """Нормализованные точки пакета (по умолчанию — принятые, в порядке
    ``seq``, то есть по времени фиксации)."""
    order = "seq" if state == "accepted" else "row_no"
    rows = db.execute(
        f"SELECT row_no, state, seq, tracker_id, fix_utc, lat, lon,"
        f" source_point_id, accuracy_m, speed_kmh, heading_deg, ignition,"
        f" equipment_state, vehicle_id, problem FROM gps_points "
        f"WHERE import_id=? AND state=? ORDER BY {order}",
        (import_id, state),
    ).fetchall()
    return [dict(r) for r in rows]
