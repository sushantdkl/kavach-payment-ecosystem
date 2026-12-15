import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from ...domain.errors import not_found
from ..dependencies import AnyShop, Key, OwnShop, Use, Who
from ..schemas import NewKey, NewMerchant, NewWebhook, Page, PaymentRequest, RefundRequest

router = APIRouter(prefix="/v1/merchant", tags=["merchants"])
PaymentState = Literal["created", "completed", "cancelled", "expired"]


@router.post("", status_code=201)
async def open_shop(body: NewMerchant, who: Who, use: Use) -> dict:
    return await use.queries.merchant(await use.merchants.open(who, body.name, body.category))


@router.get("")
async def profile(shop: AnyShop, use: Use) -> dict:
    return await use.queries.merchant(shop.merchant.id)


@router.post("/payments", status_code=201)
async def request_payment(body: PaymentRequest, shop: AnyShop, use: Use, key: Key) -> dict:
    return await use.payments.request(
        shop.merchant, body.amount, body.description, body.order_ref, body.expires_in_minutes, key
    )


@router.get("/payments")
async def payments(
    shop: AnyShop,
    use: Use,
    before: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    state: PaymentState | None = None,
) -> Page:
    rows = await use.queries.merchant_payments(shop.merchant.id, before, limit, state)
    following = rows[-1]["created_at"].isoformat() if len(rows) == limit else None
    return Page(items=rows, next=following)


@router.get("/payments/{reference}")
async def payment(reference: str, shop: AnyShop, use: Use) -> dict:
    row = await use.queries.merchant_payment(shop.merchant.id, reference)
    if row is None:
        raise not_found("payment")
    return row


@router.post("/payments/{reference}/cancel", status_code=204)
async def cancel(reference: str, shop: AnyShop, use: Use) -> None:
    await use.payments.cancel(shop.merchant, reference)


@router.post("/payments/{reference}/refunds", status_code=201)
async def refund(reference: str, body: RefundRequest, shop: AnyShop, use: Use, key: Key) -> dict:
    by = shop.who.account_id if shop.who else None
    return await use.payments.refund(shop.merchant, reference, body.amount, body.reason, key, by)


@router.get("/report")
async def report(
    shop: AnyShop, use: Use, days: Annotated[int, Query(ge=1, le=366)] = 30
) -> list[dict]:
    return await use.queries.merchant_report(shop.merchant.id, days)


@router.get("/keys")
async def keys(shop: OwnShop, use: Use) -> list[dict]:
    return await use.queries.api_keys(shop.merchant.id)


@router.post("/keys", status_code=201)
async def add_key(body: NewKey, shop: OwnShop, use: Use) -> dict:
    return await use.merchants.add_key(shop.who, shop.merchant, body.name)


@router.delete("/keys/{key_id}", status_code=204)
async def revoke_key(key_id: uuid.UUID, shop: OwnShop, use: Use) -> None:
    await use.merchants.revoke_key(shop.who, shop.merchant, key_id)


@router.get("/webhooks")
async def webhooks(shop: OwnShop, use: Use) -> dict:
    return await use.queries.webhooks(shop.merchant.id)


@router.post("/webhooks", status_code=201)
async def add_webhook(body: NewWebhook, shop: OwnShop, use: Use) -> dict:
    return await use.merchants.add_webhook(shop.who, shop.merchant, body.url)


@router.delete("/webhooks/{webhook_id}", status_code=204)
async def remove_webhook(webhook_id: uuid.UUID, shop: OwnShop, use: Use) -> None:
    await use.merchants.remove_webhook(shop.who, shop.merchant, webhook_id)
