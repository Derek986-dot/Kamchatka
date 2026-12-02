"""Local HTTP API and operator dashboard for the analytics pilot.

Страницы (WEB-15/WEB-16):

- ``/`` — список смен (протокол, счётчики решений, покрытие);
- ``/dashboard/<shift>`` — очередь событий, решения оператора, покрытие,
  отдельная вкладка карты (не блокирует список);
- ``/calibration`` — кандидат калибровки (группы, метрики before/after),
  approve/reject/rollback и журнал решений;
- ``/policy`` — политика рёбер (веса, skip, evidence по сменам),
  объяснение изменений и план до/после.

Данные отдаются JSON-ручками под ``/api/*``; HTML — статический каркас,
все строки из БД попадают в DOM только через ``textContent``/``createElement``.
Модуль использует только стандартную библиотеку: пилот запускается из
checkout без веб-фреймворка.

Запуск::

    python -m shiftplan.analytics.web --db analytics.sqlite --port 8090
"""

import argparse
import contextlib
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from ..domain.policy import DEFAULTS
from . import workflow
from .policy_learning import collect_signals
from .protocol import REASONS, ConflictError, ProtocolStore, event_contract

REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
)
DEFAULT_INPUT = os.path.join(REPO_ROOT, "data", "examples", "input.json")

_PLAN_CACHE = {}
_PLAN_CACHE_LOCK = threading.Lock()
_PLAN_CACHE_MAX = 8


# --------------------------------------------------------------- представление
def _profile_card(profile):
    """Компактная карточка профиля для JSON-ручек."""
    if not profile:
        return None
    metrics = profile.get("metrics") or {}
    policy = profile.get("edge_policy")
    policy = policy if isinstance(policy, dict) else None
    return {
        "version": profile.get("version"),
        "status": profile.get("status"),
        "sufficient": bool(metrics.get("sufficient")),
        "created_at": profile.get("created_at"),
        "created_by": profile.get("created_by"),
        "approved_at": profile.get("approved_at"),
        "approved_by": profile.get("approved_by"),
        "comment": profile.get("comment"),
        "groups": profile.get("groups") or {},
        "insufficient_groups": profile.get("insufficient_groups") or [],
        "metrics": metrics,
        "based_on": profile.get("based_on") or [],
        "holdout": profile.get("holdout") or [],
        "edge_policy": (
            {
                "version": policy.get("version"),
                "edges": len(policy.get("edges") or {}),
                "based_on": policy.get("based_on") or [],
            }
            if policy
            else None
        ),
    }


def _review_counts(protocol):
    counts = {}
    for event in (protocol or {}).get("events", []):
        status = (event.get("review") or {}).get("status", "open")
        counts[status] = counts.get(status, 0) + 1
    return counts


def _shift_summary(store, shift_id):
    history = store.history(shift_id)
    latest = history[0] if history else None
    analysis = store.get_analysis(shift_id) or {}
    counts = _review_counts(latest)
    return {
        "shift_id": shift_id,
        "protocol_version": latest["version"] if latest else None,
        "protocol_status": latest["status"] if latest else None,
        "versions": len(history),
        "open": counts.get("open", 0),
        "confirmed": counts.get("confirmed", 0),
        "rejected": counts.get("rejected", 0),
        "coverage": analysis.get("coverage"),
    }


def _shift_ids(store):
    """Смены с протоколом или сохранённым анализом, без дублей."""
    seen = []
    for shift_id in list(store.protocol_shifts()) + list(store.analysis_shifts()):
        if shift_id not in seen:
            seen.append(shift_id)
    return sorted(seen)


def _calibration_payload(store):
    profiles = store.list_profiles()
    active = store.active_profile()
    return {
        "active": _profile_card(active),
        "profiles": [_profile_card(profile) for profile in profiles],
        "decisions": store.decisions(),
        "shifts": store.protocol_shifts(),
        "closed_shifts": [batch["shift_id"] for batch in store.closed_observations()],
        "reasons": list(REASONS),
    }


# --------------------------------------------------------------- план до/после
def _plan_signature(profile):
    if not profile:
        return "none"
    return json.dumps(
        {
            "version": profile.get("version"),
            "status": profile.get("status"),
            "groups": profile.get("groups"),
            "edge_policy": profile.get("edge_policy"),
        },
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )


def _summarize_plan(plan, input_path):
    routes = {}
    for vehicle in plan.get("vehicles", []):
        if vehicle.get("class") != "plow":
            continue
        routes[vehicle.get("id")] = [
            leg.get("edge_id")
            for leg in vehicle.get("timeline", [])
            if leg.get("kind") == "work" and leg.get("edge_id")
        ]
    metrics = plan.get("metrics") or {}
    return {
        "available": True,
        "engine": "swgi",
        "input": input_path,
        "metrics": {"total": metrics.get("total") or {}, "plows": metrics.get("plows") or {}},
        "skipped_edges": list((plan.get("meta") or {}).get("skipped_edges") or []),
        "routes": routes,
        "windrows": len(plan.get("windrows") or []),
        "road_events": len(plan.get("road_events") or []),
    }


def _build_plan_summary(input_path, profile):
    """План для профиля; кандидат в предпросмотре считается approved."""
    from ..domain.model import Problem
    from ..plan import build_plan

    with open(input_path, encoding="utf-8") as handle:
        data = json.load(handle)
    meta = data.setdefault("meta", {})
    if isinstance(profile, dict) and profile.get("version"):
        preview = json.loads(json.dumps(profile))
        # Планировщик применяет только approved-профиль; для предпросмотра
        # «что будет после approve» статус поднимается явно и не сохраняется.
        preview["status"] = "approved"
        meta["calibration_profile"] = preview
    else:
        meta.pop("calibration_profile", None)
    plan = build_plan(Problem(data), engine="swgi")
    return _summarize_plan(plan, input_path)


def _plan_summary(input_path, profile):
    """Кэшированный план; ошибка возвращается как available=false."""
    if not input_path or not os.path.isfile(input_path):
        return {
            "available": False,
            "engine": "swgi",
            "input": input_path,
            "error": f"входной файл не найден: {input_path}",
        }
    try:
        mtime = os.path.getmtime(input_path)
    except OSError as exc:
        return {"available": False, "engine": "swgi", "input": input_path, "error": str(exc)}
    key = (os.path.normcase(os.path.abspath(input_path)), mtime, _plan_signature(profile))
    with _PLAN_CACHE_LOCK:
        cached = _PLAN_CACHE.get(key)
    if cached is not None:
        return json.loads(json.dumps(cached, ensure_ascii=False))
    try:
        summary = _build_plan_summary(input_path, profile)
    except Exception as exc:  # noqa: BLE001 - показываем оператору текст ошибки
        return {
            "available": False,
            "engine": "swgi",
            "input": input_path,
            "error": f"{type(exc).__name__}: {exc}",
        }
    with _PLAN_CACHE_LOCK:
        if len(_PLAN_CACHE) >= _PLAN_CACHE_MAX:
            _PLAN_CACHE.pop(next(iter(_PLAN_CACHE)))
        _PLAN_CACHE[key] = summary
    return json.loads(json.dumps(summary, ensure_ascii=False))


def _delta(before, after):
    if isinstance(before, (int, float)) and isinstance(after, (int, float)):
        return round(float(after) - float(before), 4)
    return None


def _first_difference(before, after):
    limit = min(len(before), len(after))
    for index in range(limit):
        if before[index] != after[index]:
            return index
    return limit


