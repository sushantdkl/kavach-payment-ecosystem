"""Asking for a payment, paying it, cancelling it and giving the money back."""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta

from ...domain.accounts import Principal
from ...domain.errors import Refused, conflict, not_found
from ...domain.ledger import Movement, move
from ...domain.merchants import Merchant
from ...domain.money import check_amount
from ...domain.payments import Payment, State
from ..idempotency import once
from ..ports import Clock, Events, Row, Secrets, Transaction, UnitOfWork
from .pins import Pins


@dataclass
class Payments:
    transaction: Transaction
    secrets: Secrets
    events: Events
    now: Clock
    pins: Pins

    async def request(
        self,
        merchant: Merchant,
        amount: int,
        description: str,
        order_ref: str,
        minutes: int,
        key: str,
        by: uuid.UUID | None = None,
    ) -> Row:
        merchant.check_trading()
        check_amount(amount)
        payment = Payment(
            id=uuid.uuid4(),
            reference=self.secrets.reference("pay"),
            merchant_id=merchant.id,
            amount=amount,
            description=description,
            state=State.CREATED,
            expires_at=self.now() + timedelta(minutes=minutes),
        )

        async def action(tx: UnitOfWork) -> Row:
            await tx.payments.add(payment, order_ref, by)
            return {
                "reference": payment.reference,
                "amount": amount,
                "description": description,
                "order_ref": order_ref,
                "state": payment.state,
                "expires_at": payment.expires_at.isoformat(),
            }

        wanted = {"payment": amount, "for": description, "order": order_ref, "minutes": minutes}
        reply = await once(self.transaction, merchant.id, key, wanted, action)
        self.events("payment_requested", "ok", merchant_id=merchant.id)
        return reply

    async def pay(self, who: Principal, reference: str, amount: int, pin: str, key: str) -> Row:
        """`amount` is what the payer was shown. The PIN approves that amount and no other."""

        async def action(tx: UnitOfWork) -> Row:
            # The payment row is locked first, so two payers cannot both pay it.
            payment = await tx.payments.by_reference(reference, lock=True)
            if payment is None:
                raise not_found("payment")
            if payment.amount != amount:
                raise conflict("amount_differs", "The amount is not the one you were shown.")
            merchant = await tx.merchants.by_id(payment.merchant_id)
            assert merchant is not None  # noqa: S101 - guaranteed by a foreign key
            return await self._settle(tx, who, payment, merchant)

        return await self._approved(who, pin, key, {"pay": reference, "amount": amount}, action)

    async def pay_shop(
        self, who: Principal, pay_id: str, amount: int, note: str, pin: str, key: str
    ) -> Row:
        """The shop's own code on the counter: the customer types the amount."""
        check_amount(amount)

        async def action(tx: UnitOfWork) -> Row:
            merchant = await tx.merchants.by_pay_id(pay_id)
            if merchant is None:
                raise not_found("shop")
            payment = Payment(
                id=uuid.uuid4(),
                reference=self.secrets.reference("pay"),
                merchant_id=merchant.id,
                amount=amount,
                description=note or "Paid at the counter",
                state=State.CREATED,
                expires_at=self.now() + timedelta(minutes=5),
            )
            await tx.payments.add(payment, "", who.account_id)
            return await self._settle(tx, who, payment, merchant)

        request = {"pay_shop": pay_id, "amount": amount, "note": note}
        return await self._approved(who, pin, key, request, action)

    async def _settle(
        self, tx: UnitOfWork, who: Principal, payment: Payment, merchant: Merchant
    ) -> Row:
        payment.check_payable(self.now(), who.account_id, merchant.owner_id)
        merchant.check_trading()
        wallet_id = await tx.ledger.wallet_of(who.account_id)
        shop_id = await tx.ledger.merchant_account(merchant.id)
        by_id = {a.id: a for a in await tx.ledger.lock(wallet_id, shop_id)}
        wallet, shop = by_id[wallet_id], by_id[shop_id]
        posting = move(
            Movement.PAYMENT, payment.id, wallet, shop, payment.amount, payment.description
        )
        transaction_id = await tx.ledger.post(posting)
        await tx.payments.complete(payment.id, who.account_id)
        event = {"reference": payment.reference, "amount": payment.amount, "state": "completed"}
        await tx.records.announce(merchant.id, "payment.completed", event)
        return {
            "transaction_id": str(transaction_id),
            "reference": payment.reference,
            "amount": payment.amount,
            "to": merchant.name,
            "balance": wallet.balance - payment.amount,
        }

    async def _approved(
        self,
        who: Principal,
        pin: str,
        key: str,
        request: Row,
        action: Callable[[UnitOfWork], Awaitable[Row]],
    ) -> Row:
        try:
            await self.pins.approve(who, pin)
            reply = await once(self.transaction, who.account_id, key, request, action)
        except Refused as refusal:
            self.events("payment", refusal.code, account_id=who.account_id)
            raise
        self.events("payment", "ok", account_id=who.account_id)
        return reply

    async def _own(self, tx: UnitOfWork, merchant: Merchant, reference: str) -> Payment:
        payment = await tx.payments.by_reference(reference, lock=True)
        if payment is None or payment.merchant_id != merchant.id:
            raise not_found("payment")
        return payment

    async def cancel(self, merchant: Merchant, reference: str) -> None:
        async with self.transaction() as tx:
            payment = await self._own(tx, merchant, reference)
            payment.check_cancellable(self.now())
            await tx.payments.cancel(payment.id)
            event = {"reference": payment.reference, "amount": payment.amount, "state": "cancelled"}
            await tx.records.announce(merchant.id, "payment.cancelled", event)
        self.events("payment_cancelled", "ok", merchant_id=merchant.id)

    async def refund(
        self,
        merchant: Merchant,
        reference: str,
        amount: int,
        reason: str,
        key: str,
        by: uuid.UUID | None = None,
    ) -> Row:
        """A refund is a new movement the other way. The payment's own entries never change."""

        async def action(tx: UnitOfWork) -> Row:
            payment = await self._own(tx, merchant, reference)
            payment.check_refund(amount)
            assert payment.payer_id is not None  # noqa: S101 - a completed payment has a payer
            shop_id = await tx.ledger.merchant_account(merchant.id)
            wallet_id = await tx.ledger.wallet_of(payment.payer_id)
            by_id = {a.id: a for a in await tx.ledger.lock(shop_id, wallet_id)}
            refund_id, note = uuid.uuid4(), reason or payment.description
            shop, wallet = by_id[shop_id], by_id[wallet_id]
            posting = move(Movement.REFUND, refund_id, shop, wallet, amount, note)
            await tx.payments.add_refund(refund_id, payment.id, amount, reason, by)
            await tx.ledger.post(posting)
            refunded = payment.refunded + amount
            actor, target = by or merchant.owner_id, f"payment:{reference}"
            await tx.records.audit(actor, "refund", target, {"amount": amount})
            event = {"reference": reference, "amount": amount, "refunded": refunded}
            await tx.records.announce(merchant.id, "payment.refunded", event)
            return {"refund_id": str(refund_id), "amount": amount, "refunded": refunded}

        request = {"refund": amount, "of": reference, "reason": reason}
        try:
            reply = await once(self.transaction, merchant.id, key, request, action)
        except Refused as refusal:
            self.events("refund", refusal.code, merchant_id=merchant.id)
            raise
        self.events("refund", "ok", merchant_id=merchant.id)
        return reply
