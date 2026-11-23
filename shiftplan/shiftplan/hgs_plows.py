# -*- coding: utf-8 -*-
"""Маршрутизация плугов через реальный бинарник HGS (адаптер shiftplan -> hgs/SPEC.md).

Бинарник разрешается строго: явный путь -> переменная окружения SHIFTPLAN_HGS ->
поиск в PATH -> стандартный путь сборки hgs/core/build/hgs[.exe]. Если бинарник
не найден или subprocess завершился с ошибкой — явное HgsError; никакой подмены
stub-заглушкой и автоматического отката на SWGI. SWGI доступен только явным
выбором --engine swgi.

Адаптация модели:
- Класс HGS на каждый плуг (имя класса = id плуга): у машин разные матрицы
  времени (Router по её ширине/скорости) и разное service_time (рабочая
  скорость, снег/уклон), поэтому «уникальный class если отличаются» — здесь
  всегда.
- Декомпозиция по ширине: число проходов и эффективные ширины — от самого
  широкого габаритно доступного отвала (problem.passes). Исполнителем прохода
  с eff_width допускается только плуг, чей фактический отвал
  >= eff_width - BLADE_EPS (и габарит проходит). Компромисс: это консервативнее
  SWGI (где любой проход мог взять любой подходящий по габариту плуг), зато
  покрытие строго равно ширине дороги без двойного учёта, а остаточный
  («узкий») проход можно отдать более узкой машине, расширив множество
  допустимых исполнителей.
- Sentinel-защита: недостижимые плеча (-1 в матрице) в HGS не передаются как
  пригодные — каждая пара (задача, плуг) проверяется на достижимость плеч
  старт->задача и задача->финиш, непроходимые варианты исключаются из
  service_time. Задача без единого допустимого плуга сохраняется в unreachable
  с явной причиной. Результат HGS после запуска валидируется заново
  (decode_routes): каждая ожидаемая задача ровно один раз, допустимый
  исполнитель, сверка всех времён перегонов по Router; расхождение —
  явная HgsValidationError.

Погрузка/вывоз не меняются: валы возникают по фактическим завершениям проходов.
"""
import json
import os
import shutil
import subprocess
import tempfile

from .plows import PlowTask, OBJECTIVE_WEIGHTS, simulate

BLADE_EPS = 1e-6     # фактический отвал >= eff_width - BLADE_EPS
TIME_TOL = 1.0       # с, допуск сверки времён HGS против пересчёта Router
ENV_VAR = "SHIFTPLAN_HGS"
DEFAULT_TIME_LIMIT_S = 10.0
DEFAULT_SEED = 1


class HgsError(RuntimeError):
    """Базовая ошибка движка HGS (понятная, без внутренних трейсбеков)."""


class HgsBinaryNotFoundError(HgsError):
    """Бинарник HGS не найден ни одним из способов разрешения."""


class HgsValidationError(HgsError):
    """HGS вернул результат, не проходящий независимую проверку."""


def _repo_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))


