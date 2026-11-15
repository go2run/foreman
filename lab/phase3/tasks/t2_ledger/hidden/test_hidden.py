import datetime
import unittest
from decimal import Decimal

from ledger import Invoice, Money, ParseError, income_tax, monthly_totals, parse_lines, to_cents

D = datetime.date
HDR = "sku,description,qty,unit_price,discount_pct\n"


class HiddenMoney(unittest.TestCase):
    def test_to_cents_cases(self):
        self.assertEqual(to_cents("2.675"), Decimal("2.68"))
        self.assertEqual(to_cents("-0.005"), Decimal("-0.01"))
        self.assertEqual(to_cents("1.004"), Decimal("1.00"))
        self.assertEqual(to_cents(Decimal("0.135")), Decimal("0.14"))
        self.assertEqual(to_cents("12345678901234.565"), Decimal("12345678901234.57"))

    def test_money_mul_rounds_half_up(self):
        self.assertEqual(Money("0.25") * Decimal("0.5"), Money("0.13"))

    def test_allocate_odd_cents(self):
        self.assertEqual(Money("0.05").allocate([1, 1]), [Money("0.03"), Money("0.02")])

    def test_allocate_thirds(self):
        self.assertEqual(Money("100").allocate([1, 1, 1]), [Money("33.34"), Money("33.33"), Money("33.33")])

    def test_allocate_sums_exactly(self):
        for amount in ("0.07", "1.00", "10.01", "999.99"):
            for ratios in ([1, 1], [1, 2, 3], [3, 7], [1, 1, 1, 1, 1, 1]):
                with self.subTest(amount=amount, ratios=ratios):
                    parts = Money(amount).allocate(ratios)
                    self.assertEqual(sum(parts), Money(amount))

    def test_allocate_negative(self):
        self.assertEqual(Money("-0.05").allocate([1, 1]), [Money("-0.03"), Money("-0.02")])

    def test_allocate_weighted(self):
        self.assertEqual(Money("1.00").allocate([1, 2]), [Money("0.34"), Money("0.66")])

    def test_allocate_bad_ratios(self):
        with self.assertRaises(ValueError):
            Money("1").allocate([0, 0])


class HiddenTax(unittest.TestCase):
    def test_brackets(self):
        self.assertEqual(income_tax(Money(10000)), Money(0))
        self.assertEqual(income_tax(Money(25000)), Money(1500))
        self.assertEqual(income_tax(Money(40000)), Money(3000))
        self.assertEqual(income_tax(Money(50000)), Money(5000))

    def test_cents_and_negative(self):
        self.assertEqual(income_tax(Money("10000.05")), Money("0.01"))
        self.assertEqual(income_tax(Money(-5)), Money(0))


class HiddenInvoice(unittest.TestCase):
    def test_line_rounded_once(self):
        inv = Invoice("c", D(2026, 2, 1))
        line = inv.add_line("A", 10, "1.05", discount_pct=5)
        self.assertEqual(line.net(), Money("9.98"))

    def test_tax_rounded_on_subtotal(self):
        inv = Invoice("c", D(2026, 2, 1))
        for _ in range(3):
            inv.add_line("A", 1, "0.05")
        self.assertEqual(inv.tax(Decimal("0.1")), Money("0.02"))
        self.assertEqual(inv.total(Decimal("0.1")), Money("0.17"))

    def test_independent_lines(self):
        a = Invoice("a", D(2026, 1, 1))
        a.add_line("X", 1, "1.00")
        b = Invoice("b", D(2026, 1, 1))
        b.add_line("Y", 2, "1.00")
        self.assertEqual([l.sku for l in a.lines], ["X"])
        self.assertEqual(b.subtotal(), Money("2.00"))

    def test_validation(self):
        inv = Invoice("c", D(2026, 1, 1))
        with self.assertRaises(ValueError):
            inv.add_line("A", 0, "1.00")
        with self.assertRaises(ValueError):
            inv.add_line("A", 1, "1.00", discount_pct=101)
        with self.assertRaises(ValueError):
            inv.add_line("A", 1, Money("1.00", "EUR"))


class HiddenParse(unittest.TestCase):
    def test_quoted_comma(self):
        rows = parse_lines(HDR + 'A1,"Widget, large",2,1.50,5\n')
        self.assertEqual(rows[0]["description"], "Widget, large")
        self.assertEqual(rows[0]["qty"], 2)
        self.assertEqual(rows[0]["discount_pct"], Decimal("5"))

    def test_escaped_quote_and_spaces(self):
        rows = parse_lines(HDR + 'B2 , "6"" pipe" , 1 , 3.00 ,\n')
        self.assertEqual(rows[0]["sku"], "B2")
        self.assertEqual(rows[0]["description"], '6" pipe')
        self.assertEqual(rows[0]["unit_price"], Decimal("3.00"))

    def test_missing_discount_column(self):
        rows = parse_lines(HDR + "C3,Bolt,4,0.10\n")
        self.assertEqual(rows[0]["discount_pct"], Decimal(0))

    def test_comment_lines_counted(self):
        text = "# exported\n" + HDR + "# note\nA1,ok,1,1.00,\n\nA2,bad,-1,1.00,\n"
        with self.assertRaises(ParseError) as cm:
            parse_lines(text)
        self.assertEqual(cm.exception.lineno, 6)
        self.assertTrue(str(cm.exception).startswith("line 6:"))

    def test_header_case_insensitive_after_comment(self):
        rows = parse_lines("\n# x\nSKU,Description,QTY,Unit_Price,Discount_Pct\nZ,z,1,2,\n")
        self.assertEqual(len(rows), 1)

    def test_bad_header_lineno(self):
        with self.assertRaises(ParseError) as cm:
            parse_lines("\n\nsku,qty\n")
        self.assertEqual(cm.exception.lineno, 3)


class HiddenReport(unittest.TestCase):
    def _inv(self, y, m, amount, currency="USD"):
        inv = Invoice("c", D(y, m, 15), currency=currency)
        inv.add_line("A", 1, Money(amount, currency))
        return inv

    def test_chronological_across_years(self):
        invs = [self._inv(2026, 1, "1.00"), self._inv(2025, 12, "2.00"), self._inv(2025, 2, "3.00")]
        self.assertEqual([lbl for lbl, _ in monthly_totals(invs)], ["2025-02", "2025-12", "2026-01"])

    def test_same_month_different_years_not_merged(self):
        invs = [self._inv(2025, 3, "1.00"), self._inv(2026, 3, "2.00")]
        self.assertEqual(monthly_totals(invs), [("2025-03", Money("1.00")), ("2026-03", Money("2.00"))])

    def test_tax_and_currency_filter(self):
        invs = [self._inv(2026, 5, "10.00"), self._inv(2026, 5, "99.00", "EUR")]
        self.assertEqual(monthly_totals(invs, tax_rate=Decimal("0.2")), [("2026-05", Money("12.00"))])


if __name__ == "__main__":
    unittest.main()
