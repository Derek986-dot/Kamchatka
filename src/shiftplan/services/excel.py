"""Excel <-> JSON для демо: экспорт input.json в demo_input.xlsx и импорт обратно.

Использование (без аргументов берутся файлы из ``data/examples``):
    python -m shiftplan.services.excel export [input.json] [demo_input.xlsx]
    python -m shiftplan.services.excel import [demo_input.xlsx] [imported.json]

Модуль живёт внутри пакета, а не в корне проекта: иначе установка занимала бы
общее имя ``xlsx_io`` в site-packages (рядом с ``analytics``/``make_input``).
"""

import json
import os
import sys

from openpyxl import Workbook, load_workbook

HERE = os.path.dirname(os.path.abspath(__file__))
# shiftplan/xlsx_io.py -> backend/shiftplan -> backend -> <root>/data/examples
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "..", "data", "examples"))

# ---------- экспорт JSON -> XLSX ----------


def export(inp_path, xlsx_path):
    with open(inp_path, encoding="utf-8") as f:
        data = json.load(f)

    wb = Workbook()
    ws = wb.active
    if ws is None:
        raise RuntimeError("в книге нет активного листа")
    ws.title = "meta"
    ws.append(["key", "value"])
    meta = data["meta"]
    ws.append(["name", meta.get("name", "")])
    ws.append(["comment", meta.get("comment", "")])
    for k in ("zone", "tz", "scale_start_utc"):
        if meta.get(k):
            ws.append([k, meta[k]])
    ws.append(["clearance_m", meta.get("clearance_m", 0.5)])
    for prio, w in sorted(meta.get("priority_weights", {}).items()):
        ws.append([f"priority_weight_{prio}", float(w)])
    profile = meta.get("calibration_profile")
    if profile:
        ws.append(
            ["calibration_profile_json", json.dumps(profile, sort_keys=True, ensure_ascii=False)]
        )

    ws = wb.create_sheet("nodes")
    ws.append(["id", "lon", "lat"])
    for n in data["nodes"]:
        ws.append([n["id"], n["lon"], n["lat"]])

    ws = wb.create_sheet("edges")
    ws.append(
        [
            "id",
            "from_node",
            "to_node",
            "length_m",
            "lanes",
            "width_m",
            "snow_cm",
            "slope_pct",
            "priority",
            "required",
        ]
    )
    for e in data["edges"]:
        ws.append(
            [
                e["id"],
                e["from_node"],
                e["to_node"],
                e["length_m"],
                e.get("lanes", 1),
                e.get("width_m"),
                e.get("snow_cm", 0),
                e.get("slope_pct", 0),
                e.get("priority", 3),
                bool(e.get("required", True)),
            ]
        )

    ws = wb.create_sheet("traffic_lights")
    ws.append(["node", "cycle_s", "avg_delay_s"])
    for tl in data.get("traffic_lights", []):
        ws.append([tl["node"], tl.get("cycle_s", 0.0), tl.get("avg_delay_s", 0.0)])

    ws = wb.create_sheet("load_points")
    ws.append(["node", "name"])
    for lp in data.get("load_points", []):
        ws.append([lp["node"], lp.get("name", "")])

    ws = wb.create_sheet("dump")
    ws.append(["key", "value"])
    dump = data.get("dump", {})
    for k in ("node", "name", "unload_s"):
        if k in dump:
            ws.append([k, dump[k]])
    ws2 = wb.create_sheet("dump_polygon")
    ws2.append(["lon", "lat"])
    for c in dump.get("polygon", []):
        ws2.append([c[0], c[1]])

    for cls in ("plows", "loaders", "trucks"):
        ws = wb.create_sheet(cls)
        rows = data.get("vehicles", {}).get(cls, [])
        keys = sorted({k for r in rows for k in r})
        ws.append(keys)
        for r in rows:
            ws.append([r.get(k) for k in keys])

    wb.save(xlsx_path)
    print(f"xlsx written: {xlsx_path}")
    return 0


# ---------- импорт XLSX -> JSON ----------


def _rows(ws):
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    out = []
    for raw in rows[1:]:
        if all(v is None for v in raw):
            continue
        out.append(
            {header[i]: raw[i] for i in range(len(header)) if header[i] and raw[i] is not None}
        )
    return out


def _num(v, default=0.0):
    return default if v is None else v


def _bool(v, default=True):
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    text = str(v).strip().lower()
    return text not in ("false", "0", "no", "off", "нет", "")


