"""The only place that knows which implementation stands behind each port."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI

from ..application.use_cases.administration import Administration
from ..application.use_cases.auth import Auth, Limits
from ..application.use_cases.merchants import Merchants
from ..application.use_cases.payments import Payments
from ..application.use_cases.pins import Pins
from ..application.use_cases.wallet import Wallet
from ..infrastructure.database.connection import Database
from ..infrastructure.database.queries import PostgresQueries
from ..infrastructure.messaging.webhooks import Targets
from ..infrastructure.monitoring.logs import event, outcome
from ..infrastructure.monitoring.observations import RequestMeter
from ..infrastructure.monitoring.ops import Health
from ..infrastructure.security.hashing import Hasher, common_passwords
from ..infrastructure.security.tokens import RandomSecrets, Signer
from ..presentation.api.app import create_api
from ..presentation.dependencies import Services
from .config import Settings


def make_secrets(settings: Settings) -> RandomSecrets:
    keys = (settings.webhook_key, settings.pin_key)
    return RandomSecrets(*(key.get_secret_value().encode() for key in keys))


async def make_database(settings: Settings, role: str) -> Database:
    return await Database.connect(
        settings.database_url.get_secret_value(),
        settings.db_pool_size,
        settings.db_timeout_seconds,
        f"kavach-pay-{role}",
    )


def make_meter(settings: Settings) -> RequestMeter:
    return RequestMeter(settings.service, settings.pod_name, settings.observation_buffer)


def wire(settings: Settings, database: Database, hasher: Hasher, signer: Signer) -> Services:
    secrets, queries = make_secrets(settings), PostgresQueries(database)
    transaction = database.transaction
    pins = Pins(transaction, hasher, secrets, outcome)
    auth = Auth(
        transaction=transaction,
        hasher=hasher,
        signer=signer,
        secrets=secrets,
        events=outcome,
        limits=Limits(
            per_account=settings.login_attempts_per_account,
            per_address=settings.login_attempts_per_address,
            registrations=settings.registrations_per_address,
            window_seconds=settings.rate_window_seconds,
        ),
        common_passwords=common_passwords(),
        session_days=settings.session_days,
        idle_hours=settings.session_idle_hours,
        device_days=settings.device_days,
        pins=pins,
    )
    targets = Targets(settings.webhook_allow_private)
    return Services(
        auth=auth,
        wallet=Wallet(
            transaction,
            outcome,
            settings.recipient_lookups,
            settings.rate_window_seconds,
            pins,
            queries,
        ),
        payments=Payments(transaction, secrets, outcome, lambda: datetime.now(UTC), pins),
        merchants=Merchants(transaction, secrets, outcome, targets),
        administration=Administration(transaction, queries, outcome),
        queries=queries,
        keys=signer,
        trust_forwarded_for=settings.trust_forwarded_for,
    )


def create_app(
    settings: Settings, health: Health | None = None, meter: RequestMeter | None = None
) -> FastAPI:
    health, meter = health or Health(), meter or make_meter(settings)
    signer = Signer(
        settings.private_key_pem(),
        settings.jwt_issuer,
        settings.jwt_audience,
        settings.access_token_seconds,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        hasher = Hasher(
            settings.argon2_memory_kib,
            settings.argon2_iterations,
            settings.argon2_lanes,
            settings.hash_concurrency,
        )
        database = await make_database(settings, settings.service)
        app.state.services = wire(settings, database, hasher, signer)
        app.state.database, app.state.meter = database, meter
        health.started = True
        event("started", key_id=signer.key_id)
        try:
            yield
        finally:
            health.stopping = True
            await database.close()
            hasher.close()
            event("stopped")

    return create_api(
        settings.service,
        lifespan,
        meter,
        max_in_flight=settings.max_in_flight,
        timeout_seconds=settings.request_timeout_seconds,
        max_body_bytes=settings.max_body_bytes,
    )
