"""FastAPI application factory (TZ 4.2/4.3)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import FastAPI
from starlette.datastructures import Headers
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import HTMLResponse
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from shiftplan import __version__
from shiftplan.api import health
from shiftplan.api.errors import ApiError, install_error_handlers
from shiftplan.api.routers import analytics, catalog, maps, plans
from shiftplan.api.security import WRITE_METHODS, is_local_origin
from shiftplan.core.config import WEB_DIST_DIR, Settings

_ALLOWED_METHODS = "GET, POST, OPTIONS"
_UNSUPPORTED_METHODS = frozenset({"HEAD", "PUT", "PATCH", "DELETE"})
SPA_NOT_BUILT = "SPA is not built: run uv run poe web-build"


def _request_id_from_scope(scope: Scope) -> str | None:
    state = scope.get("state")
    return state.get("request_id") if isinstance(state, dict) else None


async def _send_json(
    send: Send,
    status_code: int,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    raw_headers = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(body)).encode("ascii")),
    ]
    for name, value in (headers or {}).items():
        raw_headers.append((name.lower().encode("latin-1"), value.encode("latin-1")))
    await send({"type": "http.response.start", "status": status_code, "headers": raw_headers})
    await send({"type": "http.response.body", "body": body})


def _error_body(scope: Scope, code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {
        "ok": False,
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": _request_id_from_scope(scope),
        },
    }


class RequestIdMiddleware:
    """Generate or propagate ``X-Request-ID`` and expose it on the scope state."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = Headers(scope=scope).get("x-request-id") or uuid.uuid4().hex[:12]
        state = scope.get("state")
        if not isinstance(state, dict):
            state = {}
            scope["state"] = state
        state["request_id"] = request_id

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_id)


class BodyLimitMiddleware:
    """Reject bodies larger than ``max_bytes`` with a 413 envelope."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = Headers(scope=scope).get("content-length")
        if declared is not None:
            try:
                too_large = int(declared) > self.max_bytes
            except ValueError:
                too_large = False
            if too_large:
                await _send_json(
                    send,
                    413,
                    _error_body(scope, "payload_too_large", "тело запроса слишком велико"),
                )
                return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _BodyTooLarge
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if not response_started:
                await _send_json(
                    send,
                    413,
                    _error_body(scope, "payload_too_large", "тело запроса слишком велико"),
                )


class _BodyTooLarge(Exception):
    pass


class MethodGuardMiddleware:
    """Reproduce the legacy 405 behaviour for unsupported ``/api/*`` methods."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] in _UNSUPPORTED_METHODS
            and (scope["path"] == "/api" or scope["path"].startswith("/api/"))
        ):
            await _send_json(
                send,
                405,
                _error_body(
                    scope,
                    "method_not_allowed",
                    "метод не поддерживается",
                    {"allow": _ALLOWED_METHODS},
                ),
                {"allow": _ALLOWED_METHODS},
            )
            return
        await self.app(scope, receive, send)


class WriteGuardMiddleware:
    """Reject cross-origin writes and non-JSON browser POSTs (TZ 4.3).

    A browser always sends ``Origin`` on POST. A foreign origin would bypass
    preflight, so it is rejected with 403; a local origin must use
    ``application/json`` (anything else is a simple-request CSRF path, 415).
    Requests without ``Origin`` (curl/CLI/tests) are allowed.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in WRITE_METHODS:
            headers = Headers(scope=scope)
            origin = headers.get("origin")
            if origin is not None:
                if not is_local_origin(origin):
                    await _send_json(
                        send,
                        403,
                        _error_body(scope, "forbidden", "запрос с чужого Origin запрещён"),
                    )
                    return
                ctype = (headers.get("content-type") or "").split(";")[0].strip().lower()
                if ctype != "application/json":
                    await _send_json(
                        send,
                        415,
                        _error_body(
                            scope,
                            "unsupported_media_type",
                            "Content-Type должен быть application/json",
                        ),
                    )
                    return
        await self.app(scope, receive, send)


def _install_routes(app: FastAPI) -> None:
    @app.api_route(
        "/api/{full_path:path}",
        methods=["GET", "POST"],
        include_in_schema=False,
    )
    def api_not_found(full_path: str) -> None:
        raise ApiError(404, "not_found", "маршрут не найден")

    if (WEB_DIST_DIR / "index.html").is_file():
        app.mount("/", StaticFiles(directory=str(WEB_DIST_DIR), html=True), name="spa")
    else:

        @app.get("/", include_in_schema=False)
        def spa_not_built() -> HTMLResponse:
            return HTMLResponse(
                '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
                "<title>Снегоплан</title></head><body>"
                f"<p>{SPA_NOT_BUILT}</p></body></html>",
                status_code=503,
            )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API application; safe to call without a built SPA or HGS."""
    settings = settings or Settings()

    app = FastAPI(
        title="Snegoplan API",
        version=__version__,
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
    )
    app.state.settings = settings

    # Innermost first: later ``add_middleware`` calls wrap earlier ones.
    app.add_middleware(WriteGuardMiddleware)
    app.add_middleware(MethodGuardMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)
    app.add_middleware(RequestIdMiddleware)

    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(analytics.router)
    app.include_router(catalog.router)
    app.include_router(maps.router)
    app.include_router(plans.router)
    _install_routes(app)
    return app
