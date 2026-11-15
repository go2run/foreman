"""Parse invoice lines from CSV text."""
import csv
from decimal import Decimal, InvalidOperation

HEADER = ["sku", "description", "qty", "unit_price", "discount_pct"]


class ParseError(ValueError):
    def __init__(self, lineno, message):
        super().__init__(f"line {lineno}: {message}")
        self.lineno = lineno


def parse_lines(text):
    """Return a list of dicts with keys sku, description, qty (int), unit_price (Decimal),
    discount_pct (Decimal). See SPEC.md."""
    rows = []
    seen_header = False
    for lineno, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            fields = [f.strip() for f in next(csv.reader([raw], skipinitialspace=True))]
        except csv.Error as ex:
            raise ParseError(lineno, f"bad csv: {ex}") from None
        if not seen_header:
            if [f.lower() for f in fields] != HEADER:
                raise ParseError(lineno, "bad header")
            seen_header = True
            continue
        if len(fields) == 4:
            fields.append("")
        if len(fields) != 5:
            raise ParseError(lineno, f"expected 5 fields, got {len(fields)}")
        sku, desc, qty, price, disc = fields
        if not sku:
            raise ParseError(lineno, "empty sku")
        try:
            q = int(qty)
        except ValueError:
            raise ParseError(lineno, f"bad qty {qty!r}") from None
        if q <= 0:
            raise ParseError(lineno, "qty must be positive")
        try:
            p = Decimal(price)
            d = Decimal(disc) if disc else Decimal(0)
        except InvalidOperation:
            raise ParseError(lineno, "bad number") from None
        rows.append({"sku": sku, "description": desc, "qty": q, "unit_price": p, "discount_pct": d})
    if not seen_header:
        raise ParseError(1, "missing header")
    return rows
