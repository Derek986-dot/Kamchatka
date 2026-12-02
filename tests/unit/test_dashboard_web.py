"""WEB-15: operator dashboard v1 — HTTP e2e на реальном ThreadingHTTPServer.

Проверяется полный цикл мышью/HTTP: очередь -> review -> close -> candidate ->
approve -> rollback, покрытие из compare_plan, XSS в свободных полях и два
параллельных оператора (optimistic lock / закрытие смены).
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.analytics import web, workflow  # noqa: E402
from shiftplan.analytics.protocol import REASONS, ProtocolStore  # noqa: E402

SHIFTS = ("zone/2026-11-21", "zone/2026-11-22", "zone/2026-11-23")
COVERAGE = {
    "plan_version_id": "pv-1",
    "reliable": True,
    "planned_passes": 10,
    "covered_passes": 8,
    "missing_passes": 2,
    "extra_passages": 1,
    "planned_km": 3.2,
    "covered_km": 2.6,
    "missing_km": 0.6,
    "extra_km": 0.1,
    "missing_task_ids": ["Т-A1-0"],
}
XSS = "<img src=x onerror=alert('xss')>"
XSS_SCRIPT = "<script>alert('xss')</script>"


# --------------------------------------------------------------- HTTP-клиент
def http(base, method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"content-type": "application/json"} if data is not None else {}
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def get_json(base, path):
    status, body = http(base, "GET", path)
    assert status == 200, body
    return json.loads(body)


def post_json(base, path, payload):
    status, body = http(base, "POST", path, payload)
    assert status in (200, 201), body
    return status, json.loads(body)


def shift_path(shift, suffix=""):
    return "/api/shifts/" + urllib.parse.quote(shift, safe="") + suffix


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "html":
            self.lang = dict(attrs).get("lang")


def assert_page(body, marker):
    assert body.startswith("<!doctype html>"), body[:80]
    assert 'lang="ru"' in body
    assert "<title>" in body and "</title>" in body
    assert body.rstrip().endswith("</html>")
    assert marker in body
    # данные из БД не вставляются в HTML: только textContent/createElement
    assert "innerHTML" not in body
    assert "textContent" in body
    parser = _PageParser()
    parser.feed(body)
    assert parser.lang == "ru"


# --------------------------------------------------------------- данные
def observation(shift_id, ratio=1.2, *, group="plow:work", priority=2):
    return {
        "shift_id": shift_id,
        "vehicle_id": "П-01",
        "vehicle_class": "plow",
        "mode": "work",
        "group": group,
        "edge_id": "A1",
        "priority": priority,
        "baseline_s": 100.0,
        "observed_s": round(100.0 * ratio, 3),
        "confidence": 0.95,
        "confirmed": True,
        "operator_confirmed": True,
        "source": "operator_review",
    }


def event(event_id, *, vehicle="П-01", comment=None, reason="traffic"):
    item = {
        "event_id": event_id,
        "type": "late",
        "vehicle_id": vehicle,
        "confidence": 0.9,
        "reason": reason,
        "interval": {"start_utc": "2026-11-21T01:00:00Z", "end_utc": "2026-11-21T01:01:00Z"},
        "consequence": {"delay_s": 65},
    }
    if comment is not None:
        item["review"] = {"status": "open", "comment": comment}
    return item


def seed_shift(
    store,
    shift_id,
    *,
    events=None,
    close=False,
    coverage=None,
    snapshot=None,
    observations=4,
    author="tester",
):
    protocol = store.create(
        shift_id,
        snapshot=snapshot or {},
        events=events if events is not None else [event("late-" + shift_id[-10:])],
        observations=[observation(shift_id)] * observations,
        author=author,
    )
    if close:
        store.close_protocol(protocol["protocol_id"], version=protocol["version"], author=author)
    if coverage is not None:
        store.save_analysis(
            shift_id,
            {
                "shift_id": shift_id,
                "summary": {},
                "events": protocol["events"],
                "coverage": coverage,
            },
        )
    return protocol


@pytest.fixture()
def server(tmp_path):
    db = str(tmp_path / "analytics.sqlite")
    store = ProtocolStore(db)
    httpd = web.create_server(db, "127.0.0.1", 0, input_roots=[str(tmp_path)])
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % httpd.server_address[1]
    try:
        yield {"base": base, "store": store, "httpd": httpd}
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=10)
        store.close()


# --------------------------------------------------------------- страницы
def test_pages_are_static_russian_html(server):
    base = server["base"]
    seed_shift(server["store"], SHIFTS[0])
    for path, marker in (
        ("/", "Доступные смены"),
        ("/dashboard/" + urllib.parse.quote(SHIFTS[0], safe=""), "Очередь событий"),
        ("/calibration", "Метрики до/после"),
        ("/policy", "Политика рёбер"),
    ):
        status, body = http(base, "GET", path)
        assert status == 200, body
        assert_page(body, marker)

    status, body = http(base, "GET", "/api/meta")
    assert status == 200
    assert json.loads(body)["reasons"] == list(REASONS)


# --------------------------------------------------------------- полный цикл
def test_full_cycle_over_http(server):
    store, base = server["store"], server["base"]
    seed_shift(store, SHIFTS[0], events=[event("late-1")], coverage=COVERAGE)
    seed_shift(store, SHIFTS[1], close=True)
    seed_shift(store, SHIFTS[2], close=True)

    listing = get_json(base, "/api/shifts")["shifts"]
    assert [item["shift_id"] for item in listing] == list(SHIFTS)
    assert listing[0]["open"] == 1
    assert listing[0]["coverage"]["planned_km"] == 3.2

    queue = get_json(base, shift_path(SHIFTS[0], "/queue"))
    assert queue["protocol_status"] == "open"
    assert queue["review_counts"] == {"open": 1}
    assert queue["coverage"]["covered_passes"] == 8
    assert queue["coverage"]["missing_km"] == 0.6
    event_id = queue["events"][0]["event_id"]

    status, reviewed = post_json(
        base,
        shift_path(SHIFTS[0], "/review"),
        {
            "event_id": event_id,
            "protocol_version": 1,
            "status": "confirmed",
            "reason": "traffic",
            "comment": "пробка",
            "author": "operator1",
        },
    )
    assert status == 200
    assert reviewed["review"]["status"] == "confirmed"
    assert reviewed["review"]["author"] == "operator1"
    assert reviewed["reason"] == "traffic"

    status, closed = post_json(base, shift_path(SHIFTS[0], "/close"), {"author": "operator1"})
    assert status == 200
    assert closed["status"] == "closed"

    # закрытый протокол неизменяем
    status, body = http(
        base,
        "POST",
        shift_path(SHIFTS[0], "/review"),
        {
            "event_id": event_id,
            "protocol_version": 1,
            "status": "rejected",
            "reason": "other",
            "author": "operator2",
        },
    )
    assert status == 409, body

    status, candidate = post_json(
        base,
        "/api/calibration/candidate",
        {"min_support": 1, "min_shifts": 1, "policy_min_shifts": 1, "author": "analyst"},
    )
    assert status == 201
    assert candidate["status"] == "candidate"
    assert candidate["metrics"]["sufficient"] is True
    assert candidate["groups"]
    metrics = candidate["metrics"]
    assert metrics["baseline"]["n"] == metrics["calibrated"]["n"] > 0
    assert metrics["baseline"]["median_abs_error_s"] is not None

    status, approved = post_json(
        base,
        "/api/calibration/" + urllib.parse.quote(candidate["version"], safe="") + "/approve",
        {"author": "lead", "comment": "holdout ok"},
    )
    assert status == 200
    assert approved["status"] == "approved"
    calibration = get_json(base, "/api/calibration")
    assert calibration["active"]["version"] == candidate["version"]

    # второй approved-профиль, затем rollback на первый
    seed_shift(store, "zone/2026-11-24", close=True)
    status, second = post_json(
        base,
        "/api/calibration/candidate",
        {"min_support": 1, "min_shifts": 1, "policy_min_shifts": 1, "author": "analyst"},
    )
    assert status == 201
    assert second["version"] != candidate["version"]
    post_json(
        base,
        "/api/calibration/" + urllib.parse.quote(second["version"], safe="") + "/approve",
        {"author": "lead"},
    )
    assert get_json(base, "/api/calibration")["active"]["version"] == second["version"]

    status, rolled = post_json(
        base, "/api/calibration/rollback", {"author": "lead", "comment": "вернули"}
    )
    assert status == 200
    assert rolled["version"] == candidate["version"]
    calibration = get_json(base, "/api/calibration")
    assert calibration["active"]["version"] == candidate["version"]
    assert [item["action"] for item in calibration["decisions"]] == [
        "approve",
        "approve",
        "rollback",
    ]
    assert calibration["decisions"][0]["author"] == "lead"


def test_analysis_saved_through_legacy_endpoint_feeds_coverage(server):
    store, base = server["store"], server["base"]
    seed_shift(store, SHIFTS[0])
    status, body = http(
        base,
        "POST",
        "/shifts/" + urllib.parse.quote(SHIFTS[0], safe="") + "/analyses",
        {"summary": {"events": 2}, "coverage": COVERAGE, "events": [event("late-legacy")]},
    )
    assert status == 201, body
    queue = get_json(base, shift_path(SHIFTS[0], "/queue"))
    assert queue["coverage"] == COVERAGE
    assert get_json(base, shift_path(SHIFTS[0], "/coverage"))["coverage"] == COVERAGE


# --------------------------------------------------------------- карта
def test_map_is_separate_layer_and_uses_snapshot(server):
    store, base = server["store"], server["base"]
    snapshot = {
        "graph": {
            "nodes": [{"id": 0, "lon": 158.6, "lat": 53.0}, {"id": 1, "lon": 158.61, "lat": 53.0}],
            "edges": [{"id": "A1", "from_node": 0, "to_node": 1, "length_m": 380}],
        },
        "versions": [
            {
                "plan_version_id": "pv-1",
                "steps": [
                    {
                        "step_id": "s1",
                        "type": "work",
                        "edge_ids": ["A1"],
                        "start_utc": "2026-11-21T01:00:00Z",
                        "end_utc": "2026-11-21T01:10:00Z",
                    }
                ],
            }
        ],
    }
    seed_shift(store, SHIFTS[0], snapshot=snapshot)
    seed_shift(store, SHIFTS[1])  # без геометрии

    page = http(base, "GET", "/dashboard/" + urllib.parse.quote(SHIFTS[0], safe=""))[1]
    assert 'id="mapPanel" hidden' in page
    assert 'id="mapToggle"' in page

    payload = get_json(base, shift_path(SHIFTS[0], "/map"))
    assert payload["available"] is True
    assert payload["work_edge_ids"] == ["A1"]
    assert payload["nodes"][0]["lon"] == 158.6

    missing = get_json(base, shift_path(SHIFTS[1], "/map"))
    assert missing["available"] is False
    assert missing["reason"]


# --------------------------------------------------------------- XSS
def test_free_text_is_not_reflected_into_html(server):
    store, base = server["store"], server["base"]
    protocol = store.create(
        SHIFTS[0],
        events=[event("late-xss", vehicle=XSS_SCRIPT, comment=XSS)],
        observations=[observation(SHIFTS[0])],
        author=XSS,
    )
    store.review(
        "late-xss", protocol_version=1, status="confirmed", reason="other", author=XSS, comment=XSS
    )
    store.close_protocol(protocol["protocol_id"], version=protocol["version"], author=XSS)
    store.save_analysis(
        SHIFTS[0],
        {
            "shift_id": SHIFTS[0],
            "summary": {"comment": XSS},
            "events": protocol["events"],
            "coverage": COVERAGE,
        },
    )
    profile = workflow.manual_policy(store, {"A1": {"skip_service": True}}, author=XSS)
    store.approve_profile(profile["version"], author=XSS, comment=XSS)
    payload_shift = "zone/" + XSS_SCRIPT
    store.create(
        payload_shift, events=[event("late-shift")], observations=[observation(payload_shift)]
    )

    pages = [
        "/",
        "/dashboard/" + urllib.parse.quote(SHIFTS[0], safe=""),
        "/dashboard/" + urllib.parse.quote(payload_shift, safe=""),
        "/calibration",
        "/policy",
    ]
    for path in pages:
        status, body = http(base, "GET", path)
        assert status == 200, body
        assert XSS not in body
        assert XSS_SCRIPT not in body
        assert "innerHTML" not in body

    queue_body = http(base, "GET", shift_path(SHIFTS[0], "/queue"))[1]
    queue = json.loads(queue_body)
    assert queue["events"][0]["vehicle_id"] == XSS_SCRIPT
    assert queue["events"][0]["review"]["comment"] == XSS
    assert queue["events"][0]["review"]["author"] == XSS
    # JSON отдаёт данные как данные; HTML-страницы их не содержат
    assert XSS in queue_body

    calibration = get_json(base, "/api/calibration")
    assert calibration["decisions"][0]["comment"] == XSS
    assert calibration["decisions"][0]["author"] == XSS


# --------------------------------------------------------------- гонки
def test_two_operators_parallel_review_and_close(server):
    store, base = server["store"], server["base"]
    seed_shift(store, SHIFTS[0], events=[event("late-1"), event("late-2")])
    review_path = shift_path(SHIFTS[0], "/review")

    def review(event_id, author):
        return http(
            base,
            "POST",
            review_path,
            {
                "event_id": event_id,
                "protocol_version": 1,
                "status": "confirmed",
                "reason": "traffic",
                "comment": author,
                "author": author,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda pair: review(*pair), [("late-1", "op1"), ("late-2", "op2")]))
    assert [status for status, _ in results] == [200, 200]
    queue = get_json(base, shift_path(SHIFTS[0], "/queue"))
    states = {item["event_id"]: item["review"]["status"] for item in queue["events"]}
    assert states == {"late-1": "confirmed", "late-2": "confirmed"}

    # два оператора закрывают смену одновременно: ровно один успех
    close_path = shift_path(SHIFTS[0], "/close")
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(
            code
            for code, _ in pool.map(
                lambda author: http(base, "POST", close_path, {"author": author}), ["op1", "op2"]
            )
        )
    assert codes == [200, 409]
    assert get_json(base, shift_path(SHIFTS[0], "/queue"))["protocol_status"] == "closed"

    # перевыдача плана: новая версия протокола, старая версия устарела
    status, body = http(
        base,
        "POST",
        "/shifts/" + urllib.parse.quote(SHIFTS[0], safe="") + "/protocols",
        {"events": [event("late-3")], "author": "dispatcher"},
    )
    assert status == 201, body
    assert json.loads(body)["version"] == 2
    status, body = http(
        base,
        "POST",
        review_path,
        {
            "event_id": "late-1",
            "protocol_version": 1,
            "status": "rejected",
            "reason": "other",
            "author": "op1",
        },
    )
    assert status == 409, body
    assert "устаревшая версия" in json.loads(body)["error"]


# --------------------------------------------------------------- CLI-запуск
def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_module_server_starts_and_serves_pages(tmp_path):
    db = str(tmp_path / "cli.sqlite")
    port = _free_port()
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(ROOT, "src") + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    env["PYTHONIOENCODING"] = "utf-8"
    process = subprocess.Popen(
        [sys.executable, "-m", "shiftplan.analytics.web", "--db", db, "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    base = "http://127.0.0.1:%d" % port
    try:
        deadline = time.time() + 30
        while time.time() < deadline:
            if process.poll() is not None:
                pytest.fail("сервер завершился: " + (process.stderr.read() or ""))
            try:
                with urllib.request.urlopen(base + "/", timeout=2) as response:
                    assert response.status == 200
                    body = response.read().decode("utf-8")
                    assert_page(body, "Доступные смены")
                    break
            except (urllib.error.URLError, ConnectionError):
                time.sleep(0.15)
        else:
            pytest.fail("сервер не поднялся за 30 с")
        for path in ("/calibration", "/policy", "/api/shifts", "/api/calibration"):
            status, body = http(base, "GET", path)
            assert status == 200, body
    finally:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:  # pragma: no cover - защита от зависания
            process.kill()
            process.wait(timeout=15)
