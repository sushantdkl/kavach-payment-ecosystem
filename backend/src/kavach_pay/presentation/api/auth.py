import uuid

from fastapi import APIRouter, Request

from ...domain.accounts import GRANTS
from ..dependencies import Address, Use, Who
from ..schemas import (
    Device,
    IdentityOut,
    Login,
    NewPin,
    PasswordChange,
    PinLogin,
    Proof,
    Recovery,
    Refresh,
    RegisteredOut,
    Registration,
    TokensOut,
)

router = APIRouter(tags=["accounts"])


@router.post("/v1/auth/register", status_code=201)
async def register(body: Registration, use: Use, address: Address) -> RegisteredOut:
    password, pin = body.password.get_secret_value(), body.pin and body.pin.get_secret_value()
    account_id, code = await use.auth.register(body.email, body.full_name, password, address, pin)
    return RegisteredOut(
        account_id=account_id, email=body.email, full_name=body.full_name, recovery_code=code
    )


@router.post("/v1/auth/login")
async def login(body: Login, request: Request, use: Use, address: Address) -> TokensOut:
    agent = request.headers.get("user-agent", "")
    tokens = await use.auth.login(body.email, body.password.get_secret_value(), address, agent)
    return TokensOut(**vars(tokens))


@router.post("/v1/auth/login-pin")
async def login_with_pin(body: PinLogin, request: Request, use: Use, address: Address) -> TokensOut:
    agent = request.headers.get("user-agent", "")
    device, pin = body.device_token.get_secret_value(), body.pin.get_secret_value()
    return TokensOut(**vars(await use.auth.login_with_pin(device, pin, address, agent)))


@router.post("/v1/auth/recover", status_code=204)
async def recover(body: Recovery, use: Use, address: Address) -> None:
    code, password = body.code.get_secret_value(), body.password.get_secret_value()
    await use.auth.recover(body.email, code, password, address)


@router.get("/v1/auth/security")
async def security(who: Who, use: Use) -> dict:
    return await use.auth.security(who)


@router.put("/v1/auth/pin", status_code=204)
async def set_pin(body: NewPin, who: Who, use: Use) -> None:
    await use.auth.set_pin(who, body.password.get_secret_value(), body.pin.get_secret_value())


@router.post("/v1/auth/recovery-code")
async def new_recovery_code(body: Proof, who: Who, use: Use) -> dict:
    code = await use.auth.new_recovery_code(who, body.password.get_secret_value())
    return {"recovery_code": code}


@router.post("/v1/auth/devices", status_code=201)
async def trust_device(body: Proof, who: Who, use: Use) -> dict:
    return {"device_token": await use.auth.trust_device(who, body.password.get_secret_value())}


@router.post("/v1/auth/devices/forget", status_code=204)
async def forget_device(body: Device, use: Use) -> None:
    await use.auth.forget_device(body.device_token.get_secret_value())


@router.post("/v1/auth/refresh")
async def refresh(body: Refresh, use: Use) -> TokensOut:
    return TokensOut(**vars(await use.auth.refresh(body.refresh_token.get_secret_value())))


@router.get("/v1/auth/validate")
async def validate(who: Who) -> IdentityOut:
    return IdentityOut(
        account_id=who.account_id,
        email=who.email,
        full_name=who.full_name,
        session_id=who.session_id,
        session_expires_at=who.session_expires_at,
        role=who.role,
        permissions=sorted(GRANTS[who.role]),
    )


@router.post("/v1/auth/logout", status_code=204)
async def logout(who: Who, use: Use) -> None:
    await use.auth.logout(who)


@router.post("/v1/auth/logout-everywhere", status_code=204)
async def logout_everywhere(who: Who, use: Use) -> None:
    await use.auth.logout_everywhere(who)


@router.post("/v1/auth/password", status_code=204)
async def change_password(body: PasswordChange, who: Who, use: Use) -> None:
    current, new = body.current.get_secret_value(), body.new.get_secret_value()
    await use.auth.change_password(who, current, new)


@router.get("/v1/auth/sessions")
async def sessions(who: Who, use: Use) -> list[dict]:
    rows = await use.auth.sessions(who)
    return [{**row, "current": row["id"] == who.session_id} for row in rows]


@router.delete("/v1/auth/sessions/{session_id}", status_code=204)
async def end_session(session_id: uuid.UUID, who: Who, use: Use) -> None:
    await use.auth.end_session(who, session_id)


@router.get("/.well-known/jwks.json")
async def jwks(use: Use) -> dict:
    return use.keys.jwks()
