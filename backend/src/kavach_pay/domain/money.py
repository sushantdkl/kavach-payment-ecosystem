"""Money is a whole number of paisa. 100 paisa = 1 Nepalese rupee. Never a float."""

from .errors import invalid

MAX_AMOUNT = 10_000_000_00  # one crore rupees, far below the limit of a 64-bit integer
MAX_TOP_UP = 100_000_00


def check_amount(amount: int, maximum: int = MAX_AMOUNT) -> int:
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError("an amount must be a whole number of paisa")
    if amount <= 0:
        raise invalid("bad_amount", "Enter an amount above zero.", "amount")
    if amount > maximum:
        raise invalid("bad_amount", f"The most you can enter is {rupees(maximum)}.", "amount")
    return amount


def rupees(amount: int) -> str:
    sign = "-" if amount < 0 else ""
    whole, part = divmod(abs(amount), 100)
    return f"{sign}{whole:,}.{part:02d}"
