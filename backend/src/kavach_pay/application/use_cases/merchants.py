"""A shop: opening it, and the keys and webhooks that connect it to other software."""

import uuid
from dataclasses import dataclass

from ...domain.accounts import Principal
from ...domain.errors import Kind, Refused, conflict, not_found
from ...domain.merchants import Merchant
from ..ports import Events, Row, Secrets, Transaction, WebhookTargets

MAX_KEYS = 5
MAX_WEBHOOKS = 3


@dataclass
class Merchants:
    transaction: Transaction
    secrets: Secrets
    events: Events
    targets: WebhookTargets

    async def open(self, who: Principal, name: str, category: str) -> uuid.UUID:
        async with self.transaction() as tx:
            merchant_id = await tx.merchants.add(who.account_id, name, category)
            if merchant_id is None:
                raise conflict("already_a_merchant", "You already have a shop.")
            await tx.ledger.open_merchant(merchant_id)
            await tx.records.audit(who.account_id, "merchant_opened", f"merchant:{merchant_id}")
        self.events("merchant_opened", "ok", merchant_id=merchant_id)
        return merchant_id

    async def owned_by(self, who: Principal) -> Merchant:
        async with self.transaction() as tx:
            merchant = await tx.merchants.by_owner(who.account_id)
        if merchant is None:
            raise not_found("shop")
        return merchant

    async def by_api_key(self, key: str) -> Merchant:
        async with self.transaction() as tx:
            merchant = await tx.merchants.by_key(self.secrets.digest(key))
        if merchant is None:
            message = "This API key is not valid."
            raise Refused(Kind.UNAUTHENTICATED, "invalid_api_key", message)
        return merchant

    async def add_key(self, who: Principal, merchant: Merchant, name: str) -> Row:
        merchant.check_trading()
        key = self.secrets.api_key()
        digest = self.secrets.digest(key)
        async with self.transaction() as tx:
            row = await tx.merchants.add_key(merchant.id, name, key[:14], digest, MAX_KEYS)
            if row is None:
                raise conflict("too_many_keys", f"You can have {MAX_KEYS} keys. Remove one first.")
            await tx.records.audit(who.account_id, "api_key_created", f"api_key:{row['id']}")
        return {**row, "key": key}  # shown once; only its hash is stored

    async def revoke_key(self, who: Principal, merchant: Merchant, key_id: uuid.UUID) -> None:
        async with self.transaction() as tx:
            if not await tx.merchants.revoke_key(merchant.id, key_id):
                raise not_found("key")
            await tx.records.audit(who.account_id, "api_key_revoked", f"api_key:{key_id}")

    async def add_webhook(self, who: Principal, merchant: Merchant, url: str) -> Row:
        merchant.check_trading()
        self.targets.check(url)
        async with self.transaction() as tx:
            row = await tx.merchants.add_webhook(merchant.id, url, MAX_WEBHOOKS)
            if row is None:
                message = f"You can have {MAX_WEBHOOKS} webhooks. Remove one first."
                raise conflict("too_many_webhooks", message)
            await tx.records.audit(who.account_id, "webhook_added", f"webhook:{row['id']}")
        return {**row, "secret": self.secrets.webhook_secret(row["id"])}

    async def remove_webhook(self, who: Principal, merchant: Merchant, webhook: uuid.UUID) -> None:
        async with self.transaction() as tx:
            if not await tx.merchants.remove_webhook(merchant.id, webhook):
                raise not_found("webhook")
            await tx.records.audit(who.account_id, "webhook_removed", f"webhook:{webhook}")
