import datetime
import unittest
from decimal import Decimal

from ledger import Invoice, Money, ParseError, income_tax, monthly_totals, parse_lines, to_cents

D = datetime.date


class PublicLedgerTests(unittest.TestCase):
    def test_money_basic(self):
        self.assertEqual(Money("1.10") + Money("2.20"), Money("3.30"))
        with self.assertRaises(ValueError):
            Money(1, "USD") + Money(1, "EUR")

    def test_to_cents_half_up(self):
        self.assertEqual(to_cents("0.125"), Decimal("0.13"))

    def test_allocate_even(self):
        self.assertEqual(Money("10").allocate([1, 1]), [Money("5"), Money("5")])

    def test_tax_low_income(self):
        self.assertEqual(income_tax(Money(8000)), Money(0))

    def test_invoice_total(self):
        inv = Invoice("acme", D(2026, 1, 5))
        inv.add_line("A", 2, "3.50")
        inv.add_line("B", 1, "10.00", discount_pct=10)
        self.assertEqual(inv.subtotal(), Money("16.00"))
        self.assertEqual(inv.total(Decimal("0.10")), Money("17.60"))

    def test_invoices_are_independent(self):
        a = Invoice("a", D(2026, 1, 1))
        b = Invoice("b", D(2026, 1, 2))
        a.add_line("X", 1, "1.00")
        self.assertEqual(len(b.lines), 0)

    def test_parse_simple(self):
        rows = parse_lines("sku,description,qty,unit_price,discount_pct\nA1,Widget,3,2.50,\n")
        self.assertEqual(rows, [{"sku": "A1", "description": "Widget", "qty": 3,
                                 "unit_price": Decimal("2.50"), "discount_pct": Decimal(0)}])

    def test_parse_error_lineno(self):
        text = "sku,description,qty,unit_price,discount_pct\n\nA1,Widget,zero,2.50,\n"
        with self.assertRaises(ParseError) as cm:
            parse_lines(text)
        self.assertEqual(cm.exception.lineno, 3)

    def test_monthly_same_year(self):
        invs = []
        for m in (3, 1, 3):
            inv = Invoice("c", D(2026, m, 10))
            inv.add_line("A", 1, "5.00")
            invs.append(inv)
        self.assertEqual(monthly_totals(invs), [("2026-01", Money("5.00")), ("2026-03", Money("10.00"))])


if __name__ == "__main__":
    unittest.main()
