"""python -m kavach_ai api | controller | trainer | migrate | create-database | allow-sign-in

The last three need the database owner's address in ADMIN_DATABASE_URL.
"""

import asyncio
import os
import sys

from .infrastructure import logs


def as_owner(command: str) -> None:
    from .infrastructure.persistence.migrate import allow_sign_in, create_database, migrate

    url = os.environ.get("ADMIN_DATABASE_URL")
    if not url:
        sys.exit("Set ADMIN_DATABASE_URL to the address of the database owner.")
    if command == "create-database":
        print("created" if asyncio.run(create_database(url)) else "already there")
    elif command == "migrate":
        print("applied:", asyncio.run(migrate(url)) or "nothing new")
        if password := os.environ.get("APP_DATABASE_PASSWORD"):
            asyncio.run(allow_sign_in(url, password))
    else:
        print(asyncio.run(allow_sign_in(url)))


def main() -> None:
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command in ("migrate", "create-database", "allow-sign-in"):
        as_owner(command)
        return
    from .bootstrap.config import Settings

    # Imported only when needed: the API does not load the learning libraries.
    if command == "api":
        from .bootstrap.api import run
    elif command == "controller":
        from .bootstrap.controller import run
    elif command == "trainer":
        from .bootstrap.trainer import run
    else:
        sys.exit(__doc__)
    settings = Settings()  # type: ignore[call-arg]
    logs.configure(settings.log_level)
    asyncio.run(run(settings))


if __name__ == "__main__":
    main()
