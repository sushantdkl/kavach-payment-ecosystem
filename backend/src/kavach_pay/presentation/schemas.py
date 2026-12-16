"""What requests and replies look like. Amounts are whole paisa, never decimals."""

import unicodedata
import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import Path
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr, StrictInt

from ..domain.accounts import Role
from ..domain.codes import PAY_ID
from ..domain.merchants import MerchantStatus
from ..domain.money import MAX_AMOUNT


def _clean_email(value: str) -> str:
    if not value.isascii():
        raise ValueError("Use an email address with plain letters.")
    return value.lower()


def _clean_text(value: str) -> str:
    value = " ".join(value.split())
    if any(unicodedata.category(c) in {"Cc", "Cs", "Co", "Cn"} for c in value):
        raise ValueError("Use plain text.")
    return value


def _not_empty(value: str) -> str:
    if not value:
        raise ValueError("This cannot be empty.")
    return value


Email = Annotated[EmailStr, AfterValidator(_clean_email)]
Password = Annotated[SecretStr, Field(max_length=1024)]
Pin = Annotated[SecretStr, Field(min_length=4, max_length=4)]
DeviceToken = Annotated[SecretStr, Field(min_length=20, max_length=200)]
PayId = Annotated[str, Path(pattern=f"^{PAY_ID.pattern}$")]
Amount = Annotated[StrictInt, Field(le=MAX_AMOUNT)]
Note = Annotated[str, Field(max_length=140), AfterValidator(_clean_text)]


Text = Annotated[str, AfterValidator(_clean_text), AfterValidator(_not_empty)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registration(Body):
    email: Email
    full_name: Text = Field(max_length=100)
    password: Password
    pin: Pin | None = None


class Login(Body):
    email: Email
    password: Password


class Refresh(Body):
    refresh_token: SecretStr = Field(min_length=20, max_length=200)


class PasswordChange(Body):
    current: Password
    new: Password


class NewPin(Body):
    password: Password
    pin: Pin


class Proof(Body):
    password: Password


class Device(Body):
    device_token: DeviceToken


class PinLogin(Device):
    pin: Pin


class Recovery(Body):
    email: Email
    code: SecretStr = Field(max_length=60)
    password: Password


class TopUp(Body):
    amount: Amount


class Transfer(Body):
    to: Text = Field(max_length=254)  # an email address, or a number such as KP0123456789
    amount: Amount
    note: Note = ""
    pin: Pin


class CodeText(Body):
    text: str = Field(min_length=1, max_length=1000)


class ShopPayment(Body):
    amount: Amount
    note: Note = ""
    pin: Pin


class Payment(Body):
    amount: Amount
    pin: Pin


class NewMerchant(Body):
    name: Text = Field(max_length=80)
    category: Text = Field(max_length=40)


class PaymentRequest(Body):
    amount: Amount
    description: Text = Field(max_length=140)
    order_ref: Annotated[str, Field(max_length=64), AfterValidator(_clean_text)] = ""
    expires_in_minutes: StrictInt = Field(60, ge=5, le=10_080)


class RefundRequest(Body):
    amount: Amount
    reason: Note = ""


class NewKey(Body):
    name: Text = Field(max_length=60)


class NewWebhook(Body):
    url: str = Field(max_length=300)


class AccountStatus(Body):
    frozen: bool


class RoleChange(Body):
    role: Role


class MerchantDecision(Body):
    status: MerchantStatus


class AccountOut(BaseModel):
    account_id: uuid.UUID
    email: str
    full_name: str


class RegisteredOut(AccountOut):
    recovery_code: str  # shown once; only its hash is stored


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"  # noqa: S105 - the scheme name, not a secret
    expires_in: int


class IdentityOut(AccountOut):
    session_id: uuid.UUID
    session_expires_at: datetime
    role: Role
    permissions: list[str]


class Page(BaseModel):
    items: list[dict[str, Any]]
    next: str | None = None  # send as `before` to get the next page
