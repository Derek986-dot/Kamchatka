"""Версионируемый снимок выданного плана (артефакт для аналитики смены).

Снимок — отдельный JSON-артефакт, который CLI пишет флагом ``--snapshot``.
Он дополняет ``out/plan.json`` (который не меняет своей структуры) полями,
необходимыми для сопоставления с фактическим GPS и разбора оператором:

- ``zone``, ``schema_version``, ``graph_version``, ``planner_version``,
  ``cost_profile_version`` — идентичность данных и кода;
- ``time`` — исходная шкала (секунды от начала смены) и её UTC-границы
  (``meta.scale_start_utc`` входа — явное начало шкалы планирования);
- ``engine`` — движок, build ID бинарника HGS (хэш файла), seed, лимит
  времени и профиль времени;
- ``vehicles`` — все машины смены (плуги, погрузчик, самосвалы);
- ``steps`` — элементы плана: стабильный ``step_id``, машина, порядок, тип,
  плановое начало/конец (в шкале и в UTC), направление и упорядоченные
  направленные ``edge_ids`` пути (восстановленные в Router, корректны при
  параллельных рёбрах). Для уборки — ``task_id`` (стабилен между версиями:
  ``Т-<edge_id>-<pass>``) и номер прохода; для стационарной операции — место;
- ``assignments`` — версии назначений: момент вступления в силу, ссылка на
  предыдущую версию и явный список затронутых заданий/шагов.

Файл снимка — хранилище версий (``versions``): первый выданный план хранится
неизменяемым, перевыдача (тот же файл, новый расчёт) дописывает версию.
Разбор исполнения опирается на назначение, действовавшее в момент события;
позднее изменение не применяется задним числом.
"""

import contextlib
import hashlib
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

from ..core.timeutil import parse_iso8601
from ..engines.hgs_cpp import DEFAULT_SEED, DEFAULT_TIME_LIMIT_S, resolve_hgs_binary
from .plows import OBJECTIVE_WEIGHTS

SNAPSHOT_SCHEMA = "shiftplan-snapshot/1"
STORE_SCHEMA = "shiftplan-snapshot-store/1"
PLANNER_VERSION = "shiftplan/1"
DEFAULT_TZ = "Asia/Kamchatka"
GRAPH_SCHEMA_VERSION = "city-graph/1"
HGS_PARAMS = {"pop_min": 25, "pop_gen": 40, "max_iter_no_improve": 20000}
_TIME_CMP_DIGITS = 3


class SnapshotError(RuntimeError):
    """Снимок не построен/не принят: понятная ошибка без внутренних деталей."""


