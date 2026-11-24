# -*- coding: utf-8 -*-
"""CLI пакетного импорта GPS (аналитика смены).

Использование (из каталога shiftplan):

    python -m shiftplan.analytics.cli import gps.csv --db analytics.sqlite
        --shift-id "kamchatka-demo/2026-11-23" --trackers trackers.csv
        [--snapshot out/snapshot.json] [--config '{"profile": "v1"}']
    python -m shiftplan.analytics.cli report IMP-xxx --db analytics.sqlite
    python -m shiftplan.analytics.cli points IMP-xxx --db analytics.sqlite
        [--state accepted|duplicate|conflict|invalid|unassigned]

Команда ``import`` пишет в SQLite сырые байты файла, нормализованные
точки (порядок по времени фиксации) и отчёт со счётчиками. Повтор того
же файла для той же смены и конфигурации импорта возвращает существующий
пакет (идемпотентность). Формат CSV — в GPS_CSV.md пакета.

``--snapshot`` (опционально) сверяет ключи со снимком выданного плана
(задание №1): ``shift_id`` должен совпадать с последней версией снимка,
а машины справочника — существовать среди ``vehicles`` снимка.
"""
import argparse
import json
import sys

from shiftplan.console import configure_stdio
from .gps import ImportError_, get_report, import_gps, list_points, open_db


def _load_snapshot(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    configure_stdio()
    ap = argparse.ArgumentParser(
        prog="shiftplan.analytics",
        description="Пакетный импорт GPS для аналитики смены")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("import", help="импорт GPS-файла в SQLite")
    pi.add_argument("gps_csv", help="UTF-8 CSV с точками (см. GPS_CSV.md)")
    pi.add_argument("--db", required=True, help="файл SQLite-хранилища")
    pi.add_argument("--shift-id", required=True,
                    help="ключ смены по контракту снимка: <zone>/<дата>")
    pi.add_argument("--trackers", required=True,
                    help="CSV справочник трекер → машина (интервалы UTC)")
    pi.add_argument("--snapshot", default=None,
                    help="файл снимка плана для сверки ключей (опц.)")
    pi.add_argument("--config", default=None,
                    help="JSON-объект конфигурации импорта (опц.)")
    pi.add_argument("--source-name", default=None,
                    help="имя источника (по умолчанию — имя файла)")

    pr = sub.add_parser("report", help="отчёт об импорте")
    pr.add_argument("import_id")
    pr.add_argument("--db", required=True)

    pp = sub.add_parser("points", help="точки пакета")
    pp.add_argument("import_id")
    pp.add_argument("--db", required=True)
    pp.add_argument("--state", default="accepted",
                    choices=["accepted", "duplicate", "conflict", "invalid",
                             "unassigned"])

    args = ap.parse_args(argv)
    try:
        if args.cmd == "import":
            config = json.loads(args.config) if args.config else {}
            if not isinstance(config, dict):
                raise ImportError_("--config должен быть JSON-объектом")
            store = _load_snapshot(args.snapshot) if args.snapshot else None
            report = import_gps(
                args.db, args.gps_csv, shift_id=args.shift_id,
                trackers=args.trackers, config=config,
                source_name=args.source_name, snapshot_store=store)
            json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
            print()
            return 0
        db = open_db(args.db)
        try:
            if args.cmd == "report":
                out = get_report(db, args.import_id)
            else:
                out = list_points(db, args.import_id, state=args.state)
            json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
            print()
        finally:
            db.close()
        return 0
    except (ImportError_, OSError, json.JSONDecodeError) as e:
        print(f"ошибка импорта: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
