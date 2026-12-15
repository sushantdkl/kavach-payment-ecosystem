"""How a route finds the application's services and learns who is calling."""

import ipaddress
from dataclasses import dataclass
from typing import Annotated, Protocol

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..application.ports import Queries
from ..application.use_cases.administration import Administration
from ..application.use_cases.auth import Auth
from ..application.use_cases.merchants import Merchants
from ..application.use_cases.payments import Payments
from ..application.use_cases.wallet import Wallet
from ..domain.accounts import Principal
from ..domain.errors import Kind, Refused
from ..domain.merchants import Merchant


class KeySet(Protocol):
    def jwks(self) -> dict: ...


@dataclass
class Services:
    auth: Auth
    wallet: Wallet
    payments: Payments
    merchants: Merchants
    administration: Administration
    queries: Queries
    keys: KeySet
    trust_forwarded_for: bool


def services(request: Request) -> Services:
    return request.app.state.services


Use = Annotated[Services, Depends(services)]
bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


async def signed_in(use: Use, credentials: Credentials) -> Principal:
    return await use.auth.identify(credentials.credentials if credentials else "")


Who = Annotated[Principal, Depends(signed_in)]


@dataclass(frozen=True)
class Shop:
    merchant: Merchant
    who: Principal | None  # None when the caller is the merchant's own software


async def shop(use: Use, credentials: Credentials) -> Shop:
    """A merchant's owner, or software holding one of the merchant's API keys."""
    token = credentials.credentials if credentials else ""
    if token.startswith("kp_sandbox_"):
        return Shop(await use.merchants.by_api_key(token), None)
    who = await use.auth.identify(token)
    return Shop(await use.merchants.owned_by(who), who)


async def shop_owner(shop: Annotated[Shop, Depends(shop)]) -> Shop:
    if shop.who is None:
        # A leaked key must not be able to create more keys.
        raise Refused(Kind.FORBIDDEN, "owner_only", "Sign in as the shop's owner to do this.")
    return shop


AnyShop = Annotated[Shop, Depends(shop)]
OwnShop = Annotated[Shop, Depends(shop_owner)]


def idempotency_key(idempotency_key: Annotated[str | None, Header(max_length=100)] = None) -> str:
    if not idempotency_key:
        message = "Send an Idempotency-Key header, so that a retry cannot repeat this."
        raise Refused(Kind.INVALID, "idempotency_key", message)
    return idempotency_key


Key = Annotated[str, Depends(idempotency_key)]


def client_address(request: Request, use: Use) -> str:
    raw = request.client.host if request.client else "unknown"
    if use.trust_forwarded_for and (header := request.headers.get("x-forwarded-for")):
        # The last entry was added by our own gateway. Earlier ones can be invented by the client.
        raw = header.split(",")[-1].strip()
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return "unknown"
    if address.version == 6:
        # One subscriber usually controls a whole /64.
        return str(ipaddress.ip_network((int(address) >> 64 << 64, 64)))
    return str(address)


Address = Annotated[str, Depends(client_address)]
