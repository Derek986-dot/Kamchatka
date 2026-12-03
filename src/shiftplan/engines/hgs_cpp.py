"""Маршрутизация плугов через реальный бинарник HGS (адаптер shiftplan -> hgs/SPEC.md).

Бинарник разрешается строго: явный путь -> переменная окружения SHIFTPLAN_HGS ->
поиск в PATH -> стандартный путь сборки backend/hgs/core/build/hgs[.exe]. Если бинарник
не найден или subprocess завершился с ошибкой — явное HgsError; никакой подмены
stub-заглушкой и автоматического отката.

Адаптация модели:
- Класс HGS на каждый плуг (имя класса = id плуга): у машин разные матрицы
  времени (Router по её ширине/скорости) и разное service_time (рабочая
  скорость, снег/уклон), поэтому «уникальный class если отличаются» — здесь
  всегда.
- Декомпозиция по ширине: число проходов и эффективные ширины — от самого
  широкого габаритно доступного отвала (problem.passes). Исполнителем прохода
  с eff_width допускается только плуг, чей фактический отвал
  >= eff_width - BLADE_EPS (и габарит проходит). Компромисс: это консервативнее
  наивного «любой проход — любой подходящий по габариту плуг», зато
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

from ..domain.plows import OBJECTIVE_WEIGHTS, PlowTask, simulate

BLADE_EPS = 1e-6  # фактический отвал >= eff_width - BLADE_EPS
TIME_TOL = 1.0  # с, допуск сверки времён HGS против пересчёта Router
ENV_VAR = "SHIFTPLAN_HGS"
ENV_VAR_ALT = "SNEGOPLAN_HGS_BIN"
DEFAULT_TIME_LIMIT_S = 10.0
DEFAULT_SEED = 1


class HgsError(RuntimeError):
    """Базовая ошибка движка HGS (понятная, без внутренних трейсбеков)."""


class HgsBinaryNotFoundError(HgsError):
    """Бинарник HGS не найден ни одним из способов разрешения."""


class HgsValidationError(HgsError):
    """HGS вернул результат, не проходящий независимую проверку."""


def _repo_root():
    # src/shiftplan/engines/hgs_cpp.py -> repo root
    return os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )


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
                f"(см. docs/algorithms/hgs.md) или укажите другой путь через --hgs "
                f"PATH / переменную {ENV_VAR} / PATH."
            )
        return os.path.abspath(path)
    for var in (ENV_VAR_ALT, ENV_VAR):
        env = os.environ.get(var)
        if env:
            candidates.append(env)
    for name in ("hgs", "hgs.exe"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    build_dir = os.path.join(_repo_root(), "native", "hgs", "build")
    candidates.append(os.path.join(build_dir, "hgs.exe"))
    candidates.append(os.path.join(build_dir, "hgs"))
    release_dir = os.path.join(build_dir, "Release")
    candidates.append(os.path.join(release_dir, "hgs.exe"))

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
        + ". Соберите ядро (см. docs/algorithms/hgs.md, например "
        "`g++ -O2 -std=c++17 -o native/hgs/build/hgs "
        "native/hgs/main.cpp native/hgs/instance.cpp "
        "native/hgs/hgs.cpp` или cmake), либо укажите "
        f"путь через --hgs PATH / переменную {ENV_VAR} / PATH."
    )


def hgs_build_info(path=None):
    """Прочитать BUILD_INFO.json рядом с бинарником (T2.2/T2.8).

    Возвращает dict или None; ошибки чтения не роняют вызов.
    """
    try:
        binary = resolve_hgs_binary(path)
    except HgsBinaryNotFoundError:
        return None
    info_path = os.path.join(os.path.dirname(binary), "BUILD_INFO.json")
    try:
        with open(info_path, encoding="utf-8") as stream:
            info = json.load(stream)
    except (OSError, ValueError):
        return {"path": binary}
    if isinstance(info, dict):
        info.setdefault("path", binary)
        return info
    return {"path": binary}


def travel_matrix(problem, router):
    """Полная матрица времён (сек) по всем узлам; недостижимо -> -1.

    O(N) Dijkstra по полному графу; оставлена для малых графов и отладки.
    Штатный адаптер использует компактную матрицу (см. build_hgs_instance).
    """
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


def compact_travel_matrix(router, sources, targets):
    """Компактная матрица времён по объединённому множеству узлов.

    sources/targets — подмножества итоговых индексов узлов (node ids).
    Поиск — по полному графу router: один Dijkstra с остановкой после
    достижения всех целей (router.one_to_many) на каждый источник вместо
    запуска на каждую пару. Возвращает (nodes, matrix): nodes — отсортированные
    node ids (строки матрицы/столбцы), недостижимое плечо = -1.
    """
    nodes = sorted(set(sources) | set(targets))
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    matrix = [[-1.0] * n for _ in range(n)]
    for i, _node in enumerate(nodes):
        matrix[i][i] = 0.0
    for src in sources:
        times = router.one_to_many(src, targets)
        row = idx[src]
        for dst, t in times.items():
            matrix[row][idx[dst]] = float(t)
    return nodes, matrix


def _plow_reach_sets(router, plow):
    """Достижимость для sentinel-защиты: вперёд от старта и назад к финишу.

    Два обхода на плуг вместо двух Dijkstra на каждую задачу: задача
    обслуживается, только если from_node в прямой достижимости от старта,
    а to_node в обратной достижимости от финиша (эквивалентно тому, что оба
    плеча router.travel не None: веса неотрицательны).
    """
    return (router.reachable_from(plow["start_node"]), router.reachable_to(plow["end_node"]))


def build_hgs_instance(problem, routers, tasks):
    """Экземпляр hgs/SPEC.md + служебные индексы для декодирования.

    tasks: список (edge, pass_idx, eff_width) из plows.build_tasks.
    Возвращает (instance, hgs_tasks, svc_by_tid, task_meta), где hgs_tasks —
    список PlowTask (только задачи с >= 1 допустимым плугом; остальные
    вызывающий код отправляет в unreachable), svc_by_tid — service_time
    по классам, task_meta — [(edge, pass_idx, eff_width)].

    Матрица времён компактная: индексы — общий упорядоченный набор для всех
    классов (все старты и финиши плугов плюс начала и концы валидных задач);
    матрицы классов отличаются только временами (свой Router у каждого плуга),
    но одинаковы по узлам. Каждая строка считается одним Dijkstra по полному
    графу с остановкой после достижения нужных целей (router.one_to_many, та
    же логика времени, что в router.travel).
    Достижимость плеч для фильтра совместимости — один прямой обход от старта
    и один обратный от финиша на плуг (_plow_reach_sets).
    """
    reach = {}
    reach_cache = {}
    for plow in problem.plows:
        # Одинаковые по ширине и скорости плуги имеют одинаковые Router и,
        # значит, одинаковые достижимости: считаем на класс, не на машину.
        key = (
            float(plow["width_m"]),
            float(problem.empty_speed_ms(plow)),
            str(plow["start_node"]),
            str(plow["end_node"]),
        )
        if key not in reach_cache:
            reach_cache[key] = _plow_reach_sets(routers[plow["id"]], plow)
        reach[plow["id"]] = reach_cache[key]

    def can_serve(plow, edge):
        if not problem.fits(plow["width_m"], edge):
            return False
        fwd, bwd = reach[plow["id"]]
        return edge["from_node"] in fwd and edge["to_node"] in bwd

    hgs_tasks = []
    svc_by_tid = []
    task_meta = []
    for edge, pass_idx, eff_width in tasks:
        svc = {}
        for plow in problem.plows:
            # декомпозиция консервативна: отвал должен покрывать eff_width
            if float(plow["blade_width_m"]) < eff_width - BLADE_EPS:
                continue
            if not can_serve(plow, edge):
                continue
            t = float(edge["length_m"]) / problem.work_speed_ms(plow, edge)
            svc[plow["id"]] = round(t, 6)
        if not svc:
            continue  # ни один плуг не может исполнить проход -> unreachable
        task = PlowTask(edge, pass_idx, eff_width, problem, problem.plows[0])
        hgs_tasks.append(task)
        svc_by_tid.append(svc)
        task_meta.append((edge, pass_idx, eff_width))

    # компактные матрицы: общий для всех классов набор узлов (все старты и
    # финиши плугов + концы задач как строки, начала задач + финиши как
    # столбцы), чтобы матрицы классов были согласованы по индексам даже при
    # разных базах вне фронта работ; поиск по полному графу router, один
    # Dijkstra (router.one_to_many) на каждый нужный источник
    row_nodes = {p["start_node"] for p in problem.plows}
    row_nodes |= {t.end_node for t in hgs_tasks}
    col_nodes = {p["end_node"] for p in problem.plows}
    col_nodes |= {t.start_node for t in hgs_tasks}
    classes = {}
    matrix_nodes = None
    matrix_cache = {}
    for plow in sorted(problem.plows, key=lambda p: p["id"]):
        # Компактная матрица зависит только от проходимости (ширина) и холостой
        # скорости, а не от id плуга. Для одинаковых машин переиспользуем
        # готовую матрицу: иначе на 10 плугах один и тот же Dijkstra-набор
        # считается 10 раз.
        key = (float(plow["width_m"]), float(problem.empty_speed_ms(plow)))
        if key not in matrix_cache:
            router = routers[plow["id"]]
            matrix_cache[key] = compact_travel_matrix(router, row_nodes, col_nodes)
        nodes, matrix = matrix_cache[key]
        if matrix_nodes is None:
            matrix_nodes = nodes
        elif nodes != matrix_nodes:  # pragma: no cover - множества одинаковы
            raise AssertionError("компактные матрицы классов разошлись по узлам")
        classes[plow["id"]] = {"matrix": matrix}

    if matrix_nodes is None:  # pragma: no cover - защита от пустого списка плугов
        raise ValueError("нет плугов для построения компактной матрицы")
    node_ids = matrix_nodes
    node_index = {nid: i for i, nid in enumerate(node_ids)}

    hgs_task_list = []
    for tid, task in enumerate(hgs_tasks):
        hgs_task_list.append(
            {
                "id": tid,
                "start_node": node_index[task.edge["from_node"]],
                "end_node": node_index[task.edge["to_node"]],
                "service_time": svc_by_tid[tid],
                "weight": round(task.weight, 6),
                "ready_time": 0.0,
            }
        )

    instance = {
        "n_nodes": len(node_ids),
        "classes": classes,
        "tasks": hgs_task_list,
        "vehicles": [
            {
                "id": plow["id"],
                "class": plow["id"],
                "start_node": node_index[plow["start_node"]],
                "end_node": node_index[plow["end_node"]],
                "shift_start": float(plow["shift_start_s"]),
                "shift_end": float(plow["shift_end_s"]),
            }
            for plow in sorted(problem.plows, key=lambda p: p["id"])
        ],
        "objective": OBJECTIVE_WEIGHTS,
        "params": {"time_limit_s": DEFAULT_TIME_LIMIT_S, "seed": DEFAULT_SEED},
    }
    return instance, hgs_tasks, svc_by_tid, task_meta


def _is_ascii(path):
    return all(ord(ch) < 128 for ch in str(path))


def _ascii_tempdir():
    """Временный каталог с ASCII-путём (Windows HGS не любит кириллицу).

    Сначала обычный ``%TEMP%``; если он не ASCII — ``HGS_TMP_DIR`` или
    ``<SystemDrive>:\\hgs_tmp``. Если и это недоступно, возвращается
    исходный каталог: ошибка будет диагностирована на уровне HGS.
    """
    path = tempfile.mkdtemp(prefix="shiftplan_hgs_")
    if _is_ascii(path):
        return path
    base = os.environ.get("HGS_TMP_DIR") or os.path.join(
        os.environ.get("SystemDrive", "C:"), "hgs_tmp"
    )
    try:
        os.makedirs(base, exist_ok=True)
        return tempfile.mkdtemp(prefix="shiftplan_hgs_", dir=base)
    except OSError:
        return path


def _decode_hgs_output(text, source):
    try:
        out = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise HgsError(f"вывод HGS не разобран ({exc}); {source}") from None
    if not isinstance(out, dict):
        raise HgsError(f"вывод HGS не объект JSON; {source}")
    if out.get("status") == "error":
        raise HgsError(f"HGS вернул ошибку: {out.get('error')!r}")
    return out


def run_hgs(binary, instance, time_limit_s=None, seed=None, timeout_s=None):
    """Запустить бинарник HGS как subprocess, вернуть распарсенный выход.

    Предпочтительный режим — stdin/stdout (``hgs - -``): не зависит от
    не-ASCII путей Windows. Если потоковый запуск не удался, используется
    файловый режим во временном каталоге с ASCII-путём (F-12 / ALG-08).
    Неположительный лимит времени — явная ошибка до запуска (ALG-09).
    """
    params = dict(instance.get("params", {}))
    if time_limit_s is not None:
        limit = float(time_limit_s)
        if limit <= 0:
            raise HgsError(f"time_limit_s должен быть > 0, получено {limit:g}")
        params["time_limit_s"] = limit
    if seed is not None:
        params["seed"] = int(seed)
    inst = dict(instance, params=params)
    timeout = timeout_s or (float(params.get("time_limit_s", 10.0)) * 3 + 60)
    payload = json.dumps(inst, ensure_ascii=False).encode("utf-8")

    stream_error = ""
    try:
        proc = subprocess.run(
            [binary, "-", "-"], input=payload, capture_output=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        raise HgsError(
            f"HGS не уложился в {timeout:.0f} с (лимит {params.get('time_limit_s')} с)"
        ) from None
    except OSError as e:
        raise HgsError(f"не удалось запустить HGS '{binary}': {e}") from None
    if proc.returncode == 0 and proc.stdout.strip():
        return _decode_hgs_output(proc.stdout.decode("utf-8", "replace"), "режим stdin/stdout")
    stream_error = (proc.stderr or b"").decode("utf-8", "replace").strip()[:300]

    tmpdir = _ascii_tempdir()
    inp = os.path.join(tmpdir, "in.json")
    outp = os.path.join(tmpdir, "out.json")
    with open(inp, "wb") as f:
        f.write(payload)
    try:
        proc = subprocess.run(
            [binary, inp, outp],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise HgsError(
            f"HGS не уложился в {timeout:.0f} с (лимит {params.get('time_limit_s')} с)"
        ) from None
    except OSError as e:
        raise HgsError(f"не удалось запустить HGS '{binary}': {e}") from None
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:500]
        raise HgsError(
            f"HGS завершился с кодом {proc.returncode}: {detail}"
            + (f" (stdin/stdout: {stream_error})" if stream_error else "")
        )
    try:
        with open(outp, encoding="utf-8") as f:
            text = f.read()
    except OSError as exc:
        raise HgsError(
            f"вывод HGS не прочитан ({exc}); stderr: {(proc.stderr or '').strip()[:500]}"
        ) from None
    return _decode_hgs_output(text, f"файл {outp}")


def decode_routes(problem, routers, out, hgs_tasks, svc_by_tid):
    """Проверить выход HGS и собрать маршруты плугов.

    Проверки: статус; каждая ожидаемая задача ровно один раз (или явно
    unassigned); исполнитель допустим (габарит + отвал >= eff - BLADE_EPS);
    все перегоны достижимы и времённая сверка по Router (arrive/start/end,
    return_time) в пределах TIME_TOL. Любое расхождение — HgsValidationError.
    """
    if not isinstance(out, dict) or "routes" not in out:
        raise HgsValidationError(f"неожиданный формат выхода HGS: {out!r:.300}")
    status = out.get("status")
    if status not in ("ok", "infeasible"):
        raise HgsValidationError(
            f"HGS вернул неподдерживаемый статус {status!r} (ожидалось ok/infeasible)"
        )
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
                raise HgsValidationError(f"неизвестная задача {tid}")
            if tid in seen:
                raise HgsValidationError(f"задача {tid} обслужена дважды (плуг {pid})")
            seen.add(tid)
            task = hgs_tasks[tid]
            edge = task.edge
            if float(plow["blade_width_m"]) < task.eff_width - BLADE_EPS:
                raise HgsValidationError(
                    f"плуг {pid} (отвал {plow['blade_width_m']}) назначен на "
                    f"проход eff={task.eff_width}, ребро {edge['id']}"
                )
            if not problem.fits(plow["width_m"], edge):
                raise HgsValidationError(
                    f"плуг {pid} не проходит по габариту на ребро {edge['id']}"
                )
            t, _ = router.travel(node, task.start_node)
            if t is None:
                raise HgsValidationError(
                    f"недостижимый перегон {node}->{task.start_node} "
                    f"(плуг {pid}, ребро {edge['id']})"
                )
            svc = svc_by_tid[tid].get(pid)
            if svc is None:
                raise HgsValidationError(
                    f"для задачи {tid} нет service_time плуга {pid}: "
                    f"HGS назначил недопустимого исполнителя"
                )
            arrive = now + t
            start = max(arrive, task.ready_s)
            end = start + svc
            if abs(arrive - visit["arrive"]) > TIME_TOL:
                raise HgsValidationError(
                    f"арифметика HGS не сходится: arrive {visit['arrive']} "
                    f"против {arrive} (плуг {pid}, задача {tid})"
                )
            if abs(start - visit["start"]) > TIME_TOL:
                raise HgsValidationError(
                    f"арифметика HGS не сходится: start {visit['start']} "
                    f"против {start} (плуг {pid}, задача {tid})"
                )
            if abs(end - visit["end"]) > TIME_TOL:
                raise HgsValidationError(
                    f"арифметика HGS не сходится: end {visit['end']} "
                    f"против {end} (плуг {pid}, задача {tid})"
                )
            routes[pid].append(task)
            now = end
            node = task.end_node
        t, _ = router.travel(node, plow["end_node"])
        if t is None:
            raise HgsValidationError(
                f"недостижимый возврат {node}->{plow['end_node']} (плуг {pid})"
            )
        if abs((now + t) - route["return_time"]) > TIME_TOL:
            raise HgsValidationError(
                f"return_time {route['return_time']} против {now + t} (плуг {pid})"
            )

    unassigned = set(out.get("unassigned", []))
    if not unassigned <= expected:
        raise HgsValidationError(
            f"HGS вернул unassigned вне ожидаемых задач: {unassigned - expected}"
        )
    both = seen & unassigned
    if both:
        raise HgsValidationError(f"задачи одновременно обслужены и в unassigned: {sorted(both)}")
    missing = expected - unassigned - seen
    if missing:
        raise HgsValidationError(
            f"задачи выпали из результата HGS (ни в маршрутах, ни в unassigned): {sorted(missing)}"
        )
    return routes, sorted(unassigned)


def plan_plows_hgs(problem, routers, tasks, unreachable, binary=None, time_limit_s=None, seed=None):
    """Плуги через HGS: тот же результат, что у plows.plan_plows.

    Задачи без допустимого исполнителя сохраняются в unreachable с причиной;
    unassigned из HGS (если есть) — тоже.
    """
    binary = resolve_hgs_binary(binary)
    if not problem.plows:
        return {}
    instance, hgs_tasks, svc_by_tid, task_meta = build_hgs_instance(problem, routers, tasks)
    # задачи, не попавшие в instance, -- недостижимые обязательные проходы
    served_meta = {(t.edge["id"], t.pass_idx) for t in hgs_tasks}
    for edge, pass_idx, eff_width in tasks:
        if (edge["id"], pass_idx) in served_meta:
            continue
        need = min(pl["width_m"] for pl in problem.plows) + problem.clearance
        unreachable.append(
            {
                "edge_id": edge["id"],
                "reason": (
                    f"проход {pass_idx}: ни один плуг не может исполнить "
                    f"(габарит {need:.2f} м, отвал < eff_width "
                    f"{eff_width:.2f} м или недостижимость плеч)"
                ),
            }
        )

    out = run_hgs(binary, instance, time_limit_s=time_limit_s, seed=seed)
    routes, unassigned = decode_routes(problem, routers, out, hgs_tasks, svc_by_tid)
    for tid in unassigned:
        edge, pass_idx, eff_width = task_meta[tid]
        unreachable.append(
            {
                "edge_id": edge["id"],
                "reason": (
                    f"проход {pass_idx}: HGS не назначил исполнителя (status={out.get('status')})"
                ),
            }
        )

    result = {}
    for plow in problem.plows:
        # HGS-задачи в instance создавались с базовым плугом; для таймлайна
        # пересобираем их с фактическим исполнителем, иначе service_time
        # (и готовность валов) считались бы по чужой скорости.
        route = [
            PlowTask(task.edge, task.pass_idx, task.eff_width, problem, plow)
            for task in routes[plow["id"]]
        ]
        sim = simulate(route, problem, routers[plow["id"]], plow, with_legs=True)
        if sim is None:  # pragma: no cover - decode_routes уже проверил
            raise HgsValidationError(f"симуляция маршрута {plow['id']} невозможна после валидации")
        result[plow["id"]] = {
            "route": route,
            "sim": sim,
            "objective": sim,
            "engine": "hgs",
            "hgs_status": out.get("status"),
        }
    return result
