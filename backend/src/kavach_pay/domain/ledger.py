"""Double entry. Every movement is a set of entries that add up to zero."""

import uuid
from dataclasses import dataclass
from enum import StrEnum

from .errors import conflict


class Movement(StrEnum):
    TOP_UP = "top_up"
    TRANSFER = "transfer"
    PAYMENT = "payment"
    REFUND = "refund"


@dataclass(frozen=True)
class LedgerAccount:
    id: uuid.UUID
    balance: int
    may_go_negative: bool = False  # only the system account that issues sandbox money


@dataclass(frozen=True)
class Entry:
    account_id: uuid.UUID
    amount: int  # positive: money in. negative: money out.
    balance_after: int


@dataclass(frozen=True)
class Posting:
    kind: Movement
    reference: uuid.UUID
    entries: tuple[Entry, ...]
    note: str = ""

    def __post_init__(self) -> None:
        if len(self.entries) < 2 or any(e.amount == 0 for e in self.entries):
            raise ValueError("a posting needs at least two entries, none of them zero")
        if sum(e.amount for e in self.entries) != 0:
            raise ValueError("a posting must add up to zero")


def move(
    kind: Movement,
    reference: uuid.UUID,
    source: LedgerAccount,
    target: LedgerAccount,
    amount: int,
    note: str = "",
) -> Posting:
    if amount <= 0:
        raise ValueError("a movement must be above zero")
    if source.id == target.id:
        raise ValueError("a movement needs two different accounts")
    if source.balance < amount and not source.may_go_negative:
        raise conflict("not_enough_balance", "There is not enough balance for this.", "amount")
    return Posting(
        kind,
        reference,
        (
            Entry(source.id, -amount, source.balance - amount),
            Entry(target.id, amount, target.balance + amount),
        ),
        note,
    )