def _diff_plans(before, after):
    diff = {"total": {}, "plows": {}, "skipped_edges": {}, "routes_changed": []}
    if not (before.get("available") and after.get("available")):
        return diff
    before_total = before["metrics"].get("total") or {}
    for key, value in (after["metrics"].get("total") or {}).items():
        old = before_total.get(key)
        if old != value:
            diff["total"][key] = {"before": old, "after": value, "delta": _delta(old, value)}
    before_plows = before["metrics"].get("plows") or {}
    after_plows = after["metrics"].get("plows") or {}
    for plow_id in sorted(set(before_plows) | set(after_plows)):
        old_row = before_plows.get(plow_id) or {}
        new_row = after_plows.get(plow_id) or {}
        changed = {}
        for key in sorted(set(old_row) | set(new_row)):
            if old_row.get(key) != new_row.get(key):
                changed[key] = {
                    "before": old_row.get(key),
                    "after": new_row.get(key),
                    "delta": _delta(old_row.get(key), new_row.get(key)),
                }
        if changed:
            diff["plows"][plow_id] = changed
    old_skipped = list(before.get("skipped_edges") or [])
    new_skipped = list(after.get("skipped_edges") or [])
    diff["skipped_edges"] = {
        "before": old_skipped,
        "after": new_skipped,
        "added": sorted(set(new_skipped) - set(old_skipped)),
        "removed": sorted(set(old_skipped) - set(new_skipped)),
    }
    before_routes = before.get("routes") or {}
    after_routes = after.get("routes") or {}
    for plow_id in sorted(set(before_routes) | set(after_routes)):
        old_route = before_routes.get(plow_id) or []
        new_route = after_routes.get(plow_id) or []
        if old_route != new_route:
            diff["routes_changed"].append(
                {
                    "vehicle_id": plow_id,
                    "before": old_route,
                    "after": new_route,
                    "uses_before": len(old_route),
                    "uses_after": len(new_route),
                    "first_difference": _first_difference(old_route, new_route),
                }
            )
    return diff


def _edge_usage(plan):
    counts = {}
    for route in (plan.get("routes") or {}).values():
        for edge_id in route:
            counts[edge_id] = counts.get(edge_id, 0) + 1
    return counts


# --------------------------------------------------------------- edge policy
def _evidence_by_shift(signals):
    out = {}
    for signal in signals or []:
        for kind in ("missing", "extra", "deviation"):
            for edge_id, count in (signal.get(kind) or {}).items():
                out.setdefault(str(edge_id), []).append(
                    {
                        "shift_id": signal.get("shift_id"),
                        "kind": kind,
                        "count": count,
                    }
                )
    return out


def _policy_rows(policy, *, before_usage=None, after_usage=None, by_shift=None):
    defaults = dict(DEFAULTS)
    defaults.update(policy.get("defaults") or {})
    edges = policy.get("edges") or {}
    rows = []
    for edge_id in sorted(edges):
        rule = dict(defaults)
        rule.update(edges[edge_id] or {})
        evidence = (edges[edge_id] or {}).get("evidence") or {}
        rows.append(
            {
                "edge_id": edge_id,
                "travel_multiplier": float(rule.get("travel_multiplier", 1.0)),
                "priority_multiplier": float(rule.get("priority_multiplier", 1.0)),
                "skip_service": bool(rule.get("skip_service", False)),
                "evidence": evidence,
                "by_shift": (by_shift or {}).get(edge_id, []),
                "route_uses_before": (
                    (before_usage or {}).get(edge_id, 0) if before_usage is not None else None
                ),
                "route_uses_after": (
                    (after_usage or {}).get(edge_id, 0) if after_usage is not None else None
                ),
            }
        )
    return rows


def _explanation_line(row):
    parts = []
    if abs(row["travel_multiplier"] - 1.0) > 1e-9:
        parts.append(f"travel ×{row['travel_multiplier']:g}")
    if abs(row["priority_multiplier"] - 1.0) > 1e-9:
        parts.append(f"priority ×{row['priority_multiplier']:g}")
    if row["skip_service"]:
        parts.append("уборка отключена")
    evidence = row.get("evidence") or {}
    basis = "подтверждено смен: missing {}, extra {}, deviation {}".format(
        evidence.get("missing_shifts", 0),
        evidence.get("extra_shifts", 0),
        evidence.get("deviation_shifts", 0),
    )
    text = f"{row['edge_id']}: " + (", ".join(parts) if parts else "без изменений")
    text += f" ({basis})"
    if (
        row.get("route_uses_before") is not None
        and row.get("route_uses_after") is not None
        and row["route_uses_before"] != row["route_uses_after"]
    ):
        text += f"; в маршрутах {row['route_uses_before']} → {row['route_uses_after']}"
    return text


def _policy_summary(rows, diff, before_plan, after_plan):
    lines = []
    lines.append(f"Политика меняет рёбер: {len(rows)}")
    added = (diff.get("skipped_edges") or {}).get("added") or []
    removed = (diff.get("skipped_edges") or {}).get("removed") or []
    if added:
        lines.append("Уборка отключена: " + ", ".join(added))
    if removed:
        lines.append("Уборка возвращена: " + ", ".join(removed))
    changed = diff.get("routes_changed") or []
    if changed:
        lines.append(
            "Маршрут изменился у машин: " + ", ".join(item["vehicle_id"] for item in changed)
        )
    if diff.get("total"):
        lines.append("Метрики плана изменились: " + ", ".join(sorted(diff["total"])))
    if not before_plan.get("available"):
        lines.append("План «до» недоступен: " + str(before_plan.get("error") or "нет данных"))
    if not after_plan.get("available"):
        lines.append("План «после» недоступен: " + str(after_plan.get("error") or "нет данных"))
    if not changed and not diff.get("total") and not added and not removed:
        lines.append("План не изменился: политика не влияет на этот вход")
    return lines


def _policy_detail(store, profile, *, input_path):
    policy = profile.get("edge_policy") or {}
    based_on = list(policy.get("based_on") or [])
    signals = collect_signals(store, based_on or None)
    by_shift = _evidence_by_shift(signals)
    before_plan = _plan_summary(input_path, store.active_profile())
    after_plan = _plan_summary(input_path, profile)
    diff = _diff_plans(before_plan, after_plan)
    rows = _policy_rows(
        policy,
        before_usage=_edge_usage(before_plan) if before_plan.get("available") else None,
        after_usage=_edge_usage(after_plan) if after_plan.get("available") else None,
        by_shift=by_shift,
    )
    return {
        "version": profile.get("version"),
        "status": profile.get("status"),
        "policy_version": policy.get("version"),
        "created_at": profile.get("created_at"),
        "created_by": profile.get("created_by"),
        "approved_at": profile.get("approved_at"),
        "approved_by": profile.get("approved_by"),
        "comment": profile.get("comment"),
        "sufficient": bool((profile.get("metrics") or {}).get("sufficient")),
        "based_on": profile.get("based_on") or [],
        "holdout": profile.get("holdout") or [],
        "defaults": policy.get("defaults") or dict(DEFAULTS),
        "edges": rows,
        "signals": signals,
        "explanation": [_explanation_line(row) for row in rows],
        "summary": _policy_summary(rows, diff, before_plan, after_plan),
        "plan": {
            "available": bool(before_plan.get("available") and after_plan.get("available")),
            "error": before_plan.get("error") or after_plan.get("error"),
            "engine": "swgi",
            "input": input_path,
            "before": before_plan,
            "after": after_plan,
            "diff": diff,
        },
        "decisions": store.decisions(profile.get("version")),
    }


# --------------------------------------------------------------- HTML-каркас
_STYLE = """
:root{color-scheme:light}
body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;color:#15202b;background:#f6f8fa}
header{background:#17324d;color:#fff;padding:12px 20px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}
header h1{font-size:18px;margin:0;font-weight:600}
nav a{color:#cfe4f7;margin-right:12px;text-decoration:none}
nav a:hover{text-decoration:underline}
main{padding:16px 20px;max-width:1280px}
h2{font-size:20px;margin:0 0 12px}
h3{font-size:16px;margin:0 0 10px}
h4{font-size:14px;margin:12px 0 6px}
.card{border:1px solid #d7dee5;border-radius:8px;background:#fff;padding:12px 14px;margin:0 0 14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border-bottom:1px solid #e3e8ed;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#eef2f6;font-weight:600}
button{padding:6px 10px;margin:2px 4px 2px 0;cursor:pointer}
input,select{padding:5px 7px;margin:2px 6px 2px 0;max-width:100%}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.muted{color:#607080}
.error{color:#a12a2a;font-weight:600}
.ok{color:#286b35}
.map{width:100%;height:380px;background:#edf2f5;border-radius:8px}
.map line{stroke:#9fb0bf;stroke-width:2}
.map line.work{stroke:#1261a0;stroke-width:3}
.map text{font-size:10px;fill:#405060}
ul{margin:0;padding-left:20px}
li{margin:3px 0}
"""

