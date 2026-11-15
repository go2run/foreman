"""Reports over many invoices."""
from .money import Money


def monthly_totals(invoices, tax_rate=0, currency="USD"):
    """List of (label 'YYYY-MM', Money total incl. tax), oldest month first. See SPEC.md."""
    buckets = {}
    for inv in invoices:
        if inv.currency != currency:
            continue
        label = inv.date.strftime("%Y-%m")
        buckets[label] = buckets.get(label, Money(0, currency)) + inv.total(tax_rate)
    return sorted(buckets.items(), key=lambda kv: int(kv[0].split("-")[1]))