def import_xlsx(xlsx_path, json_path):
    wb = load_workbook(xlsx_path, data_only=True)
    missing = [s for s in ("meta", "nodes", "edges", ["vehicles"][0]) if s not in wb.sheetnames]
    # vehicles живут в листах plows/loaders/trucks
    missing = [s for s in ("meta", "nodes", "edges", "plows") if s not in wb.sheetnames]
    if missing:
        raise ValueError(f"в файле нет листов: {', '.join(missing)}")

    data = {}
    meta_rows = {r["key"]: r.get("value") for r in _rows(wb["meta"])}
    data["meta"] = {
        "name": meta_rows.get("name", ""),
        "comment": meta_rows.get("comment", ""),
        "priority_weights": {},
        "clearance_m": float(meta_rows.get("clearance_m", 0.5)),
    }
    for k in ("zone", "tz", "scale_start_utc"):
        if meta_rows.get(k):
            data["meta"][k] = str(meta_rows[k]).strip()
    for k, v in meta_rows.items():
        if k.startswith("priority_weight_") and v is not None:
            data["meta"]["priority_weights"][k.split("_")[-1]] = float(v)
    profile_raw = meta_rows.get("calibration_profile_json")
    if profile_raw:
        try:
            data["meta"]["calibration_profile"] = json.loads(profile_raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"meta.calibration_profile_json не JSON: {exc}") from None

    def cell(row, key, table, row_no, kind, default=None):
        value = row.get(key, default)
        if value is None or (isinstance(value, str) and not value.strip()):
            if default is not None:
                return default
            raise ValueError(f"{table}: строка {row_no}: пустое поле {key}")
        try:
            return kind(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"{table}: строка {row_no}: {key} = {value!r} не приводится к {kind.__name__}"
            ) from None

    data["nodes"] = []
    for row_no, r in enumerate(_rows(wb["nodes"]), start=2):
        data["nodes"].append(
            {
                "id": cell(r, "id", "nodes", row_no, int),
                "lon": cell(r, "lon", "nodes", row_no, float),
                "lat": cell(r, "lat", "nodes", row_no, float),
            }
        )

    data["edges"] = []
    for row_no, r in enumerate(_rows(wb["edges"]), start=2):
        data["edges"].append(
            {
                "id": str(cell(r, "id", "edges", row_no, str)),
                "from_node": cell(r, "from_node", "edges", row_no, int),
                "to_node": cell(r, "to_node", "edges", row_no, int),
                "length_m": cell(r, "length_m", "edges", row_no, float),
                "lanes": cell(r, "lanes", "edges", row_no, int, 1),
                "width_m": cell(r, "width_m", "edges", row_no, float, 6.0),
                "snow_cm": cell(r, "snow_cm", "edges", row_no, float, 0.0),
                "slope_pct": cell(r, "slope_pct", "edges", row_no, float, 0.0),
                "priority": cell(r, "priority", "edges", row_no, int, 3),
                "required": _bool(r.get("required", True)),
            }
        )

    if "traffic_lights" in wb.sheetnames:
        data["traffic_lights"] = [
            {
                "node": int(r["node"]),
                "cycle_s": float(_num(r.get("cycle_s"), 0.0)),
                "avg_delay_s": float(_num(r.get("avg_delay_s"), 0.0)),
            }
            for r in _rows(wb["traffic_lights"])
        ]
    else:
        data["traffic_lights"] = []

    if "load_points" in wb.sheetnames:
        data["load_points"] = [
            {"node": int(r["node"]), "name": str(r.get("name", ""))}
            for r in _rows(wb["load_points"])
        ]
    else:
        data["load_points"] = []

    dump = {}
    if "dump" in wb.sheetnames:
        for r in _rows(wb["dump"]):
            k, v = r.get("key"), r.get("value")
            if k == "node":
                dump["node"] = int(v)
            elif k == "unload_s":
                dump["unload_s"] = float(v)
            else:
                dump[str(k)] = v
    if "dump_polygon" in wb.sheetnames:
        dump["polygon"] = [
            [float(r["lon"]), float(r["lat"])]
            for r in _rows(wb["dump_polygon"])
            if r.get("lon") is not None
        ]
    if dump:
        data["dump"] = dump

    data["vehicles"] = {}
    for cls in ("plows", "loaders", "trucks"):
        if cls not in wb.sheetnames:
            data["vehicles"][cls] = []
            continue
        rows = _rows(wb[cls])
        data["vehicles"][cls] = [
            {
                k: (int(v) if isinstance(v, bool) is False and isinstance(v, int) else v)
                for k, v in r.items()
            }
            for r in rows
        ]

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"json written: {json_path} (nodes={len(data['nodes'])} edges={len(data['edges'])})")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv.pop(0) if argv else "export"
    if cmd == "export":
        inp = argv[0] if argv else os.path.join(DATA, "input.json")
        out = argv[1] if len(argv) > 1 else os.path.join(DATA, "demo_input.xlsx")
        return export(inp, out)
    if cmd == "import":
        src = argv[0] if argv else os.path.join(DATA, "demo_input.xlsx")
        out = argv[1] if len(argv) > 1 else os.path.join(DATA, "imported.json")
        return import_xlsx(src, out)
    print(f"unknown command: {cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
