"""Adding sandbox money and sending it to another person."""

import uuid
from dataclasses import dataclass

from ...domain.accounts import Principal
from ...domain.errors import Kind, Refused, invalid, not_found
from ...domain.ledger import Movement, move
from ...domain.money import MAX_TOP_UP, check_amount, rupees
from ..idempotency import once
from ..ports import Events, Row, Transaction, UnitOfWork


@dataclass
class Wallet:
    transaction: Transaction
    events: Events
    lookups_per_window: int
    window_seconds: int

    async def top_up(self, who: Principal, amount: int, key: str) -> Row:
        check_amount(amount, MAX_TOP_UP)

        async def action(tx: UnitOfWork) -> Row:
            wallet_id = await tx.ledger.wallet_of(who.account_id)
            funding_id = await tx.ledger.funding_account()
            # Locked before today's total is read, or two requests could share one allowance.
            by_id = {a.id: a for a in await tx.ledger.lock(funding_id, wallet_id)}
            left = MAX_TOP_UP - await tx.ledger.topped_up_today(who.account_id)
            if amount > left:
                message = f"You can add {rupees(max(left, 0))} more today."
                raise invalid("top_up_limit", message, "amount")
            wallet = by_id[wallet_id]
            posting = move(Movement.TOP_UP, uuid.uuid4(), by_id[funding_id], wallet, amount)
            transaction_id = await tx.ledger.post(posting)
            return {"transaction_id": str(transaction_id), "balance": wallet.balance + amount}

        reply = await once(self.transaction, who.account_id, key, {"top_up": amount}, action)
        self.events("top_up", "ok", account_id=who.account_id)
        return reply

    async def find_recipient(self, who: Principal, email: str) -> Row:
        async with self.transaction() as tx:
            attempts, wait = await tx.limits.count(f"lookup:{who.account_id}", self.window_seconds)
        if attempts > self.lookups_per_window:
            message = "Too many searches. Wait a while, then try again."
            raise Refused(Kind.LIMITED, "rate_limited", message, retry_after=wait)
        async with self.transaction() as tx:
            found = await tx.accounts.by_email(email)
        if found is None or not found.active:
            raise invalid("no_such_person", "No one uses Kavach Pay with this email.", "email")
        if found.id == who.account_id:
            raise invalid("own_account", "You cannot send money to yourself.", "email")
        return {"email": found.email, "full_name": found.full_name}

    async def transfer(self, who: Principal, email: str, amount: int, note: str, key: str) -> Row:
        check_amount(amount)

        async def action(tx: UnitOfWork) -> Row:
            receiver = await tx.accounts.by_email(email)
            if receiver is None or not receiver.active:
                raise not_found("person")
            if receiver.id == who.account_id:
                raise invalid("own_account", "You cannot send money to yourself.", "email")
            source_id = await tx.ledger.wallet_of(who.account_id)
            target_id = await tx.ledger.wallet_of(receiver.id)
            by_id = {a.id: a for a in await tx.ledger.lock(source_id, target_id)}
            source, target = by_id[source_id], by_id[target_id]
            transfer_id = uuid.uuid4()
            posting = move(Movement.TRANSFER, transfer_id, source, target, amount, note)
            await tx.payments.add_transfer(transfer_id, who.account_id, receiver.id, amount, note)
            transaction_id = await tx.ledger.post(posting)
            return {
                "transaction_id": str(transaction_id),
                "amount": amount,
                "to": receiver.full_name,
                "balance": source.balance - amount,
            }

        request = {"transfer": amount, "to": email, "note": note}
        try:
            reply = await once(self.transaction, who.account_id, key, request, action)
        except Refused as refusal:
            self.events("transfer", refusal.code, account_id=who.account_id)
            raise
        self.events("transfer", "ok", account_id=who.account_id)
        return reply
