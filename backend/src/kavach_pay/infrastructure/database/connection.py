"""Connections and transactions. Nothing holds a connection while a password is hashed."""

import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg

from ...application.ports import Unavailable
from ..monitoring import metrics
from .repositories import PostgresUnitOfWork

# What "the database cannot answer" looks like. Everything else is a fault in our own code.
OUTAGE = (
    asyncpg.PostgresConnectionError,
    asyncpg.InsufficientResourcesError,
    asyncpg.OperatorInterventionError,
    asyncpg.InterfaceError,
    OSError,  # includes TimeoutError
)


async def _prepare(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog", format="text"
    )


class Database:
    def __init__(self, pool: asyncpg.Pool, timeout: float) -> None:
        self.pool, self._timeout = pool, timeout
        metrics.DB_POOL.labels("open").set_function(pool.get_size)
        metrics.DB_POOL.labels("idle").set_function(pool.get_idle_size)
        metrics.DB_POOL.labels("limit").set_function(pool.get_max_size)

    @classmethod
    async def connect(cls, url: str, size: int, seconds: float, name: str) -> "Database":
        pool = await asyncpg.create_pool(
            url,
            min_size=1,
            max_size=size,
            command_timeout=seconds,
            timeout=seconds,
            init=_prepare,
            server_settings={"application_name": name},
        )
        return cls(pool, seconds)

    async def close(self) -> None:
        await self.pool.close()

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[asyncpg.Connection]:
        try:
            waited = time.perf_counter()
            async with self.pool.acquire(timeout=self._timeout) as conn:
                started = time.perf_counter()
                metrics.DB_WAIT.observe(started - waited)
                try:
                    yield conn
                finally:
                    metrics.DB_SECONDS.observe(time.perf_counter() - started)
        except OUTAGE as exc:
            raise Unavailable(type(exc).__name__) from exc

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[PostgresUnitOfWork]:
        async with self.connection() as conn, conn.transaction():
            yield PostgresUnitOfWork(conn)