def resolve_hgs_binary(path=None):
    """Разрешить путь к бинарнику hgs: явный -> env -> PATH -> сборка по умолчанию.

    Возвращает абсолютный путь. Не найден — HgsBinaryNotFoundError с подсказкой.
    """
    candidates = []
    if path:
        # явный путь от пользователя: если он неверен -- сразу понятная ошибка
        if not os.path.isfile(path):
            raise HgsBinaryNotFoundError(
                f"бинарник HGS не найден по явному пути: {path}. Соберите ядро "
                f"(см. hgs/core/README.md) или укажите другой путь через --hgs "
                f"PATH / переменную {ENV_VAR} / PATH.")
        return os.path.abspath(path)
    env = os.environ.get(ENV_VAR)
    if env:
        candidates.append(env)
    for name in ("hgs", "hgs.exe"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    build_dir = os.path.join(_repo_root(), "hgs", "core", "build")
    candidates.append(os.path.join(build_dir, "hgs.exe"))
    candidates.append(os.path.join(build_dir, "hgs"))

    checked = []
    for cand in candidates:
        if not cand:
            continue
        checked.append(cand)
        if os.path.isfile(cand):
            return os.path.abspath(cand)
    raise HgsBinaryNotFoundError(
        "бинарник HGS не найден. Проверены: "
        + "; ".join(checked)
        + ". Соберите ядро (см. hgs/core/README.md, например "
          "`g++ -O2 -std=c++17 -o hgs/core/build/hgs hgs/core/main.cpp "
          "hgs/core/instance.cpp hgs/core/hgs.cpp` или cmake), либо укажите "
          f"путь через --hgs PATH / переменную {ENV_VAR} / PATH.")


def travel_matrix(problem, router):
    """Полная матрица времён (сек) по всем узлам; недостижимо -> -1."""
    nodes = sorted(problem.nodes)
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    matrix = [[0.0] * n for _ in range(n)]
    for a in nodes:
        for b in nodes:
            if a == b:
                continue
            t, _path = router.travel(a, b)
            matrix[idx[a]][idx[b]] = float(t) if t is not None else -1.0
    return nodes, matrix


def _plow_can_serve(problem, routers, plow, edge):
    """Габарит + достижимость плеч старт->ребро->финиш (без sentinel)."""
    if not problem.fits(plow["width_m"], edge):
        return False
    router = routers[plow["id"]]
    t1, _ = router.travel(plow["start_node"], edge["from_node"])
    t2, _ = router.travel(edge["to_node"], plow["end_node"])
    return t1 is not None and t2 is not None


def build_hgs_instance(problem, routers, tasks):
    """Экземпляр hgs/SPEC.md + служебные индексы для декодирования.

    tasks: список (edge, pass_idx, eff_width) из plows.build_tasks.
    Возвращает (instance, hgs_tasks, svc_by_tid, task_meta), где hgs_tasks —
    список PlowTask (только задачи с >= 1 допустимым плугом; остальные
    вызывающий код отправляет в unreachable), svc_by_tid — service_time
    по классам, task_meta — [(edge, pass_idx, eff_width)].
    """
    node_ids = sorted(problem.nodes)
    node_index = {nid: i for i, nid in enumerate(node_ids)}

    classes = {}
    for plow in sorted(problem.plows, key=lambda p: p["id"]):
        ids, matrix = travel_matrix(problem, routers[plow["id"]])
        if ids != node_ids:  # pragma: no cover - защита от рассинхрона
            raise AssertionError("travel_matrix вернула не тот порядок узлов")
        classes[plow["id"]] = {"matrix": matrix}

    hgs_tasks = []
    svc_by_tid = []
    task_meta = []
    for edge, pass_idx, eff_width in tasks:
        svc = {}
        for plow in problem.plows:
            # декомпозиция консервативна: отвал должен покрывать eff_width
            if float(plow["blade_width_m"]) < eff_width - BLADE_EPS:
                continue
            if not _plow_can_serve(problem, routers, plow, edge):
                continue
            t = float(edge["length_m"]) / problem.work_speed_ms(plow, edge)
            svc[plow["id"]] = round(t, 6)
        if not svc:
            continue  # ни один плуг не может исполнить проход -> unreachable
        task = PlowTask(edge, pass_idx, eff_width, problem, problem.plows[0])
        hgs_tasks.append(task)
        svc_by_tid.append(svc)
        task_meta.append((edge, pass_idx, eff_width))

    hgs_task_list = []
    for tid, task in enumerate(hgs_tasks):
        hgs_task_list.append({
            "id": tid,
            "start_node": node_index[task.edge["from_node"]],
            "end_node": node_index[task.edge["to_node"]],
            "service_time": svc_by_tid[tid],
            "weight": round(task.weight, 6),
            "ready_time": 0.0,
        })

    instance = {
        "n_nodes": len(node_ids),
        "classes": classes,
        "tasks": hgs_task_list,
        "vehicles": [{
            "id": plow["id"], "class": plow["id"],
            "start_node": node_index[plow["start_node"]],
            "end_node": node_index[plow["end_node"]],
            "shift_start": float(plow["shift_start_s"]),
            "shift_end": float(plow["shift_end_s"]),
        } for plow in sorted(problem.plows, key=lambda p: p["id"])],
        "objective": OBJECTIVE_WEIGHTS,
        "params": {"time_limit_s": DEFAULT_TIME_LIMIT_S,
                   "seed": DEFAULT_SEED},
    }
    return instance, hgs_tasks, svc_by_tid, task_meta


def run_hgs(binary, instance, time_limit_s=None, seed=None, timeout_s=None):
    """Запустить бинарник HGS как subprocess, вернуть распарсенный выход.

    Ошибка запуска/нулевой код/битый JSON -> HgsError с stderr.
    """
    params = dict(instance.get("params", {}))
    if time_limit_s is not None:
        params["time_limit_s"] = float(time_limit_s)
    if seed is not None:
        params["seed"] = int(seed)
    inst = dict(instance, params=params)
    timeout = timeout_s or (float(params.get("time_limit_s", 10.0)) * 3 + 60)
    tmpdir = tempfile.mkdtemp(prefix="shiftplan_hgs_")
    inp = os.path.join(tmpdir, "in.json")
    outp = os.path.join(tmpdir, "out.json")
    with open(inp, "w", encoding="utf-8") as f:
        json.dump(inst, f, ensure_ascii=False)
    try:
        proc = subprocess.run(
            [binary, inp, outp], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise HgsError(
            f"HGS не уложился в {timeout:.0f} с (лимит "
            f"{params.get('time_limit_s')} с)") from None
    except OSError as e:
        raise HgsError(f"не удалось запустить HGS '{binary}': {e}") from None
    if proc.returncode != 0:
        raise HgsError(
            f"HGS завершился с кодом {proc.returncode}: "
            f"{(proc.stderr or proc.stdout or '').strip()[:500]}")
    try:
        with open(outp, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise HgsError(f"вывод HGS не прочитан ({e}); stderr: "
                       f"{(proc.stderr or '').strip()[:500]}") from None


def decode_routes(problem, routers, out, hgs_tasks, svc_by_tid):
    """Проверить выход HGS и собрать маршруты плугов.

    Проверки: статус; каждая ожидаемая задача ровно один раз (или явно
    unassigned); исполнитель допустим (габарит + отвал >= eff - BLADE_EPS);
    все перегоны достижимы и времённая сверка по Router (arrive/start/end,
    return_time) в пределах TIME_TOL. Любое расхождение — HgsValidationError.
    """
    if not isinstance(out, dict) or "routes" not in out:
        raise HgsValidationError(f"неожиданный формат выхода HGS: {out!r:.300}")
    plows = {p["id"]: p for p in problem.plows}
    expected = set(range(len(hgs_tasks)))
    seen = set()
    routes = {pid: [] for pid in plows}

    for route in out["routes"]:
        pid = route["vehicle"]
        if pid not in plows:
            raise HgsValidationError(f"HGS вернул маршрут чужой машины: {pid}")
        plow = plows[pid]
        router = routers[pid]
        now = float(plow["shift_start_s"])
        node = plow["start_node"]
        for visit in route["visits"]:
            tid = visit["task"]
            if tid not in expected:
                raise HgsValidationError(f"неизвестная/повторная задача {tid}")
            seen.add(tid)
            task = hgs_tasks[tid]
            edge = task.edge
            if float(plow["blade_width_m"]) < task.eff_width - BLADE_EPS:
                raise HgsValidationError(
                    f"плуг {pid} (отвал {plow['blade_width_m']}) назначен на "
                    f"проход eff={task.eff_width}, ребро {edge['id']}")
            if not problem.fits(plow["width_m"], edge):
                raise HgsValidationError(
                    f"плуг {pid} не проходит по габариту на ребро {edge['id']}")
            t, _ = router.travel(node, task.start_node)
            if t is None:
                raise HgsValidationError(
                    f"недостижимый перегон {node}->{task.start_node} "
                    f"(плуг {pid}, ребро {edge['id']})")
            arrive = now + t
            start = max(arrive, task.ready_s)
            end = start + svc_by_tid[tid][pid]
            if abs(arrive - visit["arrive"]) > TIME_TOL:
                raise HgsValidationError(
                    f"арифметика HGS не сходится: arrive {visit['arrive']} "
                    f"против {arrive} (плуг {pid}, задача {tid})")
            if abs(start - visit["start"]) > TIME_TOL:
                raise HgsValidationError(
                    f"арифметика HGS не сходится: start {visit['start']} "
                    f"против {start} (плуг {pid}, задача {tid})")
            if abs(end - visit["end"]) > TIME_TOL:
                raise HgsValidationError(
                    f"арифметика HGS не сходится: end {visit['end']} "
                    f"против {end} (плуг {pid}, задача {tid})")
            routes[pid].append(task)
            now = end
            node = task.end_node
        t, _ = router.travel(node, plow["end_node"])
        if t is None:
            raise HgsValidationError(
                f"недостижимый возврат {node}->{plow['end_node']} (плуг {pid})")
        if abs((now + t) - route["return_time"]) > TIME_TOL:
            raise HgsValidationError(
                f"return_time {route['return_time']} против {now + t} "
                f"(плуг {pid})")

    unassigned = set(out.get("unassigned", []))
    if not unassigned <= expected:
        raise HgsValidationError(
            f"HGS вернул unassigned вне ожидаемых задач: {unassigned - expected}")
    dup = seen - (expected - unassigned)
    if dup:
        raise HgsValidationError(f"задачи обслужены дважды или лишние: {dup}")
    missing = expected - unassigned - seen
    if missing:
        raise HgsValidationError(
            f"задачи выпали из результата HGS (ни в маршрутах, ни в "
            f"unassigned): {sorted(missing)}")
    return routes, sorted(unassigned)


def plan_plows_hgs(problem, routers, tasks, unreachable, binary=None,
                   time_limit_s=None, seed=None):
    """Плуги через HGS: тот же результат, что у plows.plan_plows.

    Задачи без допустимого исполнителя сохраняются в unreachable с причиной;
    unassigned из HGS (если есть) — тоже.
    """
    binary = resolve_hgs_binary(binary)
    instance, hgs_tasks, svc_by_tid, task_meta = build_hgs_instance(
        problem, routers, tasks)
    # задачи, не попавшие в instance, -- недостижимые обязательные проходы
    served_meta = {(t.edge["id"], t.pass_idx) for t in hgs_tasks}
    for edge, pass_idx, eff_width in tasks:
        if (edge["id"], pass_idx) in served_meta:
            continue
        need = min(pl["width_m"] for pl in problem.plows) + problem.clearance
        unreachable.append({
            "edge_id": edge["id"],
            "reason": (f"проход {pass_idx}: ни один плуг не может исполнить "
                       f"(габарит {need:.2f} м, отвал < eff_width "
                       f"{eff_width:.2f} м или недостижимость плеч)"),
        })

    out = run_hgs(binary, instance, time_limit_s=time_limit_s, seed=seed)
    routes, unassigned = decode_routes(problem, routers, out, hgs_tasks,
                                       svc_by_tid)
    for tid in unassigned:
        edge, pass_idx, eff_width = task_meta[tid]
        unreachable.append({
            "edge_id": edge["id"],
            "reason": (f"проход {pass_idx}: HGS не назначил исполнителя "
                       f"(status={out.get('status')})"),
        })

    result = {}
    for plow in problem.plows:
        sim = simulate(routes[plow["id"]], problem, routers[plow["id"]],
                       plow, with_legs=True)
        if sim is None:  # pragma: no cover - decode_routes уже проверил
            raise HgsValidationError(
                f"симуляция маршрута {plow['id']} невозможна после валидации")
        result[plow["id"]] = {"route": routes[plow["id"]], "sim": sim,
                              "objective": sim,
                              "engine": "hgs", "hgs_status": out.get("status")}
    return result
