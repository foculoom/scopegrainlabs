"""Money amounts in minor units and display rounding."""
from decimal import Decimal, ROUND_HALF_EVEN

MINOR_UNITS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def to_minor(amount, currency):
    digits = MINOR_UNITS[currency]
    quantum = Decimal(1).scaleb(-digits)
    return int((Decimal(amount).quantize(quantum, rounding=ROUND_HALF_EVEN)).scaleb(digits))


def from_minor(minor, currency):
    return Decimal(minor).scaleb(-MINOR_UNITS[currency])


def format_amount(minor, currency):
    value = from_minor(minor, currency)
    digits = MINOR_UNITS[currency]
    return f"{value:,.{digits}f} {currency}"


def split_evenly(minor, parts):
    """Split an amount into parts that differ by at most one minor unit."""
    base, extra = divmod(minor, parts)
    return [base + 1 if i < extra else base for i in range(parts)]
