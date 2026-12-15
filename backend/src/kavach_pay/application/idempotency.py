"""Run a change once per key, however many times it is sent."""

import hashlib
import json
import uuid
from collections.abc import Awaitable, Callable

from ..domain.errors import conflict, invalid
from .ports import Row, Transaction, UnitOfWork


async def once(
    transaction: Transaction,
    owner_id: uuid.UUID,
    key: str,
    request: Row,
    action: Callable[[UnitOfWork], Awaitable[Row]],
) -> Row:
    """`action` and the record of its reply commit together, or not at all.

    A second request with the same key waits for the first one, then gets the same reply.
    """
    if not 8 <= len(key) <= 100:
        raise invalid("idempotency_key", "Send an Idempotency-Key of 8 to 100 characters.")
    text = json.dumps(request, sort_keys=True, default=str)
    fingerprint = hashlib.sha256(text.encode()).digest()
    async with transaction() as tx:
        earlier = await tx.records.claim_key(owner_id, key, fingerprint)
        if earlier:
            if earlier["fingerprint"] != fingerprint:
                message = "This Idempotency-Key was already used for a different request."
                raise conflict("idempotency_key_reused", message)
            return earlier["reply"]
        reply = await action(tx)
        await tx.records.keep_reply(owner_id, key, reply)
        return reply