_COMMON_JS = r"""
const el = function (tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) { node.textContent = String(text); }
  if (cls) { node.className = cls; }
  return node;
};
const clear = function (node) { while (node.firstChild) { node.removeChild(node.firstChild); } };
const api = async function (path, options) {
  const response = await fetch(path, options || {});
  const raw = await response.text();
  let data = {};
  if (raw) { try { data = JSON.parse(raw); } catch (err) { data = { error: raw }; } }
  if (!response.ok) { throw new Error((data && data.error) || ('HTTP ' + response.status)); }
  return data;
};
const post = function (path, body) {
  return api(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body || {}) });
};
const patch = function (path, body) {
  return api(path, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body || {}) });
};
const fmt = function (value, digits) {
  if (value === null || value === undefined) { return '—'; }
  if (typeof value === 'number') { return value.toFixed(digits === undefined ? 1 : digits); }
  return String(value);
};
const link = function (href, text) { const a = el('a', text); a.href = href; return a; };
const table = function (headers, rows) {
  const node = el('table');
  const head = el('thead');
  const headRow = el('tr');
  headers.forEach(function (title) { headRow.append(el('th', title)); });
  head.append(headRow);
  node.append(head);
  const body = el('tbody');
  rows.forEach(function (cells) {
    const row = el('tr');
    cells.forEach(function (cell) {
      const td = el('td');
      if (cell instanceof Node) { td.append(cell); } else { td.textContent = (cell === null || cell === undefined) ? '—' : String(cell); }
      row.append(td);
    });
    body.append(row);
  });
  node.append(body);
  return node;
};
"""

_INDEX_BODY = """
<h2>Смены</h2>
<p class="muted">Очередь разбора, покрытие смены и калибровка. Локальный пилот без авторизации.</p>
<div class="card"><div class="row"><button id="reload">Обновить</button><span id="status" class="muted"></span></div></div>
<div class="card"><h3>Доступные смены</h3><div id="shifts"></div></div>
"""

_INDEX_JS = r"""
const statusBox = document.getElementById('status');
function setStatus(text, isError) { statusBox.textContent = text; statusBox.className = isError ? 'error' : 'muted'; }
async function load() {
  setStatus('Загрузка…', false);
  try {
    const data = await api('/api/shifts');
    const box = document.getElementById('shifts');
    clear(box);
    const shifts = data.shifts || [];
    if (!shifts.length) { box.append(el('p', 'Нет сохранённых смен', 'muted')); setStatus('', false); return; }
    box.append(table(['Смена', 'Протокол', 'Статус', 'Открыто', 'Покрытие', 'Действие'], shifts.map(function (item) {
      const coverage = item.coverage ? (item.coverage.covered_passes + ' / ' + item.coverage.planned_passes + ' проходов') : '—';
      return [item.shift_id,
        item.protocol_version ? ('v' + item.protocol_version) : '—',
        item.protocol_status || '—',
        item.open,
        coverage,
        link('/dashboard/' + encodeURIComponent(item.shift_id), 'Открыть')];
    })));
    setStatus('Смен: ' + shifts.length, false);
  } catch (err) { setStatus(err.message, true); }
}
document.getElementById('reload').addEventListener('click', load);
load();
"""

_SHIFT_BODY = """
<h2 id="title">Смена</h2>
<div class="card"><div class="row">
  <label>Автор <input id="author" value="operator"></label>
  <label>Причина <select id="reason"></select></label>
  <label>Комментарий <input id="comment" size="30"></label>
  <button id="closeShift">Закрыть смену</button>
  <button id="reload">Обновить</button>
  <span id="status" class="muted"></span>
</div><p class="muted">Подтверждение и отклонение пишутся с причиной и автором; закрытие фиксирует наблюдения смены.</p></div>
<div class="grid">
  <div class="card"><h3>Очередь событий</h3><div id="counts" class="muted"></div><div id="events"></div></div>
  <div class="card"><h3>Покрытие смены</h3><div id="coverage"></div><h3>Версии протокола</h3><div id="versions"></div></div>
</div>
<div class="card"><h3>Карта</h3><div class="row"><button id="mapToggle">Показать карту</button><span class="muted">отдельный слой, не блокирует список</span></div><div id="mapPanel" hidden></div></div>
"""

_SHIFT_JS = r"""
const REASONS = __REASONS__;
const shift = decodeURIComponent(location.pathname.replace(/^\/dashboard\//, ''));
const statusBox = document.getElementById('status');
const authorInput = document.getElementById('author');
const reasonSelect = document.getElementById('reason');
const commentInput = document.getElementById('comment');
REASONS.forEach(function (code) { const option = el('option', code); option.value = code; reasonSelect.append(option); });
let current = null;
function setStatus(text, isError) { statusBox.textContent = text; statusBox.className = isError ? 'error' : 'ok'; }
function shiftApi(suffix) { return '/api/shifts/' + encodeURIComponent(shift) + '/' + suffix; }
function coverageCard(cov) {
  const box = document.getElementById('coverage');
  clear(box);
  if (!cov) { box.append(el('p', 'Покрытие не рассчитано: нет анализа compare_plan', 'muted')); return; }
  box.append(table(['Показатель', 'Значение'], [
    ['Запланировано проходов', cov.planned_passes],
    ['Покрыто проходов', cov.covered_passes],
    ['Пропущено проходов', cov.missing_passes],
    ['Лишних проездов', cov.extra_passages],
    ['План, км', fmt(cov.planned_km, 3)],
    ['Покрыто, км', fmt(cov.covered_km, 3)],
    ['Пропущено, км', fmt(cov.missing_km, 3)],
    ['Лишние, км', fmt(cov.extra_km, 3)],
    ['Надёжность', cov.reliable ? 'полные данные' : 'неполные данные (missing не фабрикуется)']
  ]));
  const missing = cov.missing_task_ids || [];
  if (missing.length) { box.append(el('p', 'Пропущенные задачи: ' + missing.join(', '), 'muted')); }
}
function versionsCard(versions) {
  const box = document.getElementById('versions');
  clear(box);
  box.append(table(['Версия', 'Статус', 'Создан', 'Закрыт'], (versions || []).map(function (item) {
    return ['v' + item.version, item.status, item.created_at, item.closed_at];
  })));
}
function reviewButton(eventId, nextStatus, label) {
  const button = el('button', label);
  button.addEventListener('click', async function () {
    button.disabled = true;
    try {
      await patch(shiftApi('review'), {
        event_id: eventId,
        protocol_version: current.protocol_version,
        status: nextStatus,
        reason: reasonSelect.value,
        comment: commentInput.value,
        author: authorInput.value
      });
      setStatus('Решение сохранено: ' + eventId, false);
      await load();
    } catch (err) { setStatus(err.message, true); button.disabled = false; }
  });
  return button;
}
function eventsCard(events) {
  const box = document.getElementById('events');
  clear(box);
  if (!events.length) { box.append(el('p', 'Событий нет', 'muted')); return; }
  box.append(table(['Событие', 'Тип', 'Машина', 'Уверенность', 'Решение', 'Автор', 'Действия'], events.map(function (item) {
    const review = item.review || {};
    const actions = el('div');
    actions.append(reviewButton(item.event_id, 'confirmed', 'Подтвердить'));
    actions.append(reviewButton(item.event_id, 'rejected', 'Отклонить'));
    return [item.event_id, item.type, item.vehicle_id, fmt(item.confidence, 2), review.status || 'open', review.author || '—', actions];
  })));
}
async function load() {
  setStatus('Загрузка…', false);
  try {
    const data = await api(shiftApi('queue'));
    current = data;
    document.getElementById('title').textContent = 'Смена ' + data.shift_id;
    const counts = data.review_counts || {};
    document.getElementById('counts').textContent = 'Открыто: ' + (counts.open || 0) + ' · подтверждено: ' + (counts.confirmed || 0) + ' · отклонено: ' + (counts.rejected || 0);
    document.getElementById('closeShift').disabled = data.protocol_status === 'closed';
    eventsCard(data.events || []);
    coverageCard(data.coverage);
    versionsCard(data.versions || []);
    setStatus('Протокол v' + data.protocol_version + ' · ' + data.protocol_status, false);
  } catch (err) { setStatus(err.message, true); }
}
async function drawMap() {
  const panel = document.getElementById('mapPanel');
  const toggle = document.getElementById('mapToggle');
  if (!panel.hidden) { panel.hidden = true; toggle.textContent = 'Показать карту'; return; }
  panel.hidden = false;
  toggle.textContent = 'Скрыть карту';
  clear(panel);
  panel.append(el('p', 'Загрузка карты…', 'muted'));
  try {
    const data = await api(shiftApi('map'));
    clear(panel);
    if (!data.available) { panel.append(el('p', data.reason || 'Нет координат в снимке смены', 'muted')); return; }
    const nodes = data.nodes || [];
    const edges = data.edges || [];
    const work = new Set(data.work_edge_ids || []);
    const lons = nodes.map(function (node) { return Number(node.lon); });
    const lats = nodes.map(function (node) { return Number(node.lat); });
    const minLon = Math.min.apply(null, lons), maxLon = Math.max.apply(null, lons);
    const minLat = Math.min.apply(null, lats), maxLat = Math.max.apply(null, lats);
    const spanLon = (maxLon - minLon) || 0.000001, spanLat = (maxLat - minLat) || 0.000001;
    const byId = {};
    nodes.forEach(function (node) { byId[String(node.id)] = node; });
    function x(lon) { return 20 + (Number(lon) - minLon) / spanLon * 560; }
    function y(lat) { return 20 + (maxLat - Number(lat)) / spanLat * 340; }
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 600 380');
    svg.setAttribute('class', 'map');
    edges.forEach(function (edge) {
      const from = byId[String(edge.from_node)], to = byId[String(edge.to_node)];
      if (!from || !to) { return; }
      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      line.setAttribute('x1', String(x(from.lon)));
      line.setAttribute('y1', String(y(from.lat)));
      line.setAttribute('x2', String(x(to.lon)));
      line.setAttribute('y2', String(y(to.lat)));
      if (work.has(edge.id)) { line.setAttribute('class', 'work'); }
      const title = document.createElementNS('http://www.w3.org/2000/svg', 'title');
      title.textContent = String(edge.id);
      line.append(title);
      svg.append(line);
    });
    panel.append(svg);
    panel.append(el('p', 'Рёбер: ' + edges.length + ', в работе: ' + work.size, 'muted'));
  } catch (err) { clear(panel); panel.append(el('p', err.message, 'error')); }
}
document.getElementById('closeShift').addEventListener('click', async function () {
  try {
    await post(shiftApi('close'), { author: authorInput.value });
    setStatus('Смена закрыта', false);
    await load();
  } catch (err) { setStatus(err.message, true); }
});
document.getElementById('mapToggle').addEventListener('click', drawMap);
document.getElementById('reload').addEventListener('click', load);
load();
"""

