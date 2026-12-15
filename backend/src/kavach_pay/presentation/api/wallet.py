import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from ...domain.errors import not_found
from ...domain.money import MAX_TOP_UP
from ..dependencies import Key, Use, Who
from ..schemas import Email, Page, TopUp, Transfer

router = APIRouter(tags=["wallet"])
Kind = Literal["top_up", "transfer", "payment", "refund"]


@router.get("/v1/wallet")
async def wallet(who: Who, use: Use) -> dict:
    row = await use.queries.wallet(who.account_id)
    left = max(MAX_TOP_UP - row["topped_up_today"], 0)
    return {"balance": row["balance"], "top_up_left_today": left}


@router.post("/v1/wallet/top-ups", status_code=201)
async def top_up(body: TopUp, who: Who, use: Use, key: Key) -> dict:
    return await use.wallet.top_up(who, body.amount, key)


@router.get("/v1/recipients")
async def recipient(email: Annotated[Email, Query(max_length=254)], who: Who, use: Use) -> dict:
    return await use.wallet.find_recipient(who, email)


@router.post("/v1/transfers", status_code=201)
async def transfer(body: Transfer, who: Who, use: Use, key: Key) -> dict:
    return await use.wallet.transfer(who, body.email, body.amount, body.note, key)


@router.get("/v1/transactions")
async def transactions(
    who: Who,
    use: Use,
    before: int | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    kind: Kind | None = None,
) -> Page:
    rows = await use.queries.transactions(who.account_id, before, limit, kind)
    following = str(rows[-1]["position"]) if len(rows) == limit else None
    return Page(items=rows, next=following)


@router.get("/v1/transactions/{transaction_id}")
async def transaction(transaction_id: uuid.UUID, who: Who, use: Use) -> dict:
    row = await use.queries.transaction(who.account_id, transaction_id)
    if row is None:
        raise not_found("transaction")
    return row
