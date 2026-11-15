"""Invoices made of lines."""
from decimal import Decimal

from .money import Money, to_cents


class Line:
    def __init__(self, sku, qty, unit_price, discount_pct=0):
        if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            raise ValueError("qty must be a positive integer")
        d = Decimal(str(discount_pct))
        if d < 0 or d > 100:
            raise ValueError("discount_pct must be between 0 and 100")
        self.sku = sku
        self.qty = qty
        self.unit_price = unit_price
        self.discount_pct = d

    def net(self):
        gross = self.unit_price.amount * self.qty * (1 - self.discount_pct / 100)
        return Money(to_cents(gross), self.unit_price.currency)


class Invoice:
    def __init__(self, customer, date, currency="USD", lines=None):
        self.customer = customer
        self.date = date
        self.currency = currency
        self.lines = list(lines) if lines else []

    def add_line(self, sku, qty, unit_price, discount_pct=0):
        if not isinstance(unit_price, Money):
            unit_price = Money(unit_price, self.currency)
        if unit_price.currency != self.currency:
            raise ValueError("line currency differs from invoice currency")
        line = Line(sku, qty, unit_price, discount_pct)
        self.lines.append(line)
        return line

    def subtotal(self):
        return sum((l.net() for l in self.lines), Money(0, self.currency))

    def tax(self, rate):
        return self.subtotal() * rate

    def total(self, rate=0):
        return self.subtotal() + self.tax(rate)
