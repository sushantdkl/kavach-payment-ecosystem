"""Password hashing.

Argon2id at OWASP's recommended cost is the genuine work that makes this service CPU-bound.
"""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from importlib.resources import files

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from ...domain.accounts import normalise_password
from ..monitoring import metrics


@lru_cache
def common_passwords() -> frozenset[str]:
    text = (files(__package__) / "data" / "common_passwords.txt").read_text(encoding="utf-8")
    return frozenset(line for line in text.splitlines() if line and not line.startswith("#"))


class Hasher:
    def __init__(self, memory_kib: int, iterations: int, lanes: int, concurrency: int) -> None:
        self._argon = PasswordHasher(
            time_cost=iterations,
            memory_cost=memory_kib,
            parallelism=lanes,
            type=Type.ID,
        )
        # A fixed pool bounds memory: at most this many hashes run at once.
        self._pool = ThreadPoolExecutor(concurrency, thread_name_prefix="argon2")
        # Verified when the account does not exist, so both cases cost the same.
        self._decoy = self._argon.hash("no account has this password")

    async def _run(self, fn, *args):
        metrics.HASH_PENDING.inc()
        try:
            return await asyncio.get_running_loop().run_in_executor(self._pool, fn, *args)
        finally:
            metrics.HASH_PENDING.dec()

    def _hash(self, password: str) -> str:
        with metrics.HASH_SECONDS.time():
            return self._argon.hash(password)

    def _verify(self, stored: str, password: str) -> bool:
        started = time.perf_counter()
        try:
            return self._argon.verify(stored, password)
        except (VerificationError, InvalidHashError):
            return False
        finally:
            metrics.HASH_SECONDS.observe(time.perf_counter() - started)

    async def hash(self, password: str) -> str:
        return await self._run(self._hash, normalise_password(password))

    async def verify(self, stored: str | None, password: str) -> bool:
        ok = await self._run(self._verify, stored or self._decoy, normalise_password(password))
        return ok and stored is not None

    def outdated(self, stored: str) -> bool:
        return self._argon.check_needs_rehash(stored)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
