"""Regression tests for API hardening, now against the FastAPI app (T4.2/T4.3).

    PYTHONPATH=src python -m pytest tests/integration/test_server_hardening.py -v

Each test pins one defect from the audit: the ``--engine`` flag that the plan
endpoint ignored, the wildcard CORS that let any site read the API,
cross-origin POSTs without preflight, unvalidated ``snow_cm``, missing
HEAD/405 handling, an arbitrary ``options.hgs`` path, and the startup crash on
a console that cannot encode Cyrillic.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import pytest
from fastapi.testclient import TestClient

from shiftplan.api.app import create_app
from shiftplan.core.config import WEB_DIST_DIR, Settings
from shiftplan.engines.hgs_cpp import HgsBinaryNotFoundError, resolve_hgs_binary

EVIL = "https://evil.example"
LOCAL = "http://127.0.0.1:5173"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def hgs_available() -> bool:
    try:
        resolve_hgs_binary()
    except HgsBinaryNotFoundError:
        return False
    return True


@pytest.fixture()
def client() -> TestClient:
    with TestClient(create_app()) as test_client:
        return test_client


# ---------------------------------------------------------------- CORS
def test_foreign_origin_gets_no_cors_grant(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": EVIL})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_local_origin_is_echoed(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": LOCAL})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == LOCAL
    assert response.headers.get("vary") == "Origin"


# -------------------------------------------------- cross-origin writes
def test_foreign_origin_post_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/plan",
        json={"input_path": "input.json"},
        headers={"Origin": EVIL, "Content-Type": "application/json"},
    )
    assert response.status_code == 403
    assert response.json()["ok"] is False


def test_simple_request_content_type_is_rejected(client: TestClient) -> None:
    # Форма/text-plain не требует preflight — это и есть CSRF-путь.
    response = client.post(
        "/api/plan",
        content=b'{"input_path": "input.json"}',
        headers={"Origin": LOCAL, "Content-Type": "text/plain"},
    )
    assert response.status_code == 415
    assert response.json()["ok"] is False


def test_post_without_origin_still_works(client: TestClient) -> None:
    # curl/CLI/тесты не браузер: Origin нет, Content-Type любой.
    response = client.post(
        "/api/plan",
        json={"input_path": "input.json"},
        headers={"Content-Type": "application/json"},
    )
    if hgs_available():
        assert response.status_code == 200
        assert response.json()["ok"] is True
    else:
        # Без бинарника запрос доходит до явной проверки HGS (422), а не 500.
        assert response.status_code == 422


# ------------------------------------------------------------- --engine
def test_default_engine_is_used() -> None:
    with TestClient(create_app(Settings(default_engine="hgs"))) as hgs_client:
        health = hgs_client.get("/api/health").json()
        assert health["default_engine"] == "hgs"
        response = hgs_client.post(
            "/api/plan",
            json={"input_path": "input.json"},
            headers={"Content-Type": "application/json"},
        )

    if hgs_available():
        assert response.status_code == 200
        assert response.json()["engine"] == "hgs"
    else:
        # Движок по умолчанию дошёл до проверки бинарника: 422, а не тихий откат.
        assert response.status_code == 422


# ------------------------------------------------------- input validation
def test_snow_cm_must_be_number(client: TestClient) -> None:
    response = client.post(
        "/api/plans/build",
        json={"contractor_id": "mup", "snow_cm": {"x": 1}},
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert "snow_cm" in response.json()["error"]["message"]


def test_hgs_option_outside_repo_is_rejected(client: TestClient) -> None:
    # Путь должен быть абсолютным и вне репозитория на любой ОС: строка
    # "C:\\Windows\\..." на Linux считается относительной и попадает внутрь
    # рабочего каталога, из-за чего проверка не срабатывала.
    outside = os.path.join(tempfile.gettempdir(), "hgs-not-here.exe")
    response = client.post(
        "/api/plan",
        json={"input_path": "input.json", "options": {"hgs": outside}},
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert "options.hgs" in response.json()["error"]["message"]


# ----------------------------------------------------------- HTTP methods
@pytest.mark.skipif(
    not (WEB_DIST_DIR / "index.html").is_file(),
    reason="web/dist не собран: проверка статики требует сборки SPA",
)
def test_head_static_has_no_body(client: TestClient) -> None:
    response = client.head("/")
    assert response.status_code == 200
    assert int(response.headers["content-length"]) > 0
    assert response.content == b""


def test_head_api_is_405_with_allow(client: TestClient) -> None:
    response = client.head("/api/health")
    assert response.status_code == 405
    assert "GET" in response.headers["allow"]


def test_put_is_405(client: TestClient) -> None:
    response = client.put("/api/plan", json={})
    assert response.status_code == 405
    assert response.json()["error"]["details"]["allow"] == "GET, POST, OPTIONS"
    assert "POST" in response.headers["allow"]


# --------------------------------------------------- полный граф 53 МБ
def test_full_graph_needs_explicit_flag(client: TestClient) -> None:
    """Без ?full=1 большой граф не отдаётся целиком (было ~53 МБ)."""
    response = client.get("/api/maps/graph_city_data.js")
    assert response.status_code == 413
    assert "bbox" in response.json()["error"]["message"]


def test_graph_summary_still_works(client: TestClient) -> None:
    response = client.get("/api/maps/graph_city_data.js?summary=1")
    assert response.status_code == 200
    body = response.json()
    assert body["nodes"] > 0
    assert body["edges"] > 0


# ---------------------------------------------------------- тайлы
def test_tile_server_returning_html_is_rejected(client: TestClient) -> None:
    """Ответ тайл-сервера проверяется: HTML ошибки не кэшируется как PNG."""
    from unittest import mock

    import shiftplan.services.api_logic as api_logic

    fake = mock.MagicMock()
    fake.__enter__.return_value = fake
    fake.read.return_value = b"<html>rate limited</html>"
    with mock.patch.object(api_logic.urllib.request, "urlopen", return_value=fake):
        response = client.get("/api/tiles/19/1/1.png")
    assert response.status_code == 502
    assert "изображение" in response.json()["error"]["message"]


class TestStartupEncoding:
    """`python -m shiftplan.cli serve` не должен падать на консоли без кириллицы."""

    def test_starts_with_cp1252_stdout(self) -> None:
        port = free_port()
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        proc = subprocess.Popen(
            [sys.executable, "-m", "shiftplan.cli", "serve", "--port", str(port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        try:
            deadline = time.time() + 40
            alive = False
            while time.time() < deadline:
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/api/health", timeout=2
                    ) as r:
                        alive = r.status == 200
                    break
                except (urllib.error.URLError, OSError):
                    time.sleep(0.25)
            assert alive, f"сервер не поднялся: {proc.poll()}"
        finally:
            proc.terminate()
            try:
                out, err = proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                out, err = proc.communicate()
            assert b"UnicodeEncodeError" not in (out or b"") + (err or b"")
