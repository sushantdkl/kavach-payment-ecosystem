import uuid
from datetime import UTC, datetime, timedelta

import pytest

from kavach_pay.domain.accounts import GRANTS, Permission, Role
from kavach_pay.domain.errors import Refused
from kavach_pay.domain.ledger import Entry, LedgerAccount, Movement, Posting, move
from kavach_pay.domain.merchants import Merchant, MerchantStatus
from kavach_pay.domain.money import MAX_AMOUNT, check_amount, rupees
from kavach_pay.domain.payments import Payment, State

NOW = datetime(2026, 12, 15, tzinfo=UTC)


def account(balance, **extra):
    return LedgerAccount(uuid.uuid4(), balance, **extra)


def payment(**changes):
    values = {
        "id": uuid.uuid4(),
        "reference": "pay_1",
        "merchant_id": uuid.uuid4(),
        "amount": 500,
        "description": "Tea",
        "state": State.CREATED,
        "expires_at": NOW + timedelta(minutes=5),
    }
    return Payment(**{**values, **changes})


def test_a_movement_adds_up_to_zero_and_keeps_both_balances_right():
    posting = move(Movement.TRANSFER, uuid.uuid4(), account(1000), account(50), 300)
    assert [(e.amount, e.balance_after) for e in posting.entries] == [(-300, 700), (300, 350)]


def test_the_whole_balance_can_be_spent_but_not_one_paisa_more():
    source, target = account(1000), account(0)
    move(Movement.TRANSFER, uuid.uuid4(), source, target, 1000)
    with pytest.raises(Refused, match="not_enough_balance"):
        move(Movement.TRANSFER, uuid.uuid4(), source, target, 1001)


def test_only_the_funding_account_may_go_negative():
    posting = move(Movement.TOP_UP, uuid.uuid4(), account(0, may_go_negative=True), account(0), 5)
    assert posting.entries[0].balance_after == -5


def test_impossible_postings_cannot_be_built():
    same = account(10)
    with pytest.raises(ValueError, match="different accounts"):
        move(Movement.TRANSFER, uuid.uuid4(), same, same, 5)
    for amount in (0, -5):
        with pytest.raises(ValueError, match="above zero"):
            move(Movement.TRANSFER, uuid.uuid4(), same, account(0), amount)
    entries = (Entry(uuid.uuid4(), 5, 5), Entry(uuid.uuid4(), -4, 0))
    with pytest.raises(ValueError, match="add up to zero"):
        Posting(Movement.TRANSFER, uuid.uuid4(), entries)


def test_amounts():
    assert check_amount(1) == 1
    for bad in (0, -1, MAX_AMOUNT + 1):
        with pytest.raises(Refused):
            check_amount(bad)
    for wrong in (1.5, 1.0, "1", True):
        with pytest.raises(TypeError):
            check_amount(wrong)
    assert rupees(1_234_567_05) == "1,234,567.05" and rupees(-5) == "-0.05"


def test_expiry_is_exact():
    p = payment()
    assert p.state_at(p.expires_at - timedelta(microseconds=1)) is State.CREATED
    assert p.state_at(p.expires_at) is State.EXPIRED
    assert payment(state=State.COMPLETED).state_at(p.expires_at) is State.COMPLETED


@pytest.mark.parametrize("state", [State.COMPLETED, State.CANCELLED])
def test_a_finished_payment_cannot_be_paid_or_cancelled(state):
    p = payment(state=state)
    with pytest.raises(Refused, match=f"payment_{state}"):
        p.check_payable(NOW, uuid.uuid4(), uuid.uuid4())
    with pytest.raises(Refused):
        p.check_cancellable(NOW)


def test_refunds_never_exceed_the_payment():
    p = payment(state=State.COMPLETED, refunded=400)
    p.check_refund(100)
    with pytest.raises(Refused, match="refund_too_large"):
        p.check_refund(101)
    with pytest.raises(Refused, match="not_paid"):
        payment().check_refund(1)


def test_merchant_decisions():
    shop = Merchant(
        uuid.uuid4(), uuid.uuid4(), "Shop", "Food", MerchantStatus.PENDING, "KM0123456789"
    )
    shop.check_change(MerchantStatus.APPROVED)
    with pytest.raises(Refused):
        shop.check_change(MerchantStatus.SUSPENDED)
    with pytest.raises(Refused):
        shop.check_trading()


def test_roles_hold_only_what_they_need():
    assert GRANTS[Role.CUSTOMER] == frozenset()
    assert Permission.CHANGE_ROLES not in GRANTS[Role.OPERATOR]
    assert Permission.OPERATE_KAVACH not in GRANTS[Role.VIEWER]
    assert GRANTS[Role.ADMINISTRATOR] == frozenset(Permission)
