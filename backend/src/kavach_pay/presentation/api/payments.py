from fastapi import APIRouter

from ...domain.errors import not_found
from ..dependencies import Key, Use, Who
from ..schemas import PayId, Payment, ShopPayment

router = APIRouter(tags=["payments"])


@router.get("/v1/payments/{reference}")
async def payment(reference: str, who: Who, use: Use) -> dict:
    row = await use.queries.payment_for_payer(reference)
    if row is None:
        raise not_found("payment")
    return row


@router.post("/v1/payments/{reference}/pay", status_code=201)
async def pay(reference: str, body: Payment, who: Who, use: Use, key: Key) -> dict:
    pin = body.pin.get_secret_value()
    return await use.payments.pay(who, reference, body.amount, pin, key)


@router.post("/v1/shops/{pay_id}/payments", status_code=201)
async def pay_shop(pay_id: PayId, body: ShopPayment, who: Who, use: Use, key: Key) -> dict:
    pin = body.pin.get_secret_value()
    return await use.payments.pay_shop(who, pay_id, body.amount, body.note, pin, key)
