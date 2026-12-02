"""Request-scoped dependencies shared by the API routers."""

from __future__ import annotations

from typing import cast

from fastapi import Request

from shiftplan.core.config import Settings


def get_settings(request: Request) -> Settings:
    """Return the settings the application was created with."""
    return cast(Settings, request.app.state.settings)


def get_request_id(request: Request) -> str | None:
    """Return the request id assigned by the request-id middleware."""
    return getattr(request.state, "request_id", None)