_CALIBRATION_BODY = """
<h2>Калибровка</h2>
<div class="card"><div class="row">
  <label>Автор <input id="author" value="lead"></label>
  <label>Комментарий <input id="comment" size="30"></label>
  <label>min_support <input id="minSupport" type="number" value="1" min="1" style="width:80px"></label>
  <label>min_shifts <input id="minShifts" type="number" value="1" min="1" style="width:80px"></label>
  <label>policy_min_shifts <input id="policyMinShifts" type="number" value="2" min="1" style="width:80px"></label>
  <button id="build">Собрать кандидата</button>
  <button id="rollback">rollback</button>
  <button id="reload">Обновить</button>
  <span id="status" class="muted"></span>
</div><p id="active" class="muted"></p></div>
<div class="card"><h3>Профили</h3><div id="profiles"></div></div>
<div class="grid">
  <div class="card"><h3 id="candidateTitle">Кандидат</h3><h4>Группы</h4><div id="groups"></div><h4>Метрики до/после</h4><div id="metrics"></div></div>
  <div class="card"><h3>История решений</h3><div id="decisions"></div></div>
</div>
"""

_CALIBRATION_JS = r"""
const statusBox = document.getElementById('status');
const authorInput = document.getElementById('author');
const commentInput = document.getElementById('comment');
function setStatus(text, isError) { statusBox.textContent = text; statusBox.className = isError ? 'error' : 'ok'; }
function groupsCard(profile) {
  const box = document.getElementById('groups');
  clear(box);
  const groups = profile.groups || {};
  const keys = Object.keys(groups);
  if (!keys.length) { box.append(el('p', 'Групп нет (политика без таймингов)', 'muted')); return; }
  box.append(table(['Группа', 'Множитель', 'Наблюдений', 'Смен', 'Приоритет 1'], keys.map(function (key) {
    const item = groups[key] || {};
    return [key, fmt(item.multiplier, 3), item.support, item.shifts, item.priority_support];
  })));
  const insufficient = profile.insufficient_groups || [];
  if (insufficient.length) {
    box.append(el('p', 'Недостаточно данных: ' + insufficient.map(function (row) {
      return row.group + ' (' + row.support + ' наблюдений / ' + row.shifts + ' смен)';
    }).join(', '), 'muted'));
  }
}
function metricsCard(profile) {
  const box = document.getElementById('metrics');
  clear(box);
  const metrics = profile.metrics || {};
  const base = metrics.baseline || {}, calibrated = metrics.calibrated || {};
  box.append(table(['Метрика', 'До', 'После'], [
    ['Наблюдений', base.n, calibrated.n],
    ['Медиана ошибки, с', fmt(base.median_abs_error_s, 1), fmt(calibrated.median_abs_error_s, 1)],
    ['p90 ошибки, с', fmt(base.p90_abs_error_s, 1), fmt(calibrated.p90_abs_error_s, 1)]
  ]));
  const priority = metrics.priority_1 || {};
  const priorityBefore = priority.baseline || {}, priorityAfter = priority.calibrated || {};
  box.append(table(['Приоритет 1', 'До', 'После'], [
    ['Медиана ошибки, с', fmt(priorityBefore.median_abs_error_s, 1), fmt(priorityAfter.median_abs_error_s, 1)],
    ['p90 ошибки, с', fmt(priorityBefore.p90_abs_error_s, 1), fmt(priorityAfter.p90_abs_error_s, 1)]
  ]));
  box.append(el('p', 'sufficient: ' + (metrics.sufficient ? 'да' : 'нет') + ' · наблюдений: ' + fmt(metrics.total_observations, 0) + ' · eligible: ' + fmt(metrics.eligible_observations, 0), 'muted'));
}
function actionButton(path, label, enabled) {
  const button = el('button', label);
  button.disabled = !enabled;
  button.addEventListener('click', async function () {
    button.disabled = true;
    try {
      await post(path, { author: authorInput.value, comment: commentInput.value });
      setStatus(label + ': готово', false);
      await load();
    } catch (err) { setStatus(err.message, true); button.disabled = false; }
  });
  return button;
}
function profilesCard(profiles) {
  const box = document.getElementById('profiles');
  clear(box);
  if (!profiles.length) { box.append(el('p', 'Профилей нет: соберите кандидата', 'muted')); return; }
  box.append(table(['Версия', 'Статус', 'sufficient', 'Создан', 'Автор', 'Одобрен', 'Действия'], profiles.map(function (profile) {
    const actions = el('div');
    const base = '/api/calibration/' + encodeURIComponent(profile.version);
    actions.append(actionButton(base + '/approve', 'approve', profile.status === 'candidate' && profile.sufficient));
    actions.append(actionButton(base + '/reject', 'reject', profile.status === 'candidate'));
    if (profile.edge_policy) {
      actions.append(link('/policy?version=' + encodeURIComponent(profile.version), 'политика'));
    }
    return [profile.version, profile.status, profile.sufficient ? 'да' : 'нет', profile.created_at, profile.created_by, profile.approved_by, actions];
  })));
}
function decisionsCard(decisions) {
  const box = document.getElementById('decisions');
  clear(box);
  if (!decisions.length) { box.append(el('p', 'Решений ещё нет', 'muted')); return; }
  box.append(table(['Когда', 'Действие', 'Профиль', 'Автор', 'Комментарий'], decisions.map(function (item) {
    return [item.created_at, item.action, item.profile_version, item.author, item.comment];
  })));
}
async function load() {
  setStatus('Загрузка…', false);
  try {
    const data = await api('/api/calibration');
    const profiles = data.profiles || [];
    const active = data.active;
    document.getElementById('active').textContent = active ? ('Активный профиль: ' + active.version) : 'Активного профиля нет';
    profilesCard(profiles);
    decisionsCard(data.decisions || []);
    const candidates = profiles.filter(function (item) { return item.status === 'candidate'; });
    const focus = candidates.length ? candidates[0] : profiles[0];
    if (focus) {
      document.getElementById('candidateTitle').textContent = 'Кандидат ' + focus.version + ' · ' + focus.status;
      groupsCard(focus);
      metricsCard(focus);
    }
    setStatus('Профилей: ' + profiles.length + ' · закрытых смен: ' + (data.closed_shifts || []).length, false);
  } catch (err) { setStatus(err.message, true); }
}
document.getElementById('build').addEventListener('click', async function () {
  const button = document.getElementById('build');
  button.disabled = true;
  try {
    const profile = await post('/api/calibration/candidate', {
      min_support: Number(document.getElementById('minSupport').value || 1),
      min_shifts: Number(document.getElementById('minShifts').value || 1),
      policy_min_shifts: Number(document.getElementById('policyMinShifts').value || 2),
      author: authorInput.value
    });
    setStatus('Кандидат собран: ' + profile.version, false);
    await load();
  } catch (err) { setStatus(err.message, true); } finally { button.disabled = false; }
});
document.getElementById('rollback').addEventListener('click', async function () {
  try {
    const profile = await post('/api/calibration/rollback', { author: authorInput.value, comment: commentInput.value });
    setStatus('Rollback: активен ' + profile.version, false);
    await load();
  } catch (err) { setStatus(err.message, true); }
});
document.getElementById('reload').addEventListener('click', load);
load();
"""

