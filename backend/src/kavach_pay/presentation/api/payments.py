from fastapi import APIRouter

from ...domain.errors import not_found
from ..dependencies import Key, Use, Who

router = APIRouter(tags=["payments"])


@router.get("/v1/payments/{reference}")
async def payment(reference: str, who: Who, use: Use) -> dict:
    row = await use.queries.payment_for_payer(reference)
    if row is None:
        raise not_found("payment")
    return row


@router.post("/v1/payments/{reference}/pay", status_code=201)
async def pay(reference: str, who: Who, use: Use, key: Key) -> dict:
    return await use.payments.pay(who, reference, key)
