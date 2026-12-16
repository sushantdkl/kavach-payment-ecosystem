"""Who people are, what staff may do, and which passwords are acceptable."""

import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .errors import forbidden, invalid

MIN_PASSWORD = 6  # chosen for the sandbox; NIST SP 800-63B-4 asks for 15, see ADR 0005
MAX_PASSWORD = 128


class Role(StrEnum):
    CUSTOMER = "customer"
    VIEWER = "viewer"
    OPERATOR = "operator"
    FINANCE = "finance"
    ADMINISTRATOR = "administrator"


class Permission(StrEnum):
    SEE = "see"
    FREEZE = "freeze"
    DECIDE_MERCHANT = "decide_merchant"
    CHECK_LEDGER = "check_ledger"
    CHANGE_ROLES = "change_roles"
    SEE_KAVACH = "see_kavach"
    OPERATE_KAVACH = "operate_kavach"


GRANTS: dict[Role, frozenset[Permission]] = {
    Role.CUSTOMER: frozenset(),
    Role.VIEWER: frozenset({Permission.SEE, Permission.SEE_KAVACH}),
    Role.OPERATOR: frozenset(
        {
            Permission.SEE,
            Permission.FREEZE,
            Permission.DECIDE_MERCHANT,
            Permission.SEE_KAVACH,
            Permission.OPERATE_KAVACH,
        }
    ),
    Role.FINANCE: frozenset({Permission.SEE, Permission.CHECK_LEDGER}),
    Role.ADMINISTRATOR: frozenset(Permission),
}


@dataclass(frozen=True)
class Account:
    id: uuid.UUID
    email: str
    full_name: str
    status: str
    role: Role
    password_hash: str
    pay_id: str

    @property
    def active(self) -> bool:
        return self.status == "active"


@dataclass(frozen=True)
class Principal:
    """The signed-in person, checked against the database on this request."""

    account_id: uuid.UUID
    session_id: uuid.UUID
    email: str
    full_name: str
    role: Role
    session_expires_at: datetime

    def require(self, permission: Permission) -> None:
        if permission not in GRANTS[self.role]:
            raise forbidden("not_allowed", "Your role does not allow this.")


def normalise_password(password: str) -> str:
    """The same characters typed on different keyboards must give the same password."""
    return unicodedata.normalize("NFKC", password)


def check_new_password(password: str, email: str, common: frozenset[str]) -> None:
    """Length and guessability only. There are no composition rules."""
    password = normalise_password(password)
    lowered = password.casefold()
    problem = None
    if len(password) < MIN_PASSWORD:
        problem = f"Use {MIN_PASSWORD} letters or numbers, or more."
    elif len(password) > MAX_PASSWORD:
        problem = f"Use {MAX_PASSWORD} characters or fewer."
    elif lowered in common or len(set(lowered)) < 3:
        problem = "This password is too easy to guess. Try another one."
    elif lowered in {email.casefold(), email.casefold().split("@")[0]}:
        problem = "Your password cannot be your email address."
    if problem:
        raise invalid("weak_password", problem, "password")