_POLICY_BODY = """
<h2 id="detailTitle">Политика рёбер</h2>
<div class="card"><div class="row">
  <label>Автор <input id="author" value="lead"></label>
  <label>Комментарий <input id="comment" size="30"></label>
  <label>Профиль <select id="version"></select></label>
  <button id="reload">Обновить</button>
  <button id="rollback">rollback</button>
  <span id="status" class="muted"></span>
</div><p id="activePolicy" class="muted"></p><p id="policyMeta" class="muted"></p></div>
<div class="card"><h3>Рёбра: веса, skip, evidence</h3><div id="edges"></div></div>
<div class="grid">
  <div class="card"><h3>Evidence по сменам</h3><div id="evidence"></div></div>
  <div class="card"><h3>Почему маршрут изменился</h3><div id="explanation"></div><h4>Действия</h4><div id="actions" class="row"></div></div>
</div>
<div class="card"><h3>План до/после</h3><div id="plan"></div></div>
<div class="card"><h3>История решений</h3><div id="decisions"></div></div>
"""

_POLICY_JS = r"""
const statusBox = document.getElementById('status');
const authorInput = document.getElementById('author');
const commentInput = document.getElementById('comment');
const select = document.getElementById('version');
const wanted = new URLSearchParams(location.search).get('version');
function setStatus(text, isError) { statusBox.textContent = text; statusBox.className = isError ? 'error' : 'ok'; }
function edgeTable(rows) {
  return table(['Ребро', 'travel', 'priority', 'skip', 'События m/e/d', 'Смены m/e/d', 'В маршрутах'], rows.map(function (row) {
    const ev = row.evidence || {};
    return [row.edge_id,
      fmt(row.travel_multiplier, 3),
      fmt(row.priority_multiplier, 3),
      row.skip_service ? 'да' : 'нет',
      (ev.missing || 0) + ' / ' + (ev.extra || 0) + ' / ' + (ev.deviation || 0),
      (ev.missing_shifts || 0) + ' / ' + (ev.extra_shifts || 0) + ' / ' + (ev.deviation_shifts || 0),
      fmt(row.route_uses_before, 0) + ' → ' + fmt(row.route_uses_after, 0)];
  }));
}
function evidenceTable(rows) {
  const lines = [];
  rows.forEach(function (row) {
    (row.by_shift || []).forEach(function (item) {
      lines.push([row.edge_id, item.shift_id, item.kind, item.count]);
    });
  });
  if (!lines.length) { return el('p', 'Подтверждённых событий по рёбрам нет', 'muted'); }
  return table(['Ребро', 'Смена', 'Событие', 'Подтверждено'], lines);
}
function planCard(plan) {
  const box = document.getElementById('plan');
  clear(box);
  if (!plan || !plan.available) {
    box.append(el('p', (plan && plan.error) || 'План недоступен', 'error'));
    return;
  }
  const diff = plan.diff || {};
  const rows = Object.keys(diff.total || {}).map(function (key) {
    const item = diff.total[key] || {};
    return [key, fmt(item.before, 2), fmt(item.after, 2), fmt(item.delta, 2)];
  });
  if (rows.length) { box.append(table(['Метрика плана', 'До', 'После', 'Δ'], rows)); }
  else { box.append(el('p', 'Метрики плана не изменились', 'muted')); }
  const plowRows = [];
  Object.keys(diff.plows || {}).forEach(function (plow) {
    Object.keys(diff.plows[plow] || {}).forEach(function (key) {
      const item = diff.plows[plow][key] || {};
      plowRows.push([plow, key, fmt(item.before, 2), fmt(item.after, 2), fmt(item.delta, 2)]);
    });
  });
  if (plowRows.length) {
    box.append(el('h4', 'Метрики плугов'));
    box.append(table(['Плуг', 'Метрика', 'До', 'После', 'Δ'], plowRows));
  }
  const skipped = diff.skipped_edges || {};
  box.append(el('p', 'Уборка отключена: ' + ((skipped.added || []).join(', ') || '—') + ' · возвращена: ' + ((skipped.removed || []).join(', ') || '—'), 'muted'));
  const changed = diff.routes_changed || [];
  if (!changed.length) { box.append(el('p', 'Маршруты не изменились', 'muted')); return; }
  box.append(el('h4', 'Изменения маршрутов'));
  box.append(table(['Плуг', 'До (рёбер)', 'После (рёбер)', 'Первое расхождение', 'Маршрут до', 'Маршрут после'], changed.map(function (item) {
    return [item.vehicle_id, item.uses_before, item.uses_after, item.first_difference,
      (item.before || []).join(' → '), (item.after || []).join(' → ')];
  })));
}
function actionButton(path, label, enabled) {
  const button = el('button', label);
  button.disabled = !enabled;
  button.addEventListener('click', async function () {
    button.disabled = true;
    try {
      await post(path, { author: authorInput.value, comment: commentInput.value });
      setStatus(label + ': готово', false);
      await loadList();
    } catch (err) { setStatus(err.message, true); button.disabled = false; }
  });
  return button;
}
function renderDetail(data) {
  document.getElementById('detailTitle').textContent = 'Профиль ' + data.version + ' · политика ' + (data.policy_version || '—') + ' · ' + data.status;
  document.getElementById('policyMeta').textContent = 'Автор: ' + (data.created_by || '—') + ' · смены: ' + ((data.based_on || []).join(', ') || '—') + ' · sufficient: ' + (data.sufficient ? 'да' : 'нет');
  const edgesBox = document.getElementById('edges');
  clear(edgesBox);
  if (!data.edges.length) { edgesBox.append(el('p', 'Политика не меняет рёбра', 'muted')); }
  else { edgesBox.append(edgeTable(data.edges)); }
  const evidenceBox = document.getElementById('evidence');
  clear(evidenceBox);
  evidenceBox.append(evidenceTable(data.edges));
  const explanationBox = document.getElementById('explanation');
  clear(explanationBox);
  const list = el('ul');
  (data.explanation || []).forEach(function (line) { list.append(el('li', line)); });
  if (!list.firstChild) { list.append(el('li', 'Политика без изменений', 'muted')); }
  explanationBox.append(list);
  planCard(data.plan);
  const actions = document.getElementById('actions');
  clear(actions);
  actions.append(actionButton('/api/policy/' + encodeURIComponent(data.version) + '/approve', 'approve', data.status === 'candidate'));
  actions.append(actionButton('/api/policy/' + encodeURIComponent(data.version) + '/reject', 'reject', data.status === 'candidate'));
  const decisionsBox = document.getElementById('decisions');
  clear(decisionsBox);
  if ((data.decisions || []).length) {
    decisionsBox.append(table(['Когда', 'Действие', 'Автор', 'Комментарий'], data.decisions.map(function (item) {
      return [item.created_at, item.action, item.author, item.comment];
    })));
  } else {
    decisionsBox.append(el('p', 'Решений по профилю нет', 'muted'));
  }
}
async function loadList() {
  try {
    const data = await api('/api/policy');
    const candidates = data.candidates || [];
    clear(select);
    candidates.forEach(function (item) {
      const option = el('option', item.version + ' (' + item.status + ')');
      option.value = item.version;
      select.append(option);
    });
    document.getElementById('activePolicy').textContent = data.active
      ? ('Активная политика: ' + data.active.policy_version + ' (профиль ' + data.active.version + ')')
      : 'Активной политики нет';
    if (!candidates.length) {
      document.getElementById('detailTitle').textContent = 'Кандидатов с политикой рёбер нет';
      setStatus('Соберите кандидата на экране калибровки', false);
      return;
    }
    const version = (wanted && candidates.some(function (item) { return item.version === wanted; })) ? wanted : candidates[0].version;
    select.value = version;
    await loadDetail(version);
  } catch (err) { setStatus(err.message, true); }
}
async function loadDetail(version) {
  try {
    renderDetail(await api('/api/policy/' + encodeURIComponent(version)));
    setStatus('Политика загружена: ' + version, false);
  } catch (err) { setStatus(err.message, true); }
}
select.addEventListener('change', function () { loadDetail(select.value); });
document.getElementById('reload').addEventListener('click', loadList);
document.getElementById('rollback').addEventListener('click', async function () {
  try {
    const profile = await post('/api/policy/rollback', { author: authorInput.value, comment: commentInput.value });
    setStatus('Rollback: активен ' + profile.version, false);
    await loadList();
  } catch (err) { setStatus(err.message, true); }
});
loadList();
"""


