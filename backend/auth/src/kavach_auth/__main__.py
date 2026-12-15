"""Command line: serve, migrate, create-database, generate-key, clean-up."""

import argparse
import asyncio
import sys

import uvicorn

from . import logs
from .app import create_app
from .config import Settings, get_settings
from .migrate import create_database, migrate
from .ops import Health, OpsServer
from .store import Store
from .tokens import generate_private_key


class Server(uvicorn.Server):
    """Reports "not ready" as soon as Kubernetes asks the pod to stop."""

    health: Health

    def handle_exit(self, sig, frame) -> None:
        self.health.stopping = True
        super().handle_exit(sig, frame)


def serve(settings: Settings) -> None:
    health = Health()
    url = settings.database_url.get_secret_value()
    ops = OpsServer(health, url, settings.host, settings.ops_port)
    ops.start()
    config = uvicorn.Config(
        create_app(settings, health),
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=False,
        server_header=False,
        proxy_headers=False,  # client_address() decides which headers to trust
        timeout_graceful_shutdown=15,
    )
    server = Server(config)
    server.health = health
    try:
        server.run()
    finally:
        ops.stop()
    if not server.started:
        sys.exit(3)


async def clean_up(settings: Settings) -> dict[str, int]:
    store = await Store.connect(settings)
    try:
        return await store.clean_up()
    finally:
        await store.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="kavach-auth")
    commands = ["serve", "migrate", "create-database", "generate-key", "clean-up"]
    parser.add_argument("command", choices=commands)
    command = parser.parse_args().command
    if command == "generate-key":
        sys.stdout.write(generate_private_key().decode())
        return
    settings = get_settings()
    logs.configure(settings.log_level)
    url = settings.database_url.get_secret_value()
    if command == "serve":
        serve(settings)
    elif command == "migrate":
        logs.event("migrated", applied=asyncio.run(migrate(url)))
    elif command == "create-database":
        logs.event("database", created=asyncio.run(create_database(url)))
    elif command == "clean-up":
        logs.event("cleaned up", removed=asyncio.run(clean_up(settings)))


if __name__ == "__main__":
    main()
