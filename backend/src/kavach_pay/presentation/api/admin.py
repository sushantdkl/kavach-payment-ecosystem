import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from ...domain.errors import not_found
from ...domain.merchants import MerchantStatus
from ..dependencies import Use, Who
from ..schemas import AccountStatus, MerchantDecision, Page, RoleChange

router = APIRouter(prefix="/v1/admin", tags=["administration"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]
Search = Annotated[str, Query(max_length=100)]


def _page(rows: list[dict], limit: int, offset: int) -> Page:
    return Page(items=rows, next=str(offset + limit) if len(rows) == limit else None)


@router.get("/overview")
async def overview(who: Who, use: Use) -> dict:
    return await use.administration.view(who).overview()


@router.get("/report")
async def report(who: Who, use: Use, days: Annotated[int, Query(ge=1, le=366)] = 30) -> list[dict]:
    return await use.administration.view(who).platform_report(days)


@router.get("/customers")
async def customers(
    who: Who, use: Use, search: Search = "", limit: Limit = 25, offset: Offset = 0
) -> Page:
    rows = await use.administration.view(who).customers(search.strip(), limit, offset)
    return _page(rows, limit, offset)


@router.get("/customers/{account_id}")
async def customer(account_id: uuid.UUID, who: Who, use: Use) -> dict:
    row = await use.administration.view(who).customer(account_id)
    if row is None:
        raise not_found("customer")
    return row


@router.put("/customers/{account_id}/status", status_code=204)
async def set_status(account_id: uuid.UUID, body: AccountStatus, who: Who, use: Use) -> None:
    await use.administration.set_frozen(who, account_id, body.frozen)


@router.put("/customers/{account_id}/role", status_code=204)
async def set_role(account_id: uuid.UUID, body: RoleChange, who: Who, use: Use) -> None:
    await use.administration.set_role(who, account_id, body.role)


@router.get("/merchants")
async def merchants(
    who: Who,
    use: Use,
    status: MerchantStatus | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page:
    rows = await use.administration.view(who).merchants(status, limit, offset)
    return _page(rows, limit, offset)


@router.put("/merchants/{merchant_id}/status", status_code=204)
async def decide(merchant_id: uuid.UUID, body: MerchantDecision, who: Who, use: Use) -> None:
    await use.administration.decide_merchant(who, merchant_id, body.status)


@router.get("/payments")
async def payments(
    who: Who,
    use: Use,
    state: Literal["created", "completed", "cancelled", "expired"] | None = None,
    search: Search = "",
    before: datetime | None = None,
    limit: Limit = 25,
) -> Page:
    rows = await use.administration.view(who).payments(state, search.strip(), before, limit)
    following = rows[-1]["created_at"].isoformat() if len(rows) == limit else None
    return Page(items=rows, next=following)


@router.get("/audit")
async def audit(who: Who, use: Use, before: int | None = None, limit: Limit = 50) -> Page:
    rows = await use.administration.view(who).audit_log(before, limit)
    return Page(items=rows, next=str(rows[-1]["id"]) if len(rows) == limit else None)


@router.get("/reconciliations")
async def reconciliations(who: Who, use: Use) -> list[dict]:
    return await use.administration.view(who).reconciliations(20)


@router.post("/reconciliations", status_code=201)
async def reconcile(who: Who, use: Use) -> dict:
    return await use.administration.reconcile(who)