def _page(title, body, script):
    """Собрать статическую страницу; пользовательские данные сюда не попадают."""
    return (
        '<!doctype html>\n<html lang="ru">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title}</title>\n<style>{_STYLE}</style>\n</head>\n<body>\n"
        "<header><h1>Снегоплан · оператор</h1><nav>"
        '<a href="/">Смены</a>'
        '<a href="/calibration">Калибровка</a>'
        '<a href="/policy">Политика рёбер</a>'
        "</nav></header>\n"
        f"<main>\n{body}\n</main>\n"
        f"<script>\n{_COMMON_JS}\n{script}\n</script>\n"
        "</body>\n</html>\n"
    )


INDEX_PAGE = _page("Смены", _INDEX_BODY, _INDEX_JS)
SHIFT_PAGE = _page(
    "Смена",
    _SHIFT_BODY,
    _SHIFT_JS.replace("__REASONS__", json.dumps(list(REASONS), ensure_ascii=False)),
)
CALIBRATION_PAGE = _page("Калибровка", _CALIBRATION_BODY, _CALIBRATION_JS)
POLICY_PAGE = _page("Политика рёбер", _POLICY_BODY, _POLICY_JS)


# --------------------------------------------------------------- утилиты
def _within_roots(path, roots):
    target = os.path.normcase(os.path.abspath(path))
    for root in roots or []:
        root = os.path.normcase(os.path.abspath(root))
        try:
            if os.path.commonpath([target, root]) == root:
                return True
        except ValueError:  # разные диски на Windows
            continue
    return False


def _review_event(store, shift_id, payload):
    event_id = payload.get("event_id")
    if not event_id:
        raise ValueError("нужен event_id")
    history = store.history(shift_id)
    if not history:
        raise FileNotFoundError(f"нет смены {shift_id!r}")
    latest = history[0]
    if latest.get("status") == "closed":
        raise ConflictError(f"протокол смены {shift_id!r} закрыт: решения не меняются")
    try:
        version = int(payload.get("protocol_version"))
    except (TypeError, ValueError):
        raise ValueError("нужен protocol_version (целое число)") from None
    if version != latest["version"]:
        raise ConflictError(
            f"устаревшая версия протокола: у смены v{latest['version']}, прислано v{version}"
        )
    if event_id not in {event.get("event_id") for event in latest.get("events", [])}:
        raise FileNotFoundError(f"событие {event_id!r} не найдено в смене {shift_id!r}")
    status = payload.get("status")
    if status not in ("confirmed", "rejected", "open"):
        raise ValueError("status должен быть confirmed, rejected или open")
    reason = payload.get("reason") or "unknown"
    if reason not in REASONS:
        raise ValueError("неизвестный код причины")
    return store.review(
        event_id,
        protocol_version=version,
        status=status,
        reason=reason,
        author=payload.get("author") or "operator",
        comment=payload.get("comment"),
        source=payload.get("source") or "operator",
    )


def _close_shift(store, shift_id, payload):
    history = store.history(shift_id)
    if not history:
        raise FileNotFoundError(f"нет смены {shift_id!r}")
    if all(protocol.get("status") == "closed" for protocol in history):
        raise ConflictError(f"смена {shift_id!r} уже закрыта")
    try:
        return workflow.close_shift(store, shift_id, author=payload.get("author") or "operator")
    except workflow.WorkflowError as exc:
        raise ConflictError(str(exc)) from None


def _map_payload(store, shift_id):
    history = store.history(shift_id)
    if not history:
        raise FileNotFoundError(f"нет смены {shift_id!r}")
    snapshot = history[0].get("snapshot") or {}
    graph = snapshot.get("graph") or {}
    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []
    versions = snapshot.get("versions") or []
    steps = (versions[-1].get("steps") or []) if versions else []
    work_edges = sorted(
        {
            edge_id
            for step in steps
            if step.get("type") == "work"
            for edge_id in step.get("edge_ids") or []
        }
    )
    available = bool(nodes) and all(
        node.get("lon") is not None and node.get("lat") is not None for node in nodes
    )
    return {
        "shift_id": shift_id,
        "available": available,
        "reason": None if available else "В снимке смены нет координат узлов",
        "nodes": nodes,
        "edges": edges,
        "work_edge_ids": work_edges,
        "plan_version_id": versions[-1].get("plan_version_id") if versions else None,
    }


