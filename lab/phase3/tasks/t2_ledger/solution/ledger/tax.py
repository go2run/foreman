"""Progressive income tax."""
from decimal import Decimal

from .money import Money

# (upper bound of the bracket, rate); None means no upper bound
BRACKETS = [
    (Decimal("10000"), Decimal("0.00")),
    (Decimal("40000"), Decimal("0.10")),
    (None, Decimal("0.20")),
]


def income_tax(income):
    """Tax owed on `income` (a Money), see SPEC.md."""
    amount = income.amount
    if amount <= 0:
        return Money(0, income.currency)
    tax = Decimal(0)
    lower = Decimal(0)
    for upper, rate in BRACKETS:
        if upper is None or amount <= upper:
            tax += (amount - lower) * rate
            break
        tax += (upper - lower) * rate
        lower = upper
    return Money(tax, income.currency)
