"""The four-digit PIN: which ones are refused, and when guessing stops."""

from itertools import pairwise

from .errors import Kind, Refused, conflict, forbidden, invalid

PIN_LENGTH = 4
TRIES_BEFORE_LOCK = 5  # in a row; then a pause after every wrong one
TRIES_BEFORE_BLOCK = 10  # in a row; then only the password helps
LOCK_MINUTES = 15


def check_new_pin(pin: str) -> None:
    """Only the choices that a thief would try first are refused."""
    if len(pin) != PIN_LENGTH or not (pin.isascii() and pin.isdigit()):
        raise invalid("bad_pin", f"Use {PIN_LENGTH} digits.", "pin")
    steps = {(int(b) - int(a)) % 10 for a, b in pairwise(pin)}
    in_order = len(steps) == 1 and steps <= {0, 1, 9}  # 1111, 1234 or 4321
    if in_order or pin[:2] == pin[2:]:
        raise invalid("weak_pin", "This MPIN is too easy to guess. Try another one.", "pin")


def no_pin() -> Refused:
    return conflict("no_pin", "Set your MPIN first, under Security.")


def wrong_pin(failures: int) -> Refused:
    if failures >= TRIES_BEFORE_BLOCK:
        return blocked()
    if failures >= TRIES_BEFORE_LOCK:
        return locked(LOCK_MINUTES * 60)
    left = TRIES_BEFORE_LOCK - failures
    tries = "1 try" if left == 1 else f"{left} tries"
    return invalid("wrong_pin", f"This MPIN is not right. You have {tries} left.", "pin")


def locked(seconds: int) -> Refused:
    minutes = max(1, -(-seconds // 60))
    message = f"Too many wrong tries. Wait {minutes} min, or set a new MPIN with your password."
    return Refused(Kind.LIMITED, "pin_locked", message, "pin", seconds)


def blocked() -> Refused:
    return forbidden("pin_blocked", "Your MPIN is blocked. Set a new one with your password.")
