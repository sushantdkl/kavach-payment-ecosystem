"""ai-api: one process, read by the dashboard."""

import ssl

import asyncpg
import httpx
import uvicorn

from ..infrastructure.kubernetes.client import ACCOUNT, KubernetesCluster
from ..infrastructure.persistence.reports import Reports
from ..infrastructure.persistence.store import Store, connect
from ..presentation.api import create_api
from .config import Settings


async def run(settings: Settings) -> None:
    if settings.service_token is None:
        raise SystemExit("SERVICE_TOKEN is needed by the API")
    pool = await connect(settings.database_url.get_secret_value(), "ai-api")
    token = settings.service_token.get_secret_value()

    async def events() -> list[dict]:
        trust = ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt"))
        async with httpx.AsyncClient(base_url=settings.kubernetes_url, verify=trust) as client:
            try:
                return await KubernetesCluster(client, settings.namespace).events()
            except httpx.HTTPError as exc:
                raise RuntimeError("Kubernetes events unavailable") from exc

    source = events if (ACCOUNT / "ca.crt").is_file() else None
    app = create_api(Reports(pool), Store(pool), token, asyncpg.CheckViolationError, source)
    config = uvicorn.Config(
        app, host=settings.host, port=settings.port, log_config=None, server_header=False
    )
    try:
        await uvicorn.Server(config).serve()
    finally:
        await pool.close()
