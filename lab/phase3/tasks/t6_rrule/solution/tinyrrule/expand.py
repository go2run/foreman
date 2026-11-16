import calendar
import datetime as dt

from .rule import parse
from .weeks import week_of


def _ordinal_sets(rule, lo, hi):
    """Days in [lo, hi] (inclusive dates) matched by ordinal BYDAY entries within that range."""
    out = set()
    for n, w in rule.byday:
        if n is None:
            continue
        days = [lo + dt.timedelta(days=i) for i in range((hi - lo).days + 1) if (lo + dt.timedelta(days=i)).weekday() == w]
        idx = n - 1 if n > 0 else len(days) + n
        if 0 <= idx < len(days):
            out.add(days[idx])
    return out


def _period_days(rule, start, k):
    f = rule.freq
    if f == "YEARLY":
        y = start.year + k * rule.interval
        if y > 9999:
            return None
        return [dt.date(y, 1, 1) + dt.timedelta(days=i) for i in range(366 if calendar.isleap(y) else 365)]
    if f == "MONTHLY":
        idx = start.year * 12 + start.month - 1 + k * rule.interval
        y, m = divmod(idx, 12)
        m += 1
        if y > 9999:
            return None
        return [dt.date(y, m, d) for d in range(1, calendar.monthrange(y, m)[1] + 1)]
    if f == "WEEKLY":
        ws = start - dt.timedelta(days=(start.weekday() - rule.wkst) % 7) + dt.timedelta(weeks=k * rule.interval)
        if ws.year > 9999:
            return None
        out = []
        for i in range(7):
            try:
                out.append(ws + dt.timedelta(days=i))
            except OverflowError:
                pass
        return out
    d = start + dt.timedelta(days=k * rule.interval)
    return [d] if d.year <= 9999 else None


def expand(rule, dtstart, limit=366):
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("limit")
    r = parse(rule)
    bymonth, bymonthday, byday = list(r.bymonth), list(r.bymonthday), list(r.byday)
    if not (r.byweekno or r.byyearday or bymonthday or byday):
        if r.freq == "YEARLY":
            if not bymonth:
                bymonth = [dtstart.month]
            bymonthday = [dtstart.day]
        elif r.freq == "MONTHLY":
            bymonthday = [dtstart.day]
        elif r.freq == "WEEKLY":
            byday = [(None, dtstart.weekday())]
    plain = {w for n, w in byday if n is None}
    has_ord = any(n is not None for n, _ in byday)
    out = []
    k = 0
    while True:
        try:
            days = _period_days(r, dtstart, k)
        except (OverflowError, ValueError):
            break
        if days is None:
            break
        if k == 0 and r.freq == "WEEKLY":
            days = [d for d in days if d >= dtstart]  # dateutil: the first weekly period starts at dtstart
        k += 1
        ords = set()
        if has_ord:
            if r.freq == "MONTHLY":
                ords = _ordinal_sets(r, days[0], days[-1])
            elif r.freq == "YEARLY":
                y = days[0].year
                if bymonth:
                    for m in bymonth:
                        ords |= _ordinal_sets(r, dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1]))
                else:
                    ords = _ordinal_sets(r, days[0], days[-1])
        kept = []
        for d in days:
            if bymonth and d.month not in bymonth:
                continue
            if bymonthday:
                dim = calendar.monthrange(d.year, d.month)[1]
                if d.day not in bymonthday and (d.day - dim - 1) not in bymonthday:
                    continue
            if r.byyearday:
                yd = d.timetuple().tm_yday
                ylen = 366 if calendar.isleap(d.year) else 365
                if yd not in r.byyearday and (yd - ylen - 1) not in r.byyearday:
                    continue
            if r.byweekno:
                _, wn, nw = week_of(d, r.wkst)
                if wn not in r.byweekno and (wn - nw - 1) not in r.byweekno:
                    continue
            if byday:
                if not (d.weekday() in plain or d in ords):
                    continue
            kept.append(d)
        kept.sort()
        if r.bysetpos:
            pick = set()
            for p in r.bysetpos:
                i = p - 1 if p > 0 else len(kept) + p
                if 0 <= i < len(kept):
                    pick.add(kept[i])
            kept = sorted(pick)
        for d in kept:
            if d < dtstart:
                continue
            if r.until is not None and d > r.until:
                return out
            out.append(d)
            if len(out) >= limit or (r.count is not None and len(out) >= r.count):
                return out
        if r.until is not None and days[0] > r.until + dt.timedelta(days=366):
            return out
    return out
