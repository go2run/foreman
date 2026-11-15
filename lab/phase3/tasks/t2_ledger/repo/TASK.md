# Task: fix the bugs in `ledger`

`ledger` is a small invoicing library. Users report wrong totals (sometimes off by a
cent), invoices that interfere with each other, rejected or mis-numbered CSV input,
and a monthly report in the wrong order. There are **several bugs in different
modules**, more than the failing public tests reveal. Find and fix all of them so the
code follows the specification below. Keep the public API (names, signatures, return
types) unchanged.

Public tests: `python3 -m unittest discover -s tests` (some fail now). Do not edit the
tests. More tests than the public ones will be used to check your work, and they
follow this specification.

## Specification

### `money.py`

- `to_cents(value)` converts an int, str or `Decimal` to a `Decimal` with exactly two
  decimal places, rounding **half away from zero** using exact decimal arithmetic:
  `to_cents("0.125") == Decimal("0.13")`, `to_cents("2.675") == Decimal("2.68")`,
  `to_cents("-0.005") == Decimal("-0.01")`, `to_cents("1.004") == Decimal("1.00")`.
- `Money(amount, currency="USD")` stores `to_cents(amount)`. `+`, `-` with another
  `Money` of the same currency; a different currency raises `ValueError`. `m * factor`
  multiplies exactly and then rounds with `to_cents`. `sum()` over Money works.
- `Money.allocate(ratios)` splits the amount into `len(ratios)` parts proportional to the
  non-negative `ratios` (not all zero, otherwise `ValueError`). Each part is first
  computed exactly and **truncated toward zero** to whole cents; the cents left over
  (same sign as the amount) are then handed out **one cent at a time to the parts in
  order, starting with the first**. The parts always sum exactly to the original
  amount. Examples: `Money("0.05").allocate([1, 1])` gives `0.03, 0.02`;
  `Money("100").allocate([1, 1, 1])` gives `33.34, 33.33, 33.33`;
  `Money("-0.05").allocate([1, 1])` gives `-0.03, -0.02`.

### `tax.py`

`income_tax(income)` is progressive: the first 10,000 is taxed at 0%, the part from
10,000 to 40,000 at 10%, and the part above 40,000 at 20%. Income at or below 0 owes 0.
The result is a `Money` rounded with `to_cents`. Examples: 25,000 owes 1,500.00;
40,000 owes 3,000.00; 50,000 owes 5,000.00.

### `invoice.py`

- `Invoice(customer, date, currency="USD", lines=None)`: every invoice has its own
  list of lines.
- `add_line(sku, qty, unit_price, discount_pct=0)`: `qty` a positive int, `discount_pct`
  between 0 and 100 (else `ValueError`); `unit_price` a `Money` or a number in the
  invoice currency; a `Money` in another currency raises `ValueError`.
- `Line.net()` = `to_cents(qty × unit_price × (1 − discount_pct/100))`, rounded **once per
  line** (not per unit). Example: qty 10 at 1.05 with 5% discount is 9.98.
- `subtotal()` is the sum of line nets. `tax(rate)` is `to_cents(subtotal × rate)`,
  rounded once on the subtotal. `total(rate=0)` is subtotal + tax.

### `parse.py`

`parse_lines(text)` reads CSV text. The first non-blank, non-comment line must be the
header `sku,description,qty,unit_price,discount_pct` (case-insensitive). Then one item
per line. Standard CSV quoting applies: a field may be wrapped in double quotes and
then contain commas, and `""` inside quotes is a literal quote. Whitespace around
fields is stripped. Blank lines and lines whose first non-space character is `#` are
skipped. `discount_pct` may be empty or missing (then 0). Returns a list of dicts with
keys `sku`, `description`, `qty` (int), `unit_price` (Decimal), `discount_pct` (Decimal).
Errors raise `ParseError` whose `lineno` is the **physical line number in the input**
(1-based, counting blank and comment lines), and whose message starts with `line N:`.

### `report.py`

`monthly_totals(invoices, tax_rate=0, currency="USD")` sums `invoice.total(tax_rate)` per
calendar month over invoices in `currency` (others are ignored) and returns a list of
`(label, Money)` with label `"YYYY-MM"`, in **chronological order**.
