"""A request for payment and its life: created, then completed, cancelled or expired."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .errors import conflict, invalid
from .money import check_amount, rupees


class State(StrEnum):
    CREATED = "created"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True)
class Payment:
    id: uuid.UUID
    reference: str
    merchant_id: uuid.UUID
    amount: int
    description: str
    state: State
    expires_at: datetime
    payer_id: uuid.UUID | None = None
    refunded: int = 0

    def state_at(self, now: datetime) -> State:
        """Expiry is a fact about time, so it needs no background job to become true."""
        if self.state is State.CREATED and now >= self.expires_at:
            return State.EXPIRED
        return self.state

    def _must_be_open(self, now: datetime) -> None:
        state = self.state_at(now)
        if state is not State.CREATED:
            words = {
                State.COMPLETED: "This payment has already been made.",
                State.CANCELLED: "The shop cancelled this payment.",
                State.EXPIRED: "This payment request has expired. Ask the shop for a new one.",
            }
            raise conflict(f"payment_{state}", words[state])

    def check_payable(self, now: datetime, payer_id: uuid.UUID, owner_id: uuid.UUID) -> None:
        self._must_be_open(now)
        if payer_id == owner_id:
            raise conflict("own_shop", "You cannot pay your own shop.")

    def check_cancellable(self, now: datetime) -> None:
        self._must_be_open(now)

    def check_refund(self, amount: int) -> None:
        check_amount(amount)
        if self.state is not State.COMPLETED:
            raise conflict("not_paid", "Only a completed payment can be refunded.")
        left = self.amount - self.refunded
        if amount > left:
            message = f"The most you can refund is {rupees(left)}."
            raise invalid("refund_too_large", message, "amount")
