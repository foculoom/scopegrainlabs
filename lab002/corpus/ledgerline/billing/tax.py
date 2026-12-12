"""US sales tax lookup by state for invoice totals."""
from decimal import Decimal, ROUND_HALF_UP

STATE_RATES = {
    "CA": Decimal("0.0725"),
    "NY": Decimal("0.04"),
    "TX": Decimal("0.0625"),
    "WA": Decimal("0.065"),
    "OR": Decimal("0"),
}
EXEMPT_CATEGORIES = {"nonprofit", "government"}


def tax_rate(state, category=None):
    if category in EXEMPT_CATEGORIES:
        return Decimal("0")
    try:
        return STATE_RATES[state]
    except KeyError:
        raise ValueError("no sales tax rate configured for state " + state)


def tax_for(subtotal, state, category=None):
    rate = tax_rate(state, category)
    return (subtotal * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
