"""Password rules and hashing.

Argon2id at OWASP's recommended cost is the genuine work that makes this service CPU-bound.
"""

import asyncio
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from importlib.resources import files

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from . import metrics
from .config import Settings

MIN_LENGTH = 15  # NIST SP 800-63B-4, single-factor
MAX_LENGTH = 128


@lru_cache
def _common() -> frozenset[str]:
    text = (files("kavach_auth") / "data" / "common_passwords.txt").read_text(encoding="utf-8")
    return frozenset(line for line in text.splitlines() if line and not line.startswith("#"))


def normalise(password: str) -> str:
    """The same characters typed on different keyboards must give the same password."""
    return unicodedata.normalize("NFKC", password)


def problem_with(password: str, email: str) -> str | None:
    """Return why a new password is refused, or None. There are no composition rules."""
    password = normalise(password)
    if len(password) < MIN_LENGTH:
        return f"Use {MIN_LENGTH} characters or more. A short phrase works well."
    if len(password) > MAX_LENGTH:
        return f"Use {MAX_LENGTH} characters or fewer."
    lowered = password.casefold()
    if lowered in _common() or len(set(lowered)) < 5:
        return "This password is too easy to guess. Try a phrase only you would think of."
    if lowered in {email.casefold(), email.casefold().split("@")[0]}:
        return "Your password cannot be your email address."
    return None


class Hasher:
    def __init__(self, settings: Settings) -> None:
        self._argon = PasswordHasher(
            time_cost=settings.argon2_iterations,
            memory_cost=settings.argon2_memory_kib,
            parallelism=settings.argon2_lanes,
            type=Type.ID,
        )
        # A fixed pool bounds memory: at most this many hashes run at once.
        self._pool = ThreadPoolExecutor(settings.hash_concurrency, thread_name_prefix="argon2")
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
        return await self._run(self._hash, normalise(password))

    async def verify(self, stored: str | None, password: str) -> bool:
        ok = await self._run(self._verify, stored or self._decoy, normalise(password))
        return ok and stored is not None

    def outdated(self, stored: str) -> bool:
        return self._argon.check_needs_rehash(stored)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
