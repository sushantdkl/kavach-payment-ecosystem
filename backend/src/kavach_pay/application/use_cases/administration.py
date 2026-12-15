"""What staff can do. Every action checks a permission and leaves an audit record."""

import uuid
from dataclasses import dataclass

from ...domain.accounts import Permission, Principal, Role
from ...domain.errors import conflict, not_found
from ...domain.merchants import MerchantStatus
from ..ports import Events, Queries, Row, Transaction


@dataclass
class Administration:
    transaction: Transaction
    queries: Queries
    events: Events

    def view(self, who: Principal) -> Queries:
        who.require(Permission.SEE)
        return self.queries

    async def set_frozen(self, who: Principal, account_id: uuid.UUID, frozen: bool) -> None:
        who.require(Permission.FREEZE)
        if account_id == who.account_id:
            raise conflict("own_account", "You cannot freeze your own account.")
        action = "account_frozen" if frozen else "account_unfrozen"
        async with self.transaction() as tx:
            account = await tx.accounts.by_id(account_id, lock=True)
            if account is None:
                raise not_found("customer")
            if account.role is not Role.CUSTOMER:
                who.require(Permission.CHANGE_ROLES)  # only an administrator may freeze staff
            await tx.accounts.set_status(account_id, "frozen" if frozen else "active")
            if frozen:
                await tx.sessions.revoke_all(account_id, "frozen")
            await tx.records.audit(who.account_id, action, f"account:{account_id}")
        self.events(action, "ok", account_id=account_id)

    async def set_role(self, who: Principal, account_id: uuid.UUID, role: Role) -> None:
        who.require(Permission.CHANGE_ROLES)
        if account_id == who.account_id:
            # Otherwise the last administrator could lock everyone out.
            raise conflict("own_account", "Ask another administrator to change your role.")
        async with self.transaction() as tx:
            account = await tx.accounts.by_id(account_id, lock=True)
            if account is None:
                raise not_found("customer")
            await tx.accounts.set_role(account_id, role)
            change = {"from": account.role, "to": role}
            await tx.records.audit(who.account_id, "role_changed", f"account:{account_id}", change)
        self.events("role_changed", "ok", account_id=account_id)

    async def decide_merchant(
        self, who: Principal, merchant_id: uuid.UUID, status: MerchantStatus
    ) -> None:
        who.require(Permission.DECIDE_MERCHANT)
        async with self.transaction() as tx:
            merchant = await tx.merchants.by_id(merchant_id, lock=True)
            if merchant is None:
                raise not_found("shop")
            if merchant.owner_id == who.account_id:
                raise conflict("own_shop", "Another member of staff must decide on your own shop.")
            merchant.check_change(status)
            await tx.merchants.set_status(merchant_id, status, who.account_id)
            await tx.records.audit(who.account_id, f"merchant_{status}", f"merchant:{merchant_id}")
        self.events("merchant_decided", status, merchant_id=merchant_id)

    async def reconcile(self, who: Principal) -> Row:
        """Compare every balance and payment with the ledger entries behind it."""
        who.require(Permission.CHECK_LEDGER)
        findings, checked = await self.queries.ledger_findings()
        async with self.transaction() as tx:
            saved = await tx.records.save_reconciliation(who.account_id, findings, checked)
            target = f"reconciliation:{saved['id']}"
            await tx.records.audit(
                who.account_id, "reconciled", target, {"findings": len(findings)}
            )
        self.events("reconciled", "agrees" if not findings else "disagrees")
        return saved
