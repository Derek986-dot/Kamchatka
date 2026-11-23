# -*- coding: utf-8 -*-
"""CLI расчёта смены: входной JSON/XLSX -> JSON плана для отображения.

Использование:
    python -m shiftplan.cli input.json out/plan.json
    python -m shiftplan.cli demo_input.xlsx out/plan.json   (Excel -> JSON -> расчёт)
    python -m shiftplan.cli input.json out/plan.json --snapshot out/snapshot.json

Флаг --snapshot дополнительно пишет версионируемый снимок выданного плана
(shiftplan/snapshot.py): зона, версии схемы/графа/профиля стоимостей,
UTC-границы шкалы, машины, движок (build ID HGS, seed, лимит, профиль
времени) и шаги с ID рёбер пути. Повторный запуск с тем же файлом снимка
и той же зоной/графом дописывает версию (перевыдача); исходные версии
сохраняются. Вход обязан задавать meta.scale_start_utc (ISO 8601 со
смещением) — явное начало шкалы планирования.

Движок плугов -- реальный HGS (по умолчанию): бинарник разрешается явно
(--hgs PATH), переменной окружения SHIFTPLAN_HGS, поиском в PATH или
стандартным путём сборки backend/hgs/core/build/hgs[.exe]; без бинарника -- понятная
ошибка, без заглушек и автоматического отката. Детерминированный SWGI
доступен явно: --engine swgi.
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shiftplan.hgs_plows import HgsError  # noqa: E402
from shiftplan.model import load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402


def _load_input(path):
    """JSON как есть; .xlsx -> импорт в JSON (xlsx_io) -> Problem."""
    if path.lower().endswith((".xlsx", ".xlsm")):
        try:
            import xlsx_io
        except ImportError:  # pragma: no cover
            raise SystemExit("для Excel-входа нужен openpyxl: pip install openpyxl")
        tmpdir = tempfile.mkdtemp(prefix="shiftplan_xlsx_")
        json_path = os.path.join(tmpdir, "imported.json")
        xlsx_io.import_xlsx(path, json_path)
        return load_problem(json_path)
    return load_problem(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Расчёт смены снегоуборки")
    ap.add_argument("input", help="входной JSON или Excel (.xlsx)")
    ap.add_argument("output", help="куда записать план JSON")
    ap.add_argument("--engine", choices=["hgs", "swgi"], default="hgs",
                    help="движок маршрутизации плугов (по умолчанию hgs)")
    ap.add_argument("--hgs", default=None,
                    help="путь к бинарнику HGS (иначе SHIFTPLAN_HGS / PATH / "
                         "backend/hgs/core/build)")
    ap.add_argument("--hgs-time-limit", type=float, default=None,
                    help="лимит времени HGS, с (по умолчанию 10)")
    ap.add_argument("--hgs-seed", type=int, default=None,
                    help="seed HGS (по умолчанию 1)")
    ap.add_argument("--snapshot", default=None, metavar="PATH",
                    help="дополнительно записать версионируемый снимок плана")
    ap.add_argument("--issued-at-utc", default=None, metavar="ISO_UTC",
                    help="время выдачи снимка (ISO 8601 со смещением); "
                         "по умолчанию -- текущее время")
    args = ap.parse_args(argv)

    try:
        problem = _load_input(args.input)
        plan = build_plan(problem, engine=args.engine, hgs_binary=args.hgs,
                          hgs_time_limit_s=args.hgs_time_limit,
                          hgs_seed=args.hgs_seed)
    except (HgsError, ValueError, OSError) as e:
        print(f"ошибка: {e}", file=sys.stderr)
        return 2

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
        f.write("\n")

    m = plan["metrics"]["total"]
    print(f"plan written: {args.output} (engine={args.engine})")
    print(f"windrows={m['windrows']} loads={m['loads']} "
          f"volume={m['windrow_volume_m3']} m3 "
          f"loaded={m['loaded_m3']} leftover={m['leftover_m3']} "
          f"unreachable={m['unreachable']} makespan={m['makespan_s']} s")

    if args.snapshot:
        from shiftplan.snapshot import SnapshotError, issue_snapshot
        try:
            store, appended = issue_snapshot(
                args.snapshot, problem, plan, engine=args.engine,
                issued_at_utc=args.issued_at_utc, hgs_binary=args.hgs,
                hgs_time_limit_s=args.hgs_time_limit, hgs_seed=args.hgs_seed)
        except SnapshotError as e:
            print(f"ошибка снимка: {e}", file=sys.stderr)
            return 2
        ver = store["versions"][-1]
        print(f"snapshot written: {args.snapshot} "
              f"({len(store['versions'])} версий; "
              f"plan_version_id={ver['plan_version_id']}, "
              f"graph={ver['graph_version'][:12]}, "
              f"steps={len(ver['steps'])})"
              + ("" if appended else "; версия уже существовала — файл не изменён"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