# ------------------------------------------------------------------ хэши версий
def _norm(value):
    """Нормализация для хэширования: float -> round 6, целые float -> int
    (инвариант к int/float после JSON/Excel roundtrip)."""
    if isinstance(value, float):
        v = round(value, 6)
        return int(v) if v == int(v) else v
    if isinstance(value, dict):
        return {str(k): _norm(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_norm(v) for v in value]
    return value


def _digest(obj):
    canon = json.dumps(_norm(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha1(canon.encode("utf-8")).hexdigest()


# Поля графа: топология, геометрия, классификация. Снежное состояние (snow_cm)
# и правило обслуживания (required) в версию графа не входят — они относятся к
# профилю стоимостей/заданий; рёбра с required=false остаются в графе для
# маршрутов и снабжаются упорядоченными edge_ids в шагах движения.
_GRAPH_FIELDS = (
    "id",
    "from_node",
    "to_node",
    "length_m",
    "lanes",
    "width_m",
    "slope_pct",
    "priority",
    "geometry",
)


def graph_fingerprint(problem):
    """Версия графа: топология, геометрия, классификация (без snow/required)."""
    nodes = [
        [n["id"], float(n["lon"]), float(n["lat"])]
        for n in sorted(problem.data["nodes"], key=lambda x: int(x["id"]))
    ]
    edges = [
        [e.get(f) for f in _GRAPH_FIELDS] for e in sorted(problem.edges, key=lambda x: str(x["id"]))
    ]
    return _digest({"nodes": nodes, "edges": edges})


def graph_payload(problem):
    """Самодостаточная копия графа для хранилища снимка (все рёбра)."""
    nodes = [
        {"id": n["id"], "lon": n["lon"], "lat": n["lat"]}
        for n in sorted(problem.data["nodes"], key=lambda x: int(x["id"]))
    ]
    edges = [
        {f: e.get(f) for f in _GRAPH_FIELDS}
        for e in sorted(problem.edges, key=lambda x: str(x["id"]))
    ]
    return {
        "version": graph_fingerprint(problem),
        "graph_schema_version": GRAPH_SCHEMA_VERSION,
        "nodes": nodes,
        "edges": edges,
    }


def cost_profile_fingerprint(problem):
    """Профиль стоимостей: веса приоритетов, зазор, веса целевой, снег."""
    return _digest(
        {
            "priority_weights": problem.meta["priority_weights"],
            "clearance_m": problem.clearance,
            "objective_weights": OBJECTIVE_WEIGHTS,
            "snow": {e["id"]: e.get("snow_cm", 0) for e in problem.edges},
            "required": {e["id"]: bool(e.get("required", True)) for e in problem.edges},
            # Approved calibration is part of planner identity; candidates are
            # not applied and therefore cannot alter an issued snapshot.
            "calibration_profile": problem.meta.get("calibration_profile")
            if (problem.meta.get("calibration_profile") or {}).get("status") == "approved"
            else None,
            "edge_policy": getattr(problem, "policy", None) or None,
        }
    )


def hgs_build_id(binary_path):
    """Build ID бинарника HGS: basename:размер:sha256[:12] содержимого."""
    h = hashlib.sha256()
    with open(binary_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return f"{os.path.basename(binary_path)}:{os.path.getsize(binary_path)}:{h.hexdigest()[:12]}"


# ------------------------------------------------------------------ время
def _parse_utc(value, field):
    if not isinstance(value, str) or not value.strip():
        raise SnapshotError(
            f"meta.{field} должен быть строкой ISO 8601 с UTC-смещением "
            f'(например "2026-11-23T00:00:00+12:00"), получено: {value!r}'
        )
    try:
        dt = parse_iso8601(value)
    except (TypeError, ValueError):
        dt = None
    if dt is None or dt.tzinfo is None:
        raise SnapshotError(f"meta.{field} не разобран как ISO 8601 со смещением: {value!r}")
    return dt


def validate_snapshot_input(problem):
    """Validate snapshot prerequisites before expensive planning starts."""
    _parse_utc(problem.meta.get("scale_start_utc"), "scale_start_utc")
    if problem.meta.get("tz") is not None and not str(problem.meta["tz"]).strip():
        raise SnapshotError("meta.tz не может быть пустым")
    return True


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# ------------------------------------------------------------------ шаги
def _task_id(edge_id, pass_idx):
    return f"Т-{edge_id}-{pass_idx}"


def _local_date(scale_start, tz):
    """Дата начала шкалы в поясе смены (для shift_id).

    ``scale_start.date()`` возвращает дату в том смещении, в котором значение
    записали: один и тот же момент как ``...Z`` и как ``...+12:00`` давал разные
    shift_id, и join с GPS-импортом (там локальная дата) ломался.

    На Windows без пакета ``tzdata`` базы поясов нет — тогда честно остаёмся
    на смещении из самой метки (pyproject тянет tzdata для Windows).
    """
    try:
        from zoneinfo import ZoneInfo

        return scale_start.astimezone(ZoneInfo(tz)).date()
    except (ImportError, KeyError, ValueError):
        return scale_start.date()


def steps_from_plan(plan, graph_edges, scale_start):
    """Элементы плана из таймлайнов машин (plan['vehicles']).

    Для движения: направление (from_node/to_node) и упорядоченные направленные
    edge_ids пути; для уборки: task_id и номер прохода; для стационарной
    операции (wait/load/dump): место (node).
    """
    edge_by_id = {e["id"]: e for e in graph_edges}
    steps = []
    for veh in plan["vehicles"]:
        for order, leg in enumerate(veh["timeline"]):
            kind = leg["kind"]
            step = {
                "step_id": f"{veh['id']}/S{order:03d}",
                "vehicle_id": veh["id"],
                "vehicle_class": veh["class"],
                "order": order,
                "type": kind,
                "start_s": leg["start_s"],
                "end_s": leg["end_s"],
                "start_utc": _iso(scale_start + timedelta(seconds=float(leg["start_s"]))),
                "end_utc": _iso(scale_start + timedelta(seconds=float(leg["end_s"]))),
            }
            if kind == "travel":
                step["direction"] = {"from_node": leg["from_node"], "to_node": leg["to_node"]}
                step["purpose"] = leg.get("purpose")
                step["edge_ids"] = list(leg.get("edge_ids", []))
            elif kind == "work":
                edge = edge_by_id[leg["edge_id"]]
                step["task_id"] = _task_id(leg["edge_id"], leg["pass"])
                step["pass"] = leg["pass"]
                step["priority"] = edge["priority"]
                step["direction"] = {"from_node": edge["from_node"], "to_node": edge["to_node"]}
                step["edge_ids"] = [leg["edge_id"]]
            else:  # стационарная операция: wait / load / dump
                step["direction"] = None
                step["edge_ids"] = []
                node = leg.get("point_node")
                step["place"] = {"node": node} if node is not None else None
                if kind == "wait":
                    step["reason"] = leg.get("reason")
                if kind == "load":
                    step["event_id"] = leg.get("event_id")
                    step["windrow_id"] = leg.get("windrow_id")
                    step["volume_m3"] = leg.get("volume_m3")
                if kind == "dump":
                    step["volume_m3"] = leg.get("volume_m3")
            steps.append(step)
    return steps


# ------------------------------------------------------------------ версии
def _work_index(version):
    return {s["task_id"]: s for s in version["steps"] if s["type"] == "work"}


def _assignment_diff(prev_version, new_steps, issued_at, asg_seq, engine):
    """Назначения, изменённые перевыдачей: задания, у которых сменился
    исполнитель или плановое время (а также добавленные/исключённые)."""
    old_w = _work_index(prev_version)
    new_w = {s["task_id"]: s for s in new_steps if s["type"] == "work"}
    affected = []
    for tid in sorted(set(old_w) | set(new_w)):
        o, n = old_w.get(tid), new_w.get(tid)
        if o is None or n is None:
            affected.append(tid)
            continue
        old_key = (
            o["vehicle_id"],
            round(o["start_s"], _TIME_CMP_DIGITS),
            round(o["end_s"], _TIME_CMP_DIGITS),
        )
        new_key = (
            n["vehicle_id"],
            round(n["start_s"], _TIME_CMP_DIGITS),
            round(n["end_s"], _TIME_CMP_DIGITS),
        )
        if old_key != new_key:
            affected.append(tid)
    if not affected:
        return None
    prev_asg = prev_version["assignments"][-1] if prev_version["assignments"] else None
    return {
        "assignment_id": f"ASG-{asg_seq:03d}",
        "issued_at_utc": issued_at,
        "effective_from_utc": issued_at,
        "prev_assignment_id": prev_asg["assignment_id"] if prev_asg else None,
        "task_ids": affected,
        "step_ids": [new_w[t]["step_id"] for t in affected if t in new_w],
        "engine": engine,
    }


def build_version(
    problem,
    plan,
    *,
    engine,
    issued_at_utc=None,
    prev_version=None,
    asg_seq=1,
    hgs_binary=None,
    hgs_time_limit_s=None,
    hgs_seed=None,
):
    """Одна версия снимка. Детерминирована: plan_version_id зависит от
    содержимого (повторный выпуск того же плана — тот же ID)."""
    zone = problem.meta.get("zone") or problem.meta.get("name") or "unknown-zone"
    scale_start = _parse_utc(problem.meta.get("scale_start_utc"), "scale_start_utc")
    tz = problem.meta.get("tz") or DEFAULT_TZ
    shift = plan["meta"]["shift_s"]
    graph = graph_payload(problem)
    cost = cost_profile_fingerprint(problem)
    issued_at = (
        _parse_utc(issued_at_utc, "issued_at_utc") if issued_at_utc else datetime.now(timezone.utc)
    )
    issued_iso = _iso(issued_at)

    if engine == "hgs":
        binary = resolve_hgs_binary(hgs_binary)
        engine_info = {
            "name": "hgs",
            "hgs_build_id": hgs_build_id(binary),
            "seed": int(hgs_seed) if hgs_seed is not None else DEFAULT_SEED,
            "time_limit_s": float(hgs_time_limit_s)
            if hgs_time_limit_s is not None
            else DEFAULT_TIME_LIMIT_S,
            "time_profile": dict(HGS_PARAMS),
        }
    elif engine == "swgi":
        engine_info = {
            "name": "swgi",
            "hgs_build_id": None,
            "seed": None,
            "time_limit_s": None,
            "time_profile": {"deterministic": True},
        }
    else:  # pragma: no cover - CLI ограничивает choices
        raise SnapshotError(f"неизвестный движок: {engine!r}")

    steps = steps_from_plan(plan, graph["edges"], scale_start)
    if prev_version is None:
        first_asg = {
            "assignment_id": "ASG-001",
            "issued_at_utc": issued_iso,
            "effective_from_utc": _iso(scale_start + timedelta(seconds=float(shift[0]))),
            "prev_assignment_id": None,
            "task_ids": sorted(s["task_id"] for s in steps if s["type"] == "work"),
            "step_ids": [s["step_id"] for s in steps if s["type"] == "work"],
            "engine": engine,
        }
        assignments = [first_asg]
        prev_id = None
    else:
        new_asg = _assignment_diff(prev_version, steps, issued_iso, asg_seq, engine)
        assignments = [new_asg] if new_asg else []
        prev_id = prev_version["plan_version_id"]

    version_id = (
        "PV-"
        + _digest(
            {
                "schema": SNAPSHOT_SCHEMA,
                "graph": graph["version"],
                "cost": cost,
                "engine": engine_info,
                "time": {"scale_start": _iso(scale_start), "shift": shift, "tz": tz},
                "steps": steps,
            }
        )[:12]
    )

    return {
        "plan_version_id": version_id,
        "shift_id": f"{zone}/{_local_date(scale_start, tz).isoformat()}",
        "schema_version": SNAPSHOT_SCHEMA,
        "meta": {
            "zone": zone,
            "engine": engine,
            "seed": engine_info.get("seed"),
            "graph_version": graph["version"],
        },
        "graph_version": graph["version"],
        "planner_version": PLANNER_VERSION,
        "cost_profile_version": cost,
        "issued_at_utc": issued_iso,
        "effective_from_utc": _iso(scale_start + timedelta(seconds=float(shift[0])))
        if prev_id is None
        else issued_iso,
        "prev_plan_version_id": prev_id,
        "engine": engine_info,
        "time": {
            "scale": {"unit": "s", "origin": "shift_start", "start_s": shift[0], "end_s": shift[1]},
            "scale_start_utc": _iso(scale_start),
            "shift_start_utc": _iso(scale_start + timedelta(seconds=float(shift[0]))),
            "shift_end_utc": _iso(scale_start + timedelta(seconds=float(shift[1]))),
            "tz": tz,
        },
        "vehicles": [
            dict(veh, **{"class": cls})
            for cls in ("plows", "loaders", "trucks")
            for veh in problem.vehicles.get(cls, [])
        ],
        "unreachable": plan["unreachable"],
        "steps": steps,
        "assignments": assignments,
    }


# ------------------------------------------------------------------ хранилище
def new_store(problem, version):
    graph = graph_payload(problem)
    return {
        "store_schema": STORE_SCHEMA,
        "zone": problem.meta.get("zone") or problem.meta.get("name") or "unknown-zone",
        "graph": graph,
        "versions": [version],
    }


def issue_snapshot(
    path,
    problem,
    plan,
    *,
    engine,
    issued_at_utc=None,
    hgs_binary=None,
    hgs_time_limit_s=None,
    hgs_seed=None,
):
    """Записать снимок в path. Существующий файл той же зоны и версии графа
    дополняется новой версией (перевыдача); исходные версии сохраняются.
    Несовпадение зоны/графа — SnapshotError, файл не трогаем."""
    zone = problem.meta.get("zone") or problem.meta.get("name") or "unknown-zone"
    graph_ver = graph_fingerprint(problem)

    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            store = json.load(f)
        if store.get("store_schema") != STORE_SCHEMA:
            raise SnapshotError(
                f"{path}: не хранилище снимка (store_schema={store.get('store_schema')!r})"
            )
        if store.get("zone") != zone:
            raise SnapshotError(
                f"{path}: зона хранилища {store.get('zone')!r} != зона входа "
                f"{zone!r}; для новой зоны укажите другой путь"
            )
        if store["graph"]["version"] != graph_ver:
            raise SnapshotError(
                f"{path}: версия графа {store['graph']['version'][:12]} != "
                f"версия графа входа {graph_ver[:12]}; изменился граф — "
                f"нужен новый файл снимка"
            )
        prev = store["versions"][-1]
        asg_seq = 1 + sum(len(v["assignments"]) for v in store["versions"])
        version = build_version(
            problem,
            plan,
            engine=engine,
            issued_at_utc=issued_at_utc,
            prev_version=prev,
            asg_seq=asg_seq,
            hgs_binary=hgs_binary,
            hgs_time_limit_s=hgs_time_limit_s,
            hgs_seed=hgs_seed,
        )
        if any(v["plan_version_id"] == version["plan_version_id"] for v in store["versions"]):
            return store, False  # идемпотентный повторный выпуск
        store["versions"].append(version)
    else:
        version = build_version(
            problem,
            plan,
            engine=engine,
            issued_at_utc=issued_at_utc,
            hgs_binary=hgs_binary,
            hgs_time_limit_s=hgs_time_limit_s,
            hgs_seed=hgs_seed,
        )
        store = new_store(problem, version)

    out_dir = os.path.dirname(os.path.abspath(path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    # MAP-04: атомарная запись -- временный файл в том же каталоге, flush +
    # fsync, затем os.replace. Сбой не оставляет частичный файл и не портит
    # ранее записанный снимок.
    fd, tmp = tempfile.mkstemp(prefix=".snapshot-", suffix=".tmp", dir=out_dir or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    return store, True


# ------------------------------------------------------------------ валидация
def validate_store(store):
    """Проверить целостность хранилища снимка. Нарушение — SnapshotError."""
    if not isinstance(store, dict):
        raise SnapshotError("снимок не является объектом")
    if store.get("store_schema") != STORE_SCHEMA:
        raise SnapshotError("store_schema отсутствует или не поддерживается")
    versions = store.get("versions")
    if not isinstance(versions, list) or not versions:
        raise SnapshotError("versions отсутствует или пуст")
    graph = store.get("graph")
    if not isinstance(graph, dict) or not isinstance(graph.get("edges"), list):
        raise SnapshotError("graph.edges отсутствует или не является массивом")
    graph_schema = graph.get("graph_schema_version")
    if graph_schema not in (None, GRAPH_SCHEMA_VERSION):
        raise SnapshotError(f"неподдерживаемая graph_schema_version: {graph_schema!r}")
    edge_by_id = {e["id"]: e for e in graph["edges"]}
    if len(edge_by_id) != len(graph["edges"]):
        raise SnapshotError("дублирующиеся id рёбер в графе снимка")
    for edge in graph["edges"]:
        geometry = edge.get("geometry")
        if geometry is not None and (not isinstance(geometry, list) or len(geometry) < 2):
            raise SnapshotError(f"ребро {edge['id']!r}: geometry должна содержать минимум 2 точки")

    known_steps = set()
    asg_ids = []
    for vi, ver in enumerate(versions):
        label = f"versions[{vi}] ({ver.get('plan_version_id')})"
        if ver.get("schema_version") != SNAPSHOT_SCHEMA:
            raise SnapshotError(f"{label}: несовместимая schema_version")
        if ver.get("graph_version") != store["graph"]["version"]:
            raise SnapshotError(f"{label}: graph_version не совпадает с графом")
        if vi > 0 and ver.get("prev_plan_version_id") != versions[vi - 1].get("plan_version_id"):
            raise SnapshotError(f"{label}: prev_plan_version_id не ссылается на предыдущую версию")
        step_ids = [s["step_id"] for s in ver["steps"]]
        if len(step_ids) != len(set(step_ids)):
            raise SnapshotError(f"{label}: дублирующиеся step_id")
        for s in ver["steps"]:
            for eid in s.get("edge_ids", []):
                if eid not in edge_by_id:
                    raise SnapshotError(
                        f"{label}: ребро {eid!r} шага {s['step_id']} отсутствует в версии графа"
                    )
            if not (0 <= float(s["start_s"]) <= float(s["end_s"])):
                raise SnapshotError(
                    f"{label}: шаг {s['step_id']}: start_s > end_s или отрицательны"
                )
            if s["type"] == "work":
                edge = edge_by_id[s["edge_ids"][0]]
                if s["task_id"] != _task_id(edge["id"], s["pass"]):
                    raise SnapshotError(
                        f"{label}: шаг {s['step_id']}: task_id не соответствует ребру/проходу"
                    )
                if s["direction"] != {"from_node": edge["from_node"], "to_node": edge["to_node"]}:
                    raise SnapshotError(
                        f"{label}: шаг {s['step_id']}: направление против направления ребра"
                    )
        for asg in ver["assignments"]:
            asg_ids.append(asg["assignment_id"])
            missing = [sid for sid in asg["step_ids"] if sid not in step_ids]
            if missing:
                raise SnapshotError(
                    f"{label}: назначение "
                    f"{asg['assignment_id']} ссылается на "
                    f"отсутствующие шаги: {missing}"
                )
            prev = asg.get("prev_assignment_id")
            if prev is not None and prev not in asg_ids[:-1]:
                raise SnapshotError(
                    f"{label}: назначение "
                    f"{asg['assignment_id']} ссылается на "
                    f"неизвестную предыдущую версию {prev}"
                )
        known_steps.update(step_ids)
    return True
