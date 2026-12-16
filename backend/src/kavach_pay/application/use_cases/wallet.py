"""Adding sandbox money, finding out who a number or a code belongs to, and sending money."""

import uuid
from dataclasses import dataclass

from ...domain.accounts import Account, Principal
from ...domain.codes import is_shop, read_code, read_pay_id
from ...domain.errors import Kind, Refused, invalid, not_found
from ...domain.ledger import Movement, move
from ...domain.money import MAX_TOP_UP, check_amount, rupees
from ..idempotency import once
from ..ports import Events, Queries, Row, Transaction, UnitOfWork
from .pins import Pins


@dataclass
class Wallet:
    transaction: Transaction
    events: Events
    lookups_per_window: int
    window_seconds: int
    pins: Pins
    queries: Queries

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

    async def _may_search(self, who: Principal) -> None:
        """Without a limit, anybody could collect the names of all customers."""
        async with self.transaction() as tx:
            attempts, wait = await tx.limits.count(f"lookup:{who.account_id}", self.window_seconds)
        if attempts > self.lookups_per_window:
            message = "Too many searches. Wait a while, then try again."
            raise Refused(Kind.LIMITED, "rate_limited", message, retry_after=wait)

    @staticmethod
    async def _person(tx: UnitOfWork, who: Principal, to: str) -> Account:
        pay_id = read_pay_id(to)
        found = await (
            tx.accounts.by_pay_id(pay_id) if pay_id else tx.accounts.by_email(to.strip().lower())
        )
        if found is None or not found.active:
            message = "No one uses Kavach Pay with this email or number."
            raise invalid("no_such_person", message, "to")
        if found.id == who.account_id:
            raise invalid("own_account", "You cannot send money to yourself.", "to")
        return found

    async def find(self, who: Principal, to: str) -> Row:
        """Whom an email address or a number belongs to."""
        await self._may_search(who)
        pay_id = read_pay_id(to)
        async with self.transaction() as tx:
            if pay_id and is_shop(pay_id):
                shop = await tx.merchants.by_pay_id(pay_id)
                if shop is None:
                    raise invalid("no_such_shop", "No shop uses this number.", "to")
                return {"kind": "shop", "pay_id": pay_id, "name": shop.name, "about": shop.category}
            person = await self._person(tx, who, to)
        return {"kind": "person", "pay_id": person.pay_id, "name": person.full_name, "about": ""}

    async def read_code(self, who: Principal, text: str) -> Row:
        """What a scanned code asks for. Nothing is paid here."""
        code = read_code(text)
        if code.kind != "payment":
            return {**await self.find(who, code.id), "amount": code.amount}
        await self._may_search(who)
        found = await self.queries.payment_for_payer(code.id)
        if found is None:
            raise not_found("payment")
        return {
            "kind": "payment",
            "reference": code.id,
            "name": found["merchant"],
            "about": found["category"],
            "amount": found["amount"],
        }

    async def transfer(
        self, who: Principal, to: str, amount: int, note: str, pin: str, key: str
    ) -> Row:
        check_amount(amount)

        async def action(tx: UnitOfWork) -> Row:
            receiver = await self._person(tx, who, to)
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

        request = {"transfer": amount, "to": to, "note": note}
        try:
            await self.pins.approve(who, pin)
            reply = await once(self.transaction, who.account_id, key, request, action)
        except Refused as refusal:
            self.events("transfer", refusal.code, account_id=who.account_id)
            raise
        self.events("transfer", "ok", account_id=who.account_id)
        return reply
