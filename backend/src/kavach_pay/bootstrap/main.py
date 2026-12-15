"""Command line.

serve                  answer requests (SERVICE chooses which routes)
worker                 send webhooks from the outbox
migrate                apply migrations (needs the owner's address in ADMIN_DATABASE_URL)
create-database        create the database if it is missing (same)
allow-sign-in          give the restricted role a password and print its address (same)
make-administrator     give one account the first administrator role (same)
clean-up               remove expired sessions, limits and old idempotency keys
generate-key           print a new signing key
"""

import argparse
import asyncio
import os
import signal
import sys

import uvicorn

from ..infrastructure.database.maintenance import clean_up, make_administrator
from ..infrastructure.database.migrate import allow_sign_in, create_database, migrate
from ..infrastructure.messaging.webhooks import Dispatcher, Targets
from ..infrastructure.monitoring import logs
from ..infrastructure.monitoring.ops import Health, OpsServer
from ..infrastructure.security.tokens import generate_private_key
from .config import Settings, get_settings
from .container import create_app, make_database, make_meter, make_secrets


class Server(uvicorn.Server):
    """Reports "not ready" as soon as Kubernetes asks the pod to stop."""

    health: Health

    def handle_exit(self, sig, frame) -> None:
        self.health.stopping = True
        super().handle_exit(sig, frame)


def serve(settings: Settings) -> None:
    health, meter = Health(), make_meter(settings)
    url = settings.database_url.get_secret_value()
    ops = OpsServer(health, url, settings.host, settings.ops_port, meter)
    ops.start()
    config = uvicorn.Config(
        create_app(settings, health, meter),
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


async def work(settings: Settings) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: loop.call_soon_threadsafe(stop.set))
    database = await make_database(settings, "worker")
    targets = Targets(settings.webhook_allow_private)
    logs.event("webhook worker started")
    try:
        await Dispatcher(database, make_secrets(settings), targets).run(stop)
    finally:
        await database.close()


async def remove_old(settings: Settings) -> dict[str, int]:
    database = await make_database(settings, "clean-up")
    try:
        return await clean_up(database)
    finally:
        await database.close()


def as_owner(command: str, email: str | None) -> None:
    url = os.environ.get("ADMIN_DATABASE_URL")
    if not url:
        sys.exit("Set ADMIN_DATABASE_URL to the address of the database owner.")
    logs.configure("INFO", "setup")
    if command == "migrate":
        logs.event("migrated", applied=asyncio.run(migrate(url)))
        if password := os.environ.get("APP_DATABASE_PASSWORD"):
            asyncio.run(allow_sign_in(url, password))
    elif command == "create-database":
        logs.event("database", created=asyncio.run(create_database(url)))
    elif command == "allow-sign-in":
        print(asyncio.run(allow_sign_in(url)))
    elif not email or not asyncio.run(make_administrator(url, email)):
        sys.exit("Give the email of an existing account.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="kavach-pay", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    owner = ["migrate", "create-database", "allow-sign-in", "make-administrator"]
    parser.add_argument("command", choices=["serve", "worker", "clean-up", "generate-key", *owner])
    parser.add_argument("email", nargs="?")
    args = parser.parse_args()
    if args.command == "generate-key":
        sys.stdout.write(generate_private_key().decode())
    elif args.command in owner:
        as_owner(args.command, args.email)
    else:
        settings = get_settings()
        logs.configure(settings.log_level, settings.service)
        if args.command == "serve":
            serve(settings)
        elif args.command == "worker":
            asyncio.run(work(settings))
        else:
            logs.event("cleaned up", removed=asyncio.run(remove_old(settings)))


if __name__ == "__main__":
    main()
