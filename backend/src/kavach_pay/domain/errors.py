"""Refusals that a person can be told about. The presentation layer chooses HTTP codes by `kind`."""

from enum import Enum


class Kind(Enum):
    INVALID = "invalid"
    UNAUTHENTICATED = "unauthenticated"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    LIMITED = "limited"


class Refused(Exception):
    def __init__(
        self, kind: Kind, code: str, message: str, field: str | None = None, retry_after: int = 0
    ) -> None:
        super().__init__(code)
        self.kind, self.code, self.message = kind, code, message
        self.field, self.retry_after = field, retry_after


def invalid(code: str, message: str, field: str | None = None) -> Refused:
    return Refused(Kind.INVALID, code, message, field)


def conflict(code: str, message: str, field: str | None = None) -> Refused:
    return Refused(Kind.CONFLICT, code, message, field)


def forbidden(code: str, message: str) -> Refused:
    return Refused(Kind.FORBIDDEN, code, message)


def not_found(what: str) -> Refused:
    return Refused(Kind.NOT_FOUND, "not_found", f"We could not find that {what}.")


def session_ended() -> Refused:
    message = "Your session has ended. Sign in again."
    return Refused(Kind.UNAUTHENTICATED, "session_ended", message)
