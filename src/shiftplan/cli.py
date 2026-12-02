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
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import contextlib

from shiftplan.console import configure_stdio  # noqa: E402
from shiftplan.domain.model import load_problem  # noqa: E402
from shiftplan.domain.snapshot import (
    SnapshotError,
    issue_snapshot,
    validate_snapshot_input,  # noqa: E402
    validate_store,
)
from shiftplan.engines.hgs_cpp import HgsError  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402


def _load_input(path):
    """JSON как есть; .xlsx -> импорт в JSON (xlsx_io) -> Problem."""
    if path.lower().endswith((".xlsx", ".xlsm")):
        try:
            from shiftplan.services import excel as xlsx_io
        except ImportError:  # pragma: no cover
            raise SystemExit("для Excel-входа нужен openpyxl: pip install openpyxl")
        tmpdir = tempfile.mkdtemp(prefix="shiftplan_xlsx_")
        json_path = os.path.join(tmpdir, "imported.json")
        xlsx_io.import_xlsx(path, json_path)
        return load_problem(json_path)
    return load_problem(path)


def _stage_json(target, value):
    directory = os.path.dirname(os.path.abspath(target))
    os.makedirs(directory, exist_ok=True)
    fd, staged = tempfile.mkstemp(prefix=".shiftplan-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(staged)
        raise
    return staged


def _stage_existing_file(target):
    directory = os.path.dirname(os.path.abspath(target))
    os.makedirs(directory, exist_ok=True)
    fd, staged = tempfile.mkstemp(prefix=".shiftplan-", suffix=".tmp", dir=directory)
    os.close(fd)
    if os.path.exists(target):
        shutil.copy2(target, staged)
    else:
        os.unlink(staged)
    return staged


def _commit_outputs(staged_targets):
    """Replace one or more outputs; restore prior files if a later replace fails."""
    backups, committed = {}, []
    rollback_failed = False
    try:
        for _, target in staged_targets:
            if os.path.exists(target):
                backups[target] = _stage_existing_file(target)
        for staged, target in staged_targets:
            os.replace(staged, target)
            committed.append(target)
    except Exception:
        for target in reversed(committed):
            backup = backups.get(target)
            try:
                if backup:
                    os.replace(backup, target)
                    backups.pop(target, None)
                elif os.path.exists(target):
                    os.unlink(target)
            except OSError:
                # Preserve backup for manual recovery if the filesystem itself
                # refuses rollback; the original exception remains actionable.
                rollback_failed = True
        raise
    finally:
        for staged, _ in staged_targets:
            if os.path.exists(staged):
                os.unlink(staged)
        if not rollback_failed:
            for backup in backups.values():
                if os.path.exists(backup):
                    os.unlink(backup)


def _serve(argv):
    """`shiftplan serve` -- FastAPI/uvicorn API + SPA.

    `--reload` принимается для совместимости с `poe dev`; uvicorn перезапускает
    приложение сам (через factory), поэтому переданные настройки пробрасываются
    через переменные окружения ``SNEGOPLAN_*``.
    """
    import argparse
    import os as _os

    import uvicorn

    from shiftplan.api.app import create_app
    from shiftplan.core.config import ENGINES, Settings

    parser = argparse.ArgumentParser(
        prog="shiftplan serve", description="HTTP API + SPA Снегоплана"
    )
    parser.add_argument("--host", default=None, help="адрес (по умолчанию 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="порт (по умолчанию 8080)")
    parser.add_argument(
        "--engine",
        choices=ENGINES,
        default=None,
        help="движок по умолчанию для /api/plan (swgi работает без HGS)",
    )
    parser.add_argument("--token", default=None, help="необязательный bearer-токен для записи")
    parser.add_argument(
        "--reload", action="store_true", help="перезагрузка при изменении кода (для разработки)"
    )
    args, _unknown = parser.parse_known_args(argv)

    overrides = {
        key: value
        for key, value in {
            "host": args.host,
            "port": args.port,
            "default_engine": args.engine,
            "token": args.token,
        }.items()
        if value is not None
    }
    settings = Settings(**overrides)

    engine_hint = "yes" if _hgs_available(settings) else "no"
    message = (
        f"Снегоплан API: http://{settings.host}:{settings.port}/  "
        f"(engine={settings.default_engine}, hgs={engine_hint})"
    )
    try:
        print(message)
    except UnicodeEncodeError:  # pragma: no cover - консоль без кириллицы
        print(
            f"Snegoplan API: http://{settings.host}:{settings.port}/  "
            f"(engine={settings.default_engine}, hgs={engine_hint})"
        )

    if args.reload:
        for key, value in overrides.items():
            _os.environ[f"SNEGOPLAN_{key.upper()}"] = str(value)
        uvicorn.run(
            "shiftplan.api.app:create_app",
            factory=True,
            host=settings.host,
            port=settings.port,
            reload=True,
        )
    else:
        uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
    return 0


def _hgs_available(settings):
    """Мягкая проверка наличия HGS для стартового приветствия."""
    from shiftplan.engines.hgs_cpp import HgsBinaryNotFoundError, resolve_hgs_binary

    try:
        resolve_hgs_binary(settings.hgs_bin)
    except HgsBinaryNotFoundError:
        return False
    return True


def main(argv=None):
    configure_stdio()
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "serve":
        return _serve(args[1:])
    ap = argparse.ArgumentParser(description="Расчёт смены снегоуборки")
    ap.add_argument("input", help="входной JSON или Excel (.xlsx)")
    ap.add_argument("output", help="куда записать план JSON")
    ap.add_argument(
        "--engine",
        choices=["hgs", "swgi"],
        default="hgs",
        help="движок маршрутизации плугов (по умолчанию hgs)",
    )
    ap.add_argument(
        "--hgs",
        default=None,
        help="путь к бинарнику HGS (иначе SHIFTPLAN_HGS / PATH / backend/hgs/core/build)",
    )
    ap.add_argument(
        "--hgs-time-limit", type=float, default=None, help="лимит времени HGS, с (по умолчанию 10)"
    )
    ap.add_argument("--hgs-seed", type=int, default=None, help="seed HGS (по умолчанию 1)")
    ap.add_argument(
        "--snapshot",
        default=None,
        metavar="PATH",
        help="дополнительно записать версионируемый снимок плана",
    )
    ap.add_argument(
        "--issued-at-utc",
        default=None,
        metavar="ISO_UTC",
        help="время выдачи снимка (ISO 8601 со смещением); по умолчанию -- текущее время",
    )
    args = ap.parse_args(argv)

    try:
        problem = _load_input(args.input)
        if args.snapshot:
            validate_snapshot_input(problem)
        plan = build_plan(
            problem,
            engine=args.engine,
            hgs_binary=args.hgs,
            hgs_time_limit_s=args.hgs_time_limit,
            hgs_seed=args.hgs_seed,
        )
    except (HgsError, SnapshotError, ValueError, OSError) as e:
        print(f"ошибка: {e}", file=sys.stderr)
        return 2

    staged_plan = None
    staged_snapshot = None
    try:
        if args.snapshot:
            if os.path.abspath(args.snapshot) == os.path.abspath(args.output):
                raise ValueError("--snapshot и output должны быть разными файлами")
            staged_snapshot = _stage_existing_file(args.snapshot)
            staged_plan = _stage_json(args.output, plan)
            store, appended = issue_snapshot(
                staged_snapshot,
                problem,
                plan,
                engine=args.engine,
                issued_at_utc=args.issued_at_utc,
                hgs_binary=args.hgs,
                hgs_time_limit_s=args.hgs_time_limit,
                hgs_seed=args.hgs_seed,
            )
            validate_store(store)
            _commit_outputs([(staged_plan, args.output), (staged_snapshot, args.snapshot)])
            staged_plan = staged_snapshot = None
        else:
            staged_plan = _stage_json(args.output, plan)
            _commit_outputs([(staged_plan, args.output)])
            staged_plan = None
    except (SnapshotError, OSError, ValueError) as e:
        print(f"ошибка сохранения результата: {e}", file=sys.stderr)
        return 2
    finally:
        for staged in (staged_plan, staged_snapshot):
            if staged and os.path.exists(staged):
                os.unlink(staged)

    m = plan["metrics"]["total"]
    print(f"plan written: {args.output} (engine={args.engine})")
    print(
        f"windrows={m['windrows']} loads={m['loads']} "
        f"volume={m['windrow_volume_m3']} m3 "
        f"loaded={m['loaded_m3']} leftover={m['leftover_m3']} "
        f"unreachable={m['unreachable']} makespan={m['makespan_s']} s"
    )

    if args.snapshot:
        ver = store["versions"][-1]
        print(
            f"snapshot written: {args.snapshot} "
            f"({len(store['versions'])} версий; "
            f"plan_version_id={ver['plan_version_id']}, "
            f"graph={ver['graph_version'][:12]}, "
            f"steps={len(ver['steps'])})"
            + ("" if appended else "; версия уже существовала — файл не изменён")
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
