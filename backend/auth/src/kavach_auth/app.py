"""The HTTP interface."""

import ipaddress
import logging
import unicodedata
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

import asyncpg
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr
from starlette.exceptions import HTTPException

from . import metrics, passwords
from .config import Settings
from .logs import event, request_id
from .middleware import RequestMiddleware
from .ops import Health
from .store import EmailTaken, SessionEnded, Store, TokenReused, bucket
from .tokens import Claims, InvalidToken, Signer, hash_refresh_token, new_refresh_token

log = logging.getLogger("kavach_auth")


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, field: str | None = None, retry: int = 0
    ) -> None:
        self.status, self.code, self.message = status, code, message
        self.field, self.retry = field, retry


def session_ended() -> ApiError:
    return ApiError(401, "session_ended", "Your session has ended. Sign in again.")


def _clean_email(value: str) -> str:
    if not value.isascii():
        raise ValueError("Use an email address with plain letters.")
    return value.lower()


def _clean_name(value: str) -> str:
    value = " ".join(value.split())
    if not value or any(unicodedata.category(c) in {"Cc", "Cs", "Co", "Cn"} for c in value):
        raise ValueError("Enter your name.")
    return value


Email = Annotated[EmailStr, AfterValidator(_clean_email)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registration(Body):
    email: Email
    full_name: Annotated[str, Field(max_length=100), AfterValidator(_clean_name)]
    password: SecretStr = Field(max_length=1024)


class Login(Body):
    email: Email
    password: SecretStr = Field(max_length=1024)


class Refresh(Body):
    refresh_token: SecretStr = Field(min_length=20, max_length=200)


class AccountOut(BaseModel):
    account_id: uuid.UUID
    email: str
    full_name: str


class Tokens(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"  # noqa: S105 - the scheme name, not a secret
    expires_in: int


class SessionOut(AccountOut):
    session_id: uuid.UUID
    session_expires_at: datetime


def client_address(request: Request, trust_forwarded: bool) -> str:
    raw = request.client.host if request.client else "unknown"
    if trust_forwarded and (header := request.headers.get("x-forwarded-for")):
        # The last entry was added by our own gateway. Earlier ones can be invented by the client.
        raw = header.split(",")[-1].strip()
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return "unknown"
    if address.version == 6:
        # One subscriber usually controls a whole /64.
        return str(ipaddress.ip_network((int(address) >> 64 << 64, 64)))
    return str(address)


def create_app(settings: Settings, health: Health | None = None) -> FastAPI:
    health = health or Health()
    signer = Signer(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.hasher = passwords.Hasher(settings)
        app.state.store = await Store.connect(settings)
        health.started = True
        event("started", key_id=signer.key_id)
        try:
            yield
        finally:
            health.stopping = True
            await app.state.store.close()
            app.state.hasher.close()
            event("stopped")

    app = FastAPI(title="Kavach auth", version="0.1.0", lifespan=lifespan)

    def outcome(name: str, result: str, **fields) -> None:
        metrics.EVENTS.labels(name, result).inc()
        event(name, outcome=result, **fields)

    async def limit(store: Store, name: str, key: bytes, allowed: int) -> None:
        attempts, wait = await store.count_attempt(key)
        if attempts > allowed:
            outcome(name, "rate_limited")
            metrics.REFUSED.labels("rate_limited").inc()
            message = "Too many attempts. Wait a while, then try again."
            raise ApiError(429, "rate_limited", message, retry=wait)

    bearer = HTTPBearer(auto_error=False)

    async def claims(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> Claims:
        try:
            return signer.read(credentials.credentials if credentials else "")
        except InvalidToken:
            raise ApiError(401, "invalid_token", "Sign in again to continue.") from None

    Signed = Annotated[Claims, Depends(claims)]

    @app.post("/v1/auth/register", status_code=201)
    async def register(body: Registration, request: Request) -> AccountOut:
        store: Store = request.app.state.store
        password = body.password.get_secret_value()
        if problem := passwords.problem_with(password, body.email):
            raise ApiError(422, "weak_password", problem, "password")
        address = client_address(request, settings.trust_forwarded_for)
        key = bucket("register-address", address)
        await limit(store, "register", key, settings.registrations_per_address)
        hashed = await request.app.state.hasher.hash(password)
        try:
            account_id = await store.create_account(body.email, body.full_name, hashed)
        except EmailTaken:
            outcome("register", "email_taken")
            message = "An account with this email already exists."
            raise ApiError(409, "email_taken", message, "email") from None
        outcome("register", "ok", account_id=account_id)
        return AccountOut(account_id=account_id, email=body.email, full_name=body.full_name)

    @app.post("/v1/auth/login")
    async def login(body: Login, request: Request) -> Tokens:
        store: Store = request.app.state.store
        hasher: passwords.Hasher = request.app.state.hasher
        password = body.password.get_secret_value()
        address = client_address(request, settings.trust_forwarded_for)
        by_address, by_account = bucket("login-address", address), bucket("login", body.email)
        # Counted before hashing, so a flood of guesses is refused cheaply.
        await limit(store, "login", by_address, settings.login_attempts_per_address)
        await limit(store, "login", by_account, settings.login_attempts_per_account)

        account = await store.find_account(body.email)
        # An unknown email costs the same hash and gets the same answer.
        if not await hasher.verify(account.password_hash if account else None, password):
            outcome("login", "wrong_credentials")
            raise ApiError(401, "wrong_credentials", "The email or password is not right.")
        assert account is not None  # noqa: S101 - verify() is False without an account
        frozen = ApiError(403, "account_frozen", "This account is frozen. Contact support.")
        if account.status != "active":
            outcome("login", "frozen", account_id=account.id)
            raise frozen
        await store.forgive(by_account, by_address)
        if hasher.outdated(account.password_hash):
            upgraded = await hasher.hash(password)
            await store.replace_hash(account.id, account.password_hash, upgraded)

        refresh_token, token_hash = new_refresh_token()
        agent = request.headers.get("user-agent", "")[:200]
        try:
            session_id = await store.open_session(account.id, token_hash, agent)
        except SessionEnded:
            raise frozen from None
        outcome("login", "ok", account_id=account.id, session_id=session_id)
        return Tokens(
            access_token=signer.issue(account.id, session_id),
            refresh_token=refresh_token,
            expires_in=signer.lifetime,
        )

    @app.post("/v1/auth/refresh")
    async def refresh(body: Refresh, request: Request) -> Tokens:
        store: Store = request.app.state.store
        new_token, new_hash = new_refresh_token()
        old_hash = hash_refresh_token(body.refresh_token.get_secret_value())
        try:
            account_id, session_id = await store.rotate(old_hash, new_hash)
        except SessionEnded as exc:
            # The caller is told the same thing either way; the log says which.
            outcome("refresh", "reused" if isinstance(exc, TokenReused) else "invalid")
            raise session_ended() from None
        outcome("refresh", "ok", account_id=account_id, session_id=session_id)
        return Tokens(
            access_token=signer.issue(account_id, session_id),
            refresh_token=new_token,
            expires_in=signer.lifetime,
        )

    @app.get("/v1/auth/validate")
    async def validate(who: Signed, request: Request) -> SessionOut:
        store: Store = request.app.state.store
        try:
            email, name, expires = await store.live_session(who.account_id, who.session_id)
        except SessionEnded:
            raise session_ended() from None
        return SessionOut(
            account_id=who.account_id,
            email=email,
            full_name=name,
            session_id=who.session_id,
            session_expires_at=expires,
        )

    @app.post("/v1/auth/logout", status_code=204)
    async def logout(who: Signed, request: Request) -> Response:
        await request.app.state.store.revoke_session(who.session_id)
        outcome("logout", "ok", account_id=who.account_id, session_id=who.session_id)
        return Response(status_code=204)

    @app.post("/v1/auth/logout-everywhere", status_code=204)
    async def logout_everywhere(who: Signed, request: Request) -> Response:
        store: Store = request.app.state.store
        try:
            # A session that was already ended must not be able to end the others.
            await store.live_session(who.account_id, who.session_id)
        except SessionEnded:
            raise session_ended() from None
        await store.revoke_all(who.account_id)
        outcome("logout_everywhere", "ok", account_id=who.account_id)
        return Response(status_code=204)

    @app.get("/.well-known/jwks.json")
    async def jwks() -> dict:
        return signer.jwks()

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

    @app.exception_handler(ApiError)
    async def on_api_error(_: Request, exc: ApiError) -> JSONResponse:
        return reply(exc.status, exc.code, exc.message, exc.field, exc.retry)

    @app.exception_handler(RequestValidationError)
    async def on_invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's own reply repeats the input, which here could be a password.
        first = exc.errors()[0]
        place = [str(p) for p in first["loc"] if p != "body"]
        field = place[0][:40] if place and first["type"] != "json_invalid" else None
        message = first["msg"].removeprefix("Value error, ")
        return reply(422, "invalid_request", message, field)

    @app.exception_handler(HTTPException)
    async def on_http(_: Request, exc: HTTPException) -> JSONResponse:
        names = {404: "not_found", 405: "method_not_allowed", 413: "too_large"}
        return reply(exc.status_code, names.get(exc.status_code, "http_error"), str(exc.detail))

    async def on_database(_: Request, exc: Exception) -> JSONResponse:
        log.error("database error", extra={"fields": {"error": type(exc).__name__}})
        return reply(503, "unavailable", "The service is unavailable. Try again shortly.", retry=1)

    for kind in (asyncpg.PostgresError, asyncpg.InterfaceError, OSError):
        app.add_exception_handler(kind, on_database)  # OSError includes TimeoutError

    routes = frozenset(r.path for r in app.routes)  # every path here is fixed text
    app.add_middleware(RequestMiddleware, settings=settings, routes=routes)
    return app
