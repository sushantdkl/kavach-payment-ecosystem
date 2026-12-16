"""Setting and checking the MPIN. The same check stands behind sign-in and behind every payment,
but each of them asks for it separately: being signed in never approves a payment."""

import uuid
from dataclasses import dataclass

from ...domain import pins
from ...domain.accounts import Principal
from ..ports import Events, Hasher, Secrets, Transaction


@dataclass
class Pins:
    transaction: Transaction
    hasher: Hasher
    secrets: Secrets
    events: Events

    async def hash(self, account_id: uuid.UUID, pin: str) -> str:
        pins.check_new_pin(pin)
        return await self.hasher.hash(self.secrets.pin(account_id, pin))

    async def check(self, account_id: uuid.UUID, pin: str, purpose: str) -> None:
        """A try is counted before the slow hash, so guesses sent together cannot share one count.
        Only a wrong one starts the pause, so several right payments at once do no harm."""
        async with self.transaction() as tx:
            stored = await tx.pins.count_try(account_id, pins.TRIES_BEFORE_BLOCK)
            state = None if stored else await tx.pins.state(account_id)
        if stored is None:
            if state is None:
                raise pins.no_pin()
            self.events(purpose, "pin_refused", account_id=account_id)
            if state["failures"] >= pins.TRIES_BEFORE_BLOCK:
                raise pins.blocked()
            raise pins.locked(state["wait"])
        if not await self.hasher.verify(stored["pin_hash"], self.secrets.pin(account_id, pin)):
            self.events(purpose, "wrong_pin", account_id=account_id)
            if stored["failures"] >= pins.TRIES_BEFORE_LOCK:
                async with self.transaction() as tx:
                    await tx.pins.lock(account_id, pins.LOCK_MINUTES)
            raise pins.wrong_pin(stored["failures"])
        async with self.transaction() as tx:
            await tx.pins.forget_tries(account_id)

    async def approve(self, who: Principal, pin: str) -> None:
        """Comes in the same request as the recipient and the amount, so it approves only those."""
        await self.check(who.account_id, pin, "approval")
