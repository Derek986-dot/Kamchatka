# -*- coding: utf-8 -*-
"""Регрессии по устойчивости дашборда аналитики (HTTP-слой).

Раньше тело запроса читалось внутри общего RLock: один медленный POST с
большим ``Content-Length`` замораживал весь дашборд. Плюс не было лимита
размера, тела без ``Content-Length`` (chunked) молча превращались в ``{}``
и действие всё равно выполнялось, ``PUT`` был алиасом ``PATCH``, а запись
принималась с любого ``Origin``.
"""
import http.client
import json
import os
import socket
import sys
import threading
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from shiftplan.analytics import web  # noqa: E402
from shiftplan.analytics.protocol import ProtocolStore  # noqa: E402


@pytest.fixture()
def dashboard(tmp_path):
    db = str(tmp_path / "analytics.sqlite")
    store = ProtocolStore(db)
    httpd = web.create_server(db, "127.0.0.1", 0, input_roots=[str(tmp_path)])
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd.server_address[1]
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=10)
        store.close()


def raw(port, request, timeout=5.0):
    """Сырой запрос: полный контроль над заголовками и телом."""
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as sock:
        sock.sendall(request.encode("latin-1"))
        chunks = []
        while True:
            try:
                data = sock.recv(65536)
            except socket.timeout:
                break
            if not data:
                break
            chunks.append(data)
    return b"".join(chunks).decode("latin-1", "replace")


def status_line(response):
    return response.split("\r\n", 1)[0]


def call(port, method, path, body=None, headers=None, timeout=5.0):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        conn.request(method, path, body=payload, headers=headers or {})
        response = conn.getresponse()
        text = response.read().decode("utf-8")
        return response.status, text
    finally:
        conn.close()


def test_oversized_body_is_rejected(dashboard):
    response = raw(dashboard,
                   "POST /api/shifts/x/close HTTP/1.1\r\n"
                   "Host: 127.0.0.1\r\nContent-Type: application/json\r\n"
                   "Content-Length: 2000000\r\n\r\n")
    assert "400" in status_line(response), response[:200]
    assert "KiB" in response


def test_missing_content_length_is_rejected(dashboard):
    response = raw(dashboard,
                   "POST /api/shifts/x/close HTTP/1.1\r\n"
                   "Host: 127.0.0.1\r\n"
                   "Transfer-Encoding: chunked\r\n\r\n"
                   "12\r\n{\"author\":\"chunk\"}\r\n0\r\n\r\n")
    assert "400" in status_line(response), response[:200]
    assert "Content-Length" in response


def test_foreign_origin_write_is_forbidden(dashboard):
    status, text = call(dashboard, "POST", "/api/shifts/x/close", {},
                        {"Content-Type": "application/json",
                         "Origin": "https://evil.example"})
    assert status == 403, text
    status, text = call(dashboard, "POST", "/api/shifts/x/close", {},
                        {"Content-Type": "application/json",
                         "Origin": "http://127.0.0.1:8080"})
    assert status != 403, text


def test_put_and_head_are_not_state_changes(dashboard):
    status, text = call(dashboard, "PUT", "/api/shifts/x/review",
                        {"event_id": "e1"})
    assert status == 405, text
    response = raw(dashboard,
                   "HEAD /api/shifts HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
    assert "405" in status_line(response), response[:200]


def test_slow_body_does_not_block_the_dashboard(dashboard):
    """Медленный POST держит соединение, но не общий лок."""
    sock = socket.create_connection(("127.0.0.1", dashboard), timeout=5)
    try:
        sock.sendall(
            b"POST /api/shifts/x/close HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            b"Content-Type: application/json\r\n"
            b"Content-Length: 100000000\r\n\r\n{\"a\":")
        time.sleep(0.3)  # сервер висит в чтении тела
        started = time.time()
        status, _text = call(dashboard, "GET", "/api/shifts", timeout=5)
        elapsed = time.time() - started
        assert status == 200
        assert elapsed < 2.0, f"GET ждал {elapsed:.1f} с — лок держится телом"
    finally:
        sock.close()
