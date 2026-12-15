"""ai-api: one process, read by the dashboard."""

import asyncpg
import uvicorn

from ..infrastructure.persistence.reports import Reports
from ..infrastructure.persistence.store import Store, connect
from ..presentation.api import create_api
from .config import Settings


async def run(settings: Settings) -> None:
    if settings.service_token is None:
        raise SystemExit("SERVICE_TOKEN is needed by the API")
    pool = await connect(settings.database_url.get_secret_value(), "ai-api")
    token = settings.service_token.get_secret_value()
    app = create_api(Reports(pool), Store(pool), token, asyncpg.CheckViolationError)
    config = uvicorn.Config(
        app, host=settings.host, port=settings.port, log_config=None, server_header=False
    )
    try:
        await uvicorn.Server(config).serve()
    finally:
        await pool.close()
