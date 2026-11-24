# -*- coding: utf-8 -*-
"""Regression tests for API hardening (stdlib only).

    py -3 tests/backend/test_server_hardening.py -v

Each test pins one defect from the audit: the ``--engine`` flag that the
plan endpoint ignored, the wildcard CORS that let any site read the API,
cross-origin POSTs without preflight, unvalidated ``snow_cm``, missing
HEAD/405 handling, an arbitrary ``options.hgs`` path, and the startup crash
on a console that cannot encode Cyrillic.
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend", "api"))

import server as api_server  # noqa: E402

SERVER = os.path.join(ROOT, "backend", "api", "server.py")
EVIL = "https://evil.example"
LOCAL = "http://127.0.0.1:5173"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Hardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = api_server.make_server("127.0.0.1", 0)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, method, path, body=None, headers=None):
        """Сырой запрос: заголовки под контролем, редиректы не следуем."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=240)
        payload = None if body is None else json.dumps(body).encode("utf-8")
        try:
            conn.request(method, path, body=payload, headers=headers or {})
            response = conn.getresponse()
            raw = response.read()
            parsed = json.loads(raw.decode("utf-8")) if raw else None
            return response.status, dict(response.getheaders()), parsed
        finally:
            conn.close()

    # ---------------------------------------------------------------- CORS
    def test_foreign_origin_gets_no_cors_grant(self):
        status, headers, _ = self.call("GET", "/api/health",
                                       headers={"Origin": EVIL})
        self.assertEqual(status, 200)
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_local_origin_is_echoed(self):
        status, headers, _ = self.call("GET", "/api/health",
                                       headers={"Origin": LOCAL})
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), LOCAL)
        self.assertEqual(headers.get("Vary"), "Origin")

    # -------------------------------------------------- cross-origin writes
    def test_foreign_origin_post_is_rejected(self):
        status, _headers, payload = self.call(
            "POST", "/api/plan",
            body={"input_path": "input.json", "engine": "swgi"},
            headers={"Origin": EVIL, "Content-Type": "application/json"})
        self.assertEqual(status, 403)
        self.assertFalse(payload["ok"])

    def test_simple_request_content_type_is_rejected(self):
        # Форма/text-plain не требует preflight — это и есть CSRF-путь.
        status, _headers, payload = self.call(
            "POST", "/api/plan",
            body={"input_path": "input.json", "engine": "swgi"},
            headers={"Origin": LOCAL, "Content-Type": "text/plain"})
        self.assertEqual(status, 415)
        self.assertFalse(payload["ok"])

    def test_post_without_origin_still_works(self):
        # curl/CLI/тесты не браузер: Origin нет, Content-Type любой.
        status, _headers, payload = self.call(
            "POST", "/api/plan",
            body={"input_path": "input.json", "engine": "swgi"},
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

    # ------------------------------------------------------------- --engine
    def test_default_engine_from_make_server_is_used(self):
        httpd = api_server.make_server("127.0.0.1", 0, engine="hgs")
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
            conn.request("GET", "/api/health")
            health = json.loads(conn.getresponse().read().decode("utf-8"))
            self.assertEqual(health["default_engine"], "hgs")
            body = json.dumps({"input_path": "input.json"}).encode("utf-8")
            conn.request("POST", "/api/plan", body=body,
                         headers={"Content-Type": "application/json"})
            response = conn.getresponse()
            payload = json.loads(response.read().decode("utf-8"))
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
        if api_server._hgs_info()["available"]:
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["engine"], "hgs")
        else:
            # Движок по умолчанию дошёл до проверки бинарника: 422, а не тихий SWGI.
            self.assertEqual(response.status, 422)

    # ------------------------------------------------------- input validation
    def test_snow_cm_must_be_number(self):
        status, _headers, payload = self.call(
            "POST", "/api/plans/build",
            body={"contractor_id": "mup", "snow_cm": {"x": 1}},
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertIn("snow_cm", payload["error"]["message"])

    def test_hgs_option_outside_repo_is_rejected(self):
        # Путь должен быть абсолютным и вне репозитория на любой ОС: строка
        # "C:\Windows\..." на Linux считается относительной и попадает внутрь
        # рабочего каталога, из-за чего проверка не срабатывала.
        outside = os.path.join(tempfile.gettempdir(), "hgs-not-here.exe")
        status, _headers, payload = self.call(
            "POST", "/api/plan",
            body={"input_path": "input.json", "engine": "swgi",
                  "options": {"hgs": outside}},
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertIn("options.hgs", payload["error"]["message"])

    # ----------------------------------------------------------- HTTP methods
    def test_head_static_has_no_body(self):
        status, headers, payload = self.call("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertGreater(int(headers["Content-Length"]), 0)
        self.assertIsNone(payload)

    def test_head_api_is_405_with_allow(self):
        status, headers, _ = self.call("HEAD", "/api/health")
        self.assertEqual(status, 405)
        self.assertIn("GET", headers["Allow"])

    def test_put_is_405(self):
        status, headers, payload = self.call("PUT", "/api/plan", body={})
        self.assertEqual(status, 405)
        self.assertEqual(payload["error"]["details"]["allow"],
                         "GET, POST, OPTIONS")
        self.assertIn("POST", headers["Allow"])

    # --------------------------------------------------- полный граф 57 МБ
    def test_full_graph_needs_explicit_flag(self):
        """Без ?full=1 большой граф не отдаётся целиком (было ~57 МБ)."""
        status, _headers, payload = self.call(
            "GET", "/api/maps/graph_city_data.js")
        self.assertEqual(status, 413)
        self.assertIn("bbox", payload["error"]["message"])

    def test_graph_summary_still_works(self):
        status, _headers, payload = self.call(
            "GET", "/api/maps/graph_city_data.js?summary=1")
        self.assertEqual(status, 200)
        self.assertGreater(payload["nodes"], 0)
        self.assertGreater(payload["edges"], 0)

    # ---------------------------------------------------------- тайлы
    def test_tile_server_returning_html_is_rejected(self):
        """Ответ тайл-сервера проверяется: HTML ошибки не кэшируется как PNG."""
        from unittest import mock

        fake = mock.MagicMock()
        fake.__enter__.return_value = fake
        fake.read.return_value = b"<html>rate limited</html>"
        with mock.patch.object(api_server.urllib.request, "urlopen",
                               return_value=fake):
            status, _headers, payload = self.call("GET",
                                                  "/api/tiles/19/1/1.png")
        self.assertEqual(status, 502)
        self.assertIn("изображение", payload["error"]["message"])


class StartupEncoding(unittest.TestCase):
    """`python backend/api/server.py` не должен падать на консоли без кириллицы."""

    def test_starts_with_cp1252_stdout(self):
        port = free_port()
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        proc = subprocess.Popen(
            [sys.executable, SERVER, "--port", str(port)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        try:
            deadline = time.time() + 40
            alive = False
            while time.time() < deadline:
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(
                            f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                        alive = r.status == 200
                    break
                except (urllib.error.URLError, OSError):
                    time.sleep(0.25)
            self.assertTrue(alive,
                            "сервер не поднялся: %s" % (proc.poll(),))
        finally:
            proc.terminate()
            try:
                out, err = proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                out, err = proc.communicate()
            self.assertNotIn(b"UnicodeEncodeError", (out or b"") + (err or b""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
