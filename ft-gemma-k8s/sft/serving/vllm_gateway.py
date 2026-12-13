"""Fail-closed route and bearer-key gate loaded by vLLM's ASGI server."""

from __future__ import annotations

import hmac
import os

ALLOWED_METHOD_PATHS = frozenset(
    {
        ("GET", "/v1/models"),
        ("POST", "/v1/chat/completions"),
    }
)


def route_denial_status(method: str, path: str) -> int | None:
    """Return 404 for every route except the two gym API endpoints."""
    return None if (method.upper(), path) in ALLOWED_METHOD_PATHS else 404


def has_valid_bearer(authorization: str, expected_key: str) -> bool:
    """Compare a Bearer credential without leaking key bytes through timing."""
    parts = authorization.split(None, 1)
    return bool(
        expected_key
        and len(parts) == 2
        and parts[0].lower() == "bearer"
        and hmac.compare_digest(parts[1].encode("utf-8"), expected_key.encode("utf-8"))
    )


async def auth_and_route_allowlist(request, call_next):
    """Authenticate allowed API routes and reject all other HTTP paths."""
    from starlette.responses import JSONResponse

    denial_status = route_denial_status(request.method, request.url.path)
    if denial_status is not None:
        return JSONResponse(status_code=denial_status, content={"detail": "Not found"})

    expected_key = os.environ.get("VLLM_API_KEY", "").strip()
    authorization = request.headers.get("authorization", "")
    if not has_valid_bearer(authorization, expected_key):
        return JSONResponse(
            status_code=401,
            content={"detail": "Unauthorized"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await call_next(request)
