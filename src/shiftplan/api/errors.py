"""Uniform JSON error envelope (TZ 4.3) and the exception handlers for it."""

from __future__ import annotations

import logging
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

logger = logging.getLogger("shiftplan.api")

# HTTP status -> error code, per TZ 4.3.
_STATUS_CODES = {
    400: "invalid_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "unprocessable_entity",
    500: "internal_error",
    502: "bad_gateway",
    503: "service_unavailable",
}


class ApiError(Exception):
    """An error that is safe to render to the client as the API envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers


def code_for_status(status_code: int) -> str:
    """Map an HTTP status to the TZ 4.3 error code."""
    return _STATUS_CODES.get(status_code, "error")


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def error_payload(
    request: Request,
    code: str,
    message: str,
    details: Any = None,
) -> dict[str, Any]:
    return {
        "ok": False,
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": _request_id(request),
        },
    }


def _json_error(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        error_payload(request, code, message, details),
        status_code=status_code,
        headers=headers,
    )


def _handle_api_error(request: Request, exc: Exception) -> JSONResponse:
    api_exc = cast(ApiError, exc)
    return _json_error(
        request,
        api_exc.status_code,
        api_exc.code,
        api_exc.message,
        api_exc.details,
        api_exc.headers,
    )


def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    validation_exc = cast(RequestValidationError, exc)
    details = [
        {"loc": list(error.get("loc", ())), "msg": error.get("msg"), "type": error.get("type")}
        for error in validation_exc.errors()
    ]
    return _json_error(request, 400, "invalid_request", "некорректный запрос", details)


def _handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    http_exc = cast(StarletteHTTPException, exc)
    code = _STATUS_CODES.get(http_exc.status_code, "http_error")
    detail = http_exc.detail if isinstance(http_exc.detail, str) else str(http_exc.detail)
    if http_exc.status_code == 404:
        message = "маршрут не найден"
    elif http_exc.status_code == 405:
        message = "метод не поддерживается"
    else:
        message = detail
    return _json_error(
        request,
        http_exc.status_code,
        code,
        message,
        jsonable_encoder(http_exc.detail),
        dict(http_exc.headers or {}),
    )


def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return _json_error(request, 500, "internal_error", "внутренняя ошибка сервера")


def _handle_logic_error(request: Request, exc: Exception) -> JSONResponse:
    """Translate a ``services.api_logic.ApiError`` into the HTTP envelope."""
    status = int(getattr(exc, "status", 500))
    return _json_error(
        request,
        status,
        code_for_status(status),
        str(getattr(exc, "message", str(exc))),
        getattr(exc, "details", None),
    )


def install_error_handlers(app: FastAPI) -> None:
    """Register handlers so every non-2xx JSON response uses the envelope."""
    from shiftplan.services.api_logic import ApiError as LogicApiError

    app.add_exception_handler(ApiError, _handle_api_error)
    app.add_exception_handler(LogicApiError, _handle_logic_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)
    app.add_exception_handler(Exception, _handle_unexpected)