# --------------------------------------------------------------- HTTP
class AnalyticsHandler(BaseHTTPRequestHandler):
    store = None
    analyses = {}
    lock = threading.RLock()
    input_path = DEFAULT_INPUT
    input_roots = [REPO_ROOT]
    server_version = "ShiftplanAnalytics/1.0"
    MAX_BODY = 1024 * 1024  # 1 MiB: дашборду хватает с запасом

    # -- инфраструктура ---------------------------------------------------
    def log_message(self, fmt, *args):  # тихий локальный пилот
        return

    def _send(self, status, payload, content_type="application/json; charset=utf-8"):
        if isinstance(payload, bytes):
            body = payload
        elif isinstance(payload, str):
            body = payload.encode("utf-8")
        else:
            body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if content_type.startswith("text/html"):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; "
                "style-src 'unsafe-inline'; connect-src 'self'; "
                "img-src 'self' data:",
            )
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionError, TimeoutError):
            # Клиент закрыл вкладку посреди ответа: отвечать некому.
            return

    def _body(self):
        """Тело запроса как JSON-объект.

        Читается ДО захвата ``self.lock`` (см. do_POST): раньше медленный
        клиент с большим ``Content-Length`` держал общий RLock и вешал весь
        дашборд. Заодно ограничен размер и запрещены тела без Content-Length
        (chunked раньше молча превращался в ``{}`` и действие выполнялось).
        """
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ValueError("нужен Content-Length (chunked-тела не поддерживаются)")
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise ValueError("неверный Content-Length") from None
        if length < 0:
            raise ValueError("неверный Content-Length")
        if length > self.MAX_BODY:
            raise ValueError(f"тело больше {self.MAX_BODY // 1024} KiB")
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("тело запроса должно быть JSON-объектом")
        return data

    def _discard_body(self):
        """Дочитать тело запроса, чтобы при закрытии сокета не ушёл RST."""
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else 0
        except (TypeError, ValueError):
            return
        if length <= 0:
            return
        with contextlib.suppress(OSError):
            self.rfile.read(min(length, self.MAX_BODY))

    def _check_write_origin(self):
        """Отклонить запись с чужого Origin (кросс-доменная форма без preflight)."""
        origin = self.headers.get("Origin")
        if origin is None:
            return
        host = (urlparse(origin).hostname or "").lower()
        if host not in ("127.0.0.1", "localhost", "::1"):
            self._discard_body()
            raise PermissionError("запись с чужого Origin запрещена")

    def _query(self):
        return parse_qs(urlparse(self.path).query)

    def _plan_input(self):
        requested = (self._query().get("input") or [None])[0]
        if not requested:
            return self.input_path
        candidate = os.path.abspath(requested)
        if not _within_roots(candidate, self.input_roots):
            raise ValueError("путь input вне разрешённых каталогов")
        if not os.path.isfile(candidate):
            raise FileNotFoundError(f"входной файл не найден: {candidate}")
        return candidate

    # -- маршрутизация ----------------------------------------------------
    def do_GET(self):
        try:
            with self.lock:
                self._get()
        except ConflictError as exc:
            self._send(409, {"error": str(exc)})
        except workflow.WorkflowError as exc:
            self._send(400, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send(404, {"error": str(exc)})
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
        except (ConnectionError, TimeoutError):
            return
        except Exception as exc:  # noqa: BLE001 - отдаём текст, не роняем сервер
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_POST(self):
        try:
            self._check_write_origin()
            payload = self._body()  # до лока: медленное тело не держит дашборд
            with self.lock:
                self._post(payload)
        except PermissionError as exc:
            self._send(403, {"error": str(exc)})
        except ConflictError as exc:
            self._send(409, {"error": str(exc)})
        except workflow.WorkflowError as exc:
            self._send(400, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send(404, {"error": str(exc)})
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
        except (ConnectionError, TimeoutError):
            return
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_PATCH(self):
        try:
            self._check_write_origin()
            payload = self._body()  # до лока
            with self.lock:
                self._patch(payload)
        except PermissionError as exc:
            self._send(403, {"error": str(exc)})
        except ConflictError as exc:
            self._send(409, {"error": str(exc)})
        except workflow.WorkflowError as exc:
            self._send(400, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send(404, {"error": str(exc)})
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
        except (ConnectionError, TimeoutError):
            return
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_PUT(self):
        # Раньше PUT был алиасом PATCH: состояние менялось методом, для
        # которого это не объявлено.
        self._discard_body()
        self._send(405, {"error": "метод не поддерживается", "allow": "GET, POST, PATCH"})

    def do_DELETE(self):
        self._discard_body()
        self._send(405, {"error": "метод не поддерживается", "allow": "GET, POST, PATCH"})

    def do_HEAD(self):
        self._discard_body()
        self._send(405, {"error": "метод не поддерживается", "allow": "GET, POST, PATCH"})

    # -- GET ---------------------------------------------------------------
    def _get(self):
        path = unquote(urlparse(self.path).path)
        if path in ("/", "/index.html", "/dashboard", "/dashboard/"):
            return self._send(200, INDEX_PAGE, "text/html; charset=utf-8")
        if path.startswith("/dashboard/"):
            return self._send(200, SHIFT_PAGE, "text/html; charset=utf-8")
        if path in ("/calibration", "/calibration/"):
            return self._send(200, CALIBRATION_PAGE, "text/html; charset=utf-8")
        if path in ("/policy", "/policy/"):
            return self._send(200, POLICY_PAGE, "text/html; charset=utf-8")

        if path == "/api/meta":
            return self._send(200, {"reasons": list(REASONS), "input": self.input_path})
        if path == "/api/shifts":
            return self._send(
                200,
                {
                    "shifts": [
                        _shift_summary(self.store, shift_id) for shift_id in _shift_ids(self.store)
                    ]
                },
            )
        if path == "/api/calibration":
            return self._send(200, _calibration_payload(self.store))
        if path == "/api/policy":
            active = self.store.active_profile()
            active_policy = (active or {}).get("edge_policy")
            candidates = [
                profile
                for profile in self.store.list_profiles()
                if isinstance(profile.get("edge_policy"), dict)
            ]
            return self._send(
                200,
                {
                    "active": (
                        {
                            "version": active["version"],
                            "policy_version": active_policy.get("version"),
                        }
                        if active and isinstance(active_policy, dict)
                        else None
                    ),
                    "candidates": [_profile_card(profile) for profile in candidates],
                    "signals": collect_signals(self.store),
                    "input": self.input_path,
                },
            )
        if path.startswith("/api/policy/"):
            version = path[len("/api/policy/") :].strip("/")
            profile = self.store.get_profile(version)
            if profile is None:
                raise FileNotFoundError(f"профиль не найден: {version}")
            if not isinstance(profile.get("edge_policy"), dict):
                raise ValueError(f"в профиле {version} нет edge policy")
            return self._send(
                200, _policy_detail(self.store, profile, input_path=self._plan_input())
            )
        if path.startswith("/api/shifts/"):
            return self._api_shift_get(path)

        # --- совместимость с прежним dashboard-пилотом ---------------------
        if path == "/shifts":
            return self._send(200, {"shifts": self.store.analysis_shifts()})
        if path.startswith("/shifts/") and path.endswith("/analysis"):
            shift = path[len("/shifts/") : -len("/analysis")].rstrip("/")
            analysis = self.store.get_analysis(shift) or self.analyses.get(
                shift, {"shift_id": shift, "summary": {}, "events": []}
            )
            versions = self.store.history(shift)
            if versions:
                analysis = dict(analysis)
                analysis["protocol"] = versions[0]
            return self._send(200, analysis)
        if path.startswith("/shifts/") and path.endswith("/protocols"):
            shift = path[len("/shifts/") : -len("/protocols")].rstrip("/")
            return self._send(200, {"shift_id": shift, "versions": self.store.history(shift)})
        if path.startswith("/shifts/") and "/protocols/" in path:
            head, tail = path.split("/protocols/", 1)
            shift = head[len("/shifts/") :]
            ext = ".csv" if tail.endswith(".csv") else ".json"
            try:
                version = int(tail[: -len(ext)])
            except ValueError:
                version = -1
            protocol = self.store.get_version(shift, version)
            if not protocol:
                return self._send(404, {"error": "not found"})
            if ext == ".csv":
                return self._send(
                    200,
                    self.store.export_events_csv(protocol["protocol_id"]),
                    "text/csv; charset=utf-8",
                )
            return self._send(200, protocol)
        if path.startswith("/protocols/") and path.endswith(".json"):
            protocol = self.store.get(path.split("/")[-1][:-5])
            return self._send(200 if protocol else 404, protocol or {"error": "not found"})
        if path.startswith("/protocols/") and path.endswith(".csv"):
            csv_text = self.store.export_events_csv(path.split("/")[-1][:-4])
            return self._send(200, csv_text, "text/csv; charset=utf-8")
        return self._send(404, {"error": "not found"})

    def _api_shift_get(self, path):
        rest = path[len("/api/shifts/") :]
        if rest.endswith("/queue"):
            shift = rest[: -len("/queue")].rstrip("/")
            queue = workflow.review_queue(self.store, shift)
            latest = self.store.history(shift)[0]
            analysis = self.store.get_analysis(shift) or {}
            queue["events"] = latest.get("events", [])
            queue["summary"] = latest.get("summary", {})
            queue["coverage"] = analysis.get("coverage")
            return self._send(200, queue)
        if rest.endswith("/coverage"):
            shift = rest[: -len("/coverage")].rstrip("/")
            analysis = self.store.get_analysis(shift) or {}
            return self._send(200, {"shift_id": shift, "coverage": analysis.get("coverage")})
        if rest.endswith("/map"):
            shift = rest[: -len("/map")].rstrip("/")
            return self._send(200, _map_payload(self.store, shift))
        return self._send(404, {"error": "not found"})

    # -- POST --------------------------------------------------------------
    def _post(self, payload=None):
        path = unquote(urlparse(self.path).path)
        if payload is None:
            payload = self._body()

        if path.startswith("/api/shifts/"):
            rest = path[len("/api/shifts/") :]
            if rest.endswith("/review"):
                shift = rest[: -len("/review")].rstrip("/")
                return self._send(200, _review_event(self.store, shift, payload))
            if rest.endswith("/close"):
                shift = rest[: -len("/close")].rstrip("/")
                return self._send(200, _close_shift(self.store, shift, payload))
            return self._send(404, {"error": "not found"})

        if path == "/api/calibration/candidate":
            shift_ids = payload.get("shift_ids") or None
            profile = workflow.build_candidate(
                self.store,
                shift_ids=shift_ids,
                min_support=int(payload.get("min_support", 30)),
                min_shifts=int(payload.get("min_shifts", 3)),
                validation_shift_ids=payload.get("holdout") or None,
                author=payload.get("author") or "analyst",
                policy_min_shifts=int(payload.get("policy_min_shifts", 2)),
            )
            return self._send(201, _profile_card(profile))

        if path == "/api/calibration/rollback":
            target = self.store.rollback_profile(
                author=payload.get("author") or "lead",
                comment=payload.get("comment"),
                to_version=payload.get("to") or payload.get("version"),
            )
            return self._send(200, _profile_card(target))

        if path.startswith("/api/calibration/") and (
            path.endswith("/approve") or path.endswith("/reject")
        ):
            approve = path.endswith("/approve")
            suffix = "/approve" if approve else "/reject"
            version = path[len("/api/calibration/") : -len(suffix)].rstrip("/")
            if self.store.get_profile(version) is None:
                raise FileNotFoundError(f"профиль не найден: {version}")
            if approve:
                profile = self.store.approve_profile(
                    version, author=payload.get("author") or "lead", comment=payload.get("comment")
                )
            else:
                profile = self.store.reject_profile(
                    version, author=payload.get("author") or "lead", comment=payload.get("comment")
                )
            return self._send(200, _profile_card(profile))

        # WEB-16: те же действия под /api/policy (экран политики рёбер).
        if path == "/api/policy/rollback":
            target = self.store.rollback_profile(
                author=payload.get("author") or "lead",
                comment=payload.get("comment"),
                to_version=payload.get("to") or payload.get("version"),
            )
            return self._send(200, _profile_card(target))
        if path.startswith("/api/policy/") and (
            path.endswith("/approve") or path.endswith("/reject")
        ):
            approve = path.endswith("/approve")
            suffix = "/approve" if approve else "/reject"
            version = path[len("/api/policy/") : -len(suffix)].rstrip("/")
            if self.store.get_profile(version) is None:
                raise FileNotFoundError(f"профиль не найден: {version}")
            if approve:
                profile = self.store.approve_profile(
                    version, author=payload.get("author") or "lead", comment=payload.get("comment")
                )
            else:
                profile = self.store.reject_profile(
                    version, author=payload.get("author") or "lead", comment=payload.get("comment")
                )
            return self._send(200, _profile_card(profile))

        # --- совместимость с прежним dashboard-пилотом ---------------------
        if "/protocols/" in path and path.endswith("/close"):
            protocol_id = path.rsplit("/protocols/", 1)[1][: -len("/close")]
            return self._send(
                200,
                self.store.close_protocol(
                    protocol_id, version=payload.get("version"), author=payload.get("author")
                ),
            )
        if path.startswith("/shifts/") and path.endswith("/analyses"):
            shift = path[len("/shifts/") : -len("/analyses")].rstrip("/")
            analysis_id = payload.get("analysis_id", "analysis-" + shift)
            events = [
                event_contract(dict(event, analysis_id=analysis_id))
                for event in payload.get("events", [])
            ]
            analysis = {
                "shift_id": shift,
                "analysis_id": analysis_id,
                "summary": payload.get("summary", {}),
                "events": events,
            }
            if payload.get("coverage") is not None:
                # compare_plan.coverage: покрытие смены для экрана оператора
                analysis["coverage"] = payload["coverage"]
            self.analyses[shift] = analysis
            self.store.save_analysis(shift, analysis)
            return self._send(201, analysis)
        if path.startswith("/shifts/") and path.endswith("/protocols"):
            shift = path[len("/shifts/") : -len("/protocols")].rstrip("/")
            analysis = self.analyses.get(shift, {})
            protocol = self.store.create(
                shift,
                snapshot=payload.get("snapshot", {}),
                analysis_id=analysis.get("analysis_id"),
                summary=analysis.get("summary", {}),
                events=payload.get("events", analysis.get("events", [])),
                author=payload.get("author"),
            )
            return self._send(201, protocol)
        if path.startswith("/shifts/") and path.endswith("/gps-imports"):
            shift = path[len("/shifts/") : -len("/gps-imports")].rstrip("/")
            return self._send(
                202,
                {"shift_id": shift, "status": "accepted", "import_id": payload.get("import_id")},
            )
        return self._send(404, {"error": "not found"})

    # -- PATCH -------------------------------------------------------------
    def _patch(self, payload=None):
        path = unquote(urlparse(self.path).path)
        if payload is None:
            payload = self._body()
        if path.startswith("/api/shifts/") and path.endswith("/review"):
            shift = path[len("/api/shifts/") : -len("/review")].rstrip("/")
            return self._send(200, _review_event(self.store, shift, payload))
        if path.startswith("/analytics/events/") and path.endswith("/review"):
            event_id = path.split("/")[3]
            try:
                version = int(payload.get("protocol_version"))
            except (TypeError, ValueError):
                raise ValueError("нужен protocol_version (целое число)") from None
            status = payload.get("status")
            if status not in ("confirmed", "rejected", "open"):
                raise ValueError("status должен быть confirmed, rejected или open")
            reason = payload.get("reason") or "unknown"
            if reason not in REASONS:
                raise ValueError("неизвестный код причины")
            return self._send(
                200,
                self.store.review(
                    event_id,
                    protocol_version=version,
                    status=status,
                    reason=reason,
                    author=payload.get("author"),
                    comment=payload.get("comment"),
                    source=payload.get("source"),
                ),
            )
        return self._send(404, {"error": "not found"})


# --------------------------------------------------------------- запуск
def create_server(
    db="analytics.sqlite", host="127.0.0.1", port=0, *, input_path=None, input_roots=None
):
    """Собрать ThreadingHTTPServer с собственным store (удобно для тестов)."""
    store = db if isinstance(db, ProtocolStore) else ProtocolStore(db)
    handler = type("DashboardHandler", (AnalyticsHandler,), {})
    handler.store = store
    handler.analyses = {}
    handler.lock = threading.RLock()
    handler.input_path = os.path.abspath(input_path or DEFAULT_INPUT)
    roots = [REPO_ROOT, os.path.dirname(handler.input_path)]
    roots.extend(os.path.abspath(root) for root in (input_roots or []))
    handler.input_roots = roots
    return ThreadingHTTPServer((host, port), handler)


def serve(db="analytics.sqlite", host="127.0.0.1", port=8080, *, input_path=None):
    server = create_server(db, host, port, input_path=input_path)
    actual_host, actual_port = server.server_address[:2]
    print(f"shiftplan analytics dashboard: http://{actual_host}:{actual_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    from shiftplan.console import configure_stdio

    configure_stdio()
    parser = argparse.ArgumentParser(description="local shift analytics dashboard")
    parser.add_argument(
        "--db", default="analytics.sqlite", help="SQLite analytics/protocol database"
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--input",
        default=None,
        help="input.json для предпросмотра плана до/после (по умолчанию data/examples/input.json)",
    )
    args = parser.parse_args()
    serve(args.db, args.host, args.port, input_path=args.input)
