"""Mid period plan changes: credit unused time on the old plan."""
from decimal import Decimal, ROUND_DOWN


def compute_proration_credit(old_price, period_start, period_end, changed_at):
    """Credit for the unused fraction of the period, rounded down to the cent."""
    total = (period_end - period_start).total_seconds()
    unused = (period_end - changed_at).total_seconds()
    if total <= 0 or unused <= 0:
        return Decimal("0.00")
    fraction = Decimal(unused) / Decimal(total)
    return (old_price * fraction).quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def compute_upgrade_charge(new_price, period_start, period_end, changed_at):
    total = (period_end - period_start).total_seconds()
    remaining = (period_end - changed_at).total_seconds()
    fraction = Decimal(max(remaining, 0)) / Decimal(total)
    return (new_price * fraction).quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def plan_change_lines(old_price, new_price, period_start, period_end, changed_at):
    credit = compute_proration_credit(old_price, period_start, period_end, changed_at)
    charge = compute_upgrade_charge(new_price, period_start, period_end, changed_at)
    return [
        ("Unused time on previous plan", -credit),
        ("Remaining time on new plan", charge),
    ]
