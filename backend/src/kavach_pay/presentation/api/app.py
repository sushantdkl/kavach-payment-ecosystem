"""Puts the routes, the middleware and the error replies together."""

import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from ...application.context import request_id
from ...application.ports import Unavailable
from ...domain.errors import Kind, Refused
from ..middleware import Meter, RequestMiddleware, RouteNames
from . import admin, auth, merchants, payments, wallet

log = logging.getLogger("kavach_pay")
STATUS = {
    Kind.INVALID: 422,
    Kind.UNAUTHENTICATED: 401,
    Kind.FORBIDDEN: 403,
    Kind.NOT_FOUND: 404,
    Kind.CONFLICT: 409,
    Kind.LIMITED: 429,
}
ROUTERS = {
    "auth": [auth.router],
    "payments": [wallet.router, payments.router, merchants.router, admin.router],
}
ROUTERS["all"] = ROUTERS["auth"] + ROUTERS["payments"]
Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


def reply(
    status: int, code: str, message: str, field: str | None = None, retry: int = 0
) -> JSONResponse:
    error = {"code": code, "message": message}
    if field:
        error["field"] = field
    headers = {"Retry-After": str(retry)} if retry else {}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return JSONResponse({"error": error, "request_id": request_id.get()}, status, headers)


async def on_refused(_: Request, exc: Refused) -> JSONResponse:
    return reply(STATUS[exc.kind], exc.code, exc.message, exc.field, exc.retry_after)


async def on_unavailable(_: Request, exc: Exception) -> JSONResponse:
    log.error("database unavailable", extra={"fields": {"error": str(exc)}})
    return reply(503, "unavailable", "The service is unavailable. Try again shortly.", retry=1)


async def on_invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's own reply repeats the input, which here could be a password.
    first = exc.errors()[0]
    place = [str(p) for p in first["loc"] if p not in ("body", "query", "path")]
    field = place[0][:40] if place and first["type"] != "json_invalid" else None
    return reply(422, "invalid_request", first["msg"].removeprefix("Value error, "), field)


async def on_http(_: Request, exc: HTTPException) -> JSONResponse:
    names = {404: "not_found", 405: "method_not_allowed", 413: "too_large"}
    return reply(exc.status_code, names.get(exc.status_code, "http_error"), str(exc.detail))


def create_api(service: str, lifespan: Lifespan, meter: Meter, **limits: Any) -> FastAPI:
    app = FastAPI(title="Kavach Pay API", version="0.2.0", lifespan=lifespan)
    templates = []
    for router in ROUTERS[service]:
        app.include_router(router)
        templates += [route.path for route in router.routes]
    app.add_exception_handler(Refused, on_refused)
    app.add_exception_handler(Unavailable, on_unavailable)
    app.add_exception_handler(RequestValidationError, on_invalid)
    app.add_exception_handler(HTTPException, on_http)
    app.add_middleware(RequestMiddleware, meter=meter, routes=RouteNames(templates), **limits)
    return app
