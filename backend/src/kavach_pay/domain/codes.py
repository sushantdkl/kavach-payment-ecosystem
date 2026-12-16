"""Numbers for receiving money, and the QR codes that carry them.

A code is a link to this website, so an ordinary phone camera can open it too:

    /to/KP0123456789?amount=25000          a person, with or without an amount in paisa
    /to/KM0123456789                       a shop's own code
    /pay/pay_0123456789abcdef01234567      one payment that a shop asked for

Only the path is read. The address in front of it is never opened.
"""

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from .errors import invalid
from .money import check_amount

PAY_ID = re.compile(r"K[PM][0-9]{10}")
REFERENCE = re.compile(r"pay_[0-9a-f]{24}")
EMV_START = "000201"  # every bank and wallet code of the EMV standard starts like this


@dataclass(frozen=True)
class Code:
    kind: str  # person, shop or payment
    id: str
    amount: int | None = None


def read_pay_id(text: str) -> str | None:
    """As people type it: "kp 0123 456 789"."""
    compact = re.sub(r"[\s-]", "", text).upper()
    return compact if PAY_ID.fullmatch(compact) else None


def is_shop(pay_id: str) -> bool:
    return pay_id.startswith("KM")


def _read_amount(asked: list[str]) -> int | None:
    if not asked:
        return None
    if len(asked) != 1 or not re.fullmatch(r"[0-9]{1,12}", asked[0]):
        raise invalid("bad_code", "The amount in this code is not valid.")
    return check_amount(int(asked[0]))


def read_code(text: str) -> Code:
    text = text.strip()
    if pay_id := read_pay_id(text):
        return Code("shop" if is_shop(pay_id) else "person", pay_id)
    if REFERENCE.fullmatch(text):
        return Code("payment", text)
    if text.startswith(EMV_START):
        message = "This code belongs to a bank or another wallet. Kavach Pay cannot pay it."
        raise invalid("other_network", message)
    refused = invalid("not_our_code", "This is not a Kavach Pay code.")
    try:
        link = urlsplit(text)
        asked = parse_qs(link.query, keep_blank_values=True).get("amount", [])
    except ValueError:
        raise refused from None
    place, _, name = link.path.strip("/").partition("/")
    if link.scheme in {"http", "https"}:
        if place == "pay" and REFERENCE.fullmatch(name):
            return Code("payment", name)
        if place == "to" and PAY_ID.fullmatch(name):
            return Code("shop" if is_shop(name) else "person", name, _read_amount(asked))
    raise refused
