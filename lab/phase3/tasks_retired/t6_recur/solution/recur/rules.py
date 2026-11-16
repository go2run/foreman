"""Recurrence rules.

Rule string, parts separated by ';', e.g. "FREQ=MONTHLY;INTERVAL=2;BYDAY=MO,-1FR;COUNT=6":
  FREQ      DAILY | WEEKLY | MONTHLY | YEARLY   (required)
  INTERVAL  positive integer, default 1
  COUNT     number of occurrences (positive)          } at most one of COUNT / UNTIL
  UNTIL     last allowed date, inclusive, YYYY-MM-DD   }
  BYDAY     comma list of MO..SU, optionally prefixed by an integer (e.g. -1FR, 2TU)
  BYMONTHDAY  comma list of day numbers (negative counts from month end: -1 = last day)
  BYSETPOS  MONTHLY only: comma list of nonzero integers; after the month's dates are built
            (BYDAY/BYMONTHDAY as below, sorted ascending, duplicates removed), only the dates at
            these 1-based positions are kept (negative positions count from the end: -1 is the
            last date of the month); positions beyond the set are ignored. Dates before dtstart
            are dropped afterwards (positions are chosen on the complete month).
  WKST      week start day MO..SU (default MO); it decides which days belong to the same week.

Semantics (dtstart is the event's first day; occurrences are dates):
  * DAILY: dtstart, then every INTERVAL days. BYDAY, if present, filters (keeps only matching weekdays).
  * WEEKLY: weeks start on WKST (default Monday). The week containing dtstart is week 0; occurrences fall in
    weeks 0, INTERVAL, 2*INTERVAL, ... on each BYDAY weekday (default: dtstart's weekday),
    never before dtstart. BYDAY entries must not have a numeric prefix.
  * MONTHLY: every INTERVAL months counted from dtstart's month. In each such month: the days
    given by BYDAY (nth weekday with prefix, e.g. 2TU = second Tuesday, -1FR = last Friday;
    without a prefix: every such weekday of the month) and/or BYMONTHDAY; if neither is
    given, dtstart's day of month. Days that do not exist in that month are skipped (no
    clamping: a monthly rule on the 31st has no occurrence in 30-day months). Occurrences
    are sorted and never before dtstart. A date given by both BYDAY and BYMONTHDAY appears once.
  * YEARLY: every INTERVAL years on dtstart's month and day (Feb 29 only in leap years).
  * COUNT counts occurrences produced by the rule (after the "never before dtstart" rule).
    Excluded dates (see Event.exdates) still use up COUNT and are removed afterwards.
  * UNTIL is inclusive.
"""
import datetime as dt

from . import dates


class RuleError(ValueError):
    pass


class Rule:
    def __init__(self, freq, interval=1, count=None, until=None, byday=None, bymonthday=None, bysetpos=None, wkst=0):
        self.freq = freq
        self.interval = interval
        self.count = count
        self.until = until
        self.byday = byday or []          # list of (n or None, weekday index)
        self.bymonthday = bymonthday or []
        self.bysetpos = bysetpos or []
        self.wkst = wkst

    def generate(self, dtstart):
        """Yield occurrence dates in increasing order, honouring COUNT and UNTIL."""
        produced = 0
        for d in self._candidates(dtstart):
            if self.until is not None and d > self.until:
                return
            if self.count is not None and produced >= self.count:
                return
            produced += 1
            yield d

    def _candidates(self, dtstart):
        f = self.freq
        if f == "DAILY":
            d = dtstart
            wanted = {w for _, w in self.byday}
            while True:
                if not wanted or d.weekday() in wanted:
                    yield d
                d += dt.timedelta(days=self.interval)
        elif f == "WEEKLY":
            wdays = sorted({w for _, w in self.byday} or {dtstart.weekday()}, key=lambda w: (w - self.wkst) % 7)
            ws = dates.week_start(dtstart, self.wkst)
            k = 0
            while True:
                base = ws + dt.timedelta(weeks=k * self.interval)
                for w in wdays:
                    d = base + dt.timedelta(days=(w - self.wkst) % 7)
                    if d >= dtstart:
                        yield d
                k += 1
        elif f == "MONTHLY":
            k = 0
            while True:
                y, m = dates.add_months(dtstart.year, dtstart.month, k * self.interval)
                days = set()
                for n, w in self.byday:
                    if n is None:
                        for i in range(1, 6):
                            d = dates.nth_weekday(y, m, w, i)
                            if d:
                                days.add(d)
                    else:
                        d = dates.nth_weekday(y, m, w, n)
                        if d:
                            days.add(d)
                for n in self.bymonthday:
                    d = dates.month_day(y, m, n)
                    if d:
                        days.add(d)
                if not self.byday and not self.bymonthday:
                    d = dates.month_day(y, m, dtstart.day)
                    if d:
                        days.add(d)
                chosen = sorted(days)
                if self.bysetpos:
                    pick = set()
                    for p in self.bysetpos:
                        i = p - 1 if p > 0 else len(chosen) + p
                        if 0 <= i < len(chosen):
                            pick.add(chosen[i])
                    chosen = sorted(pick)
                for d in chosen:
                    if d >= dtstart:
                        yield d
                k += 1
        elif f == "YEARLY":
            k = 0
            while True:
                y = dtstart.year + k * self.interval
                d = dates.month_day(y, dtstart.month, dtstart.day)
                if d and d >= dtstart:
                    yield d
                k += 1
        else:
            raise RuleError("bad freq")


def parse_rule(text):
    parts = {}
    for chunk in text.split(";"):
        if "=" not in chunk:
            raise RuleError("bad part %r" % chunk)
        k, v = chunk.split("=", 1)
        k = k.strip().upper()
        if k in parts:
            raise RuleError("duplicate %s" % k)
        parts[k] = v.strip()
    freq = parts.pop("FREQ", None)
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        raise RuleError("bad or missing FREQ")
    interval, count, until, byday, bymd, bysetpos, wkst = 1, None, None, [], [], [], 0
    for k, v in parts.items():
        try:
            if k == "INTERVAL":
                interval = int(v)
                if interval < 1:
                    raise RuleError("INTERVAL must be positive")
            elif k == "COUNT":
                count = int(v)
                if count < 1:
                    raise RuleError("COUNT must be positive")
            elif k == "UNTIL":
                until = dt.date.fromisoformat(v)
            elif k == "BYDAY":
                for item in v.split(","):
                    item = item.strip().upper()
                    day = item[-2:]
                    if day not in dates.WEEKDAYS:
                        raise RuleError("bad BYDAY %r" % item)
                    pre = item[:-2]
                    n = int(pre) if pre else None
                    if n == 0:
                        raise RuleError("bad BYDAY %r" % item)
                    byday.append((n, dates.WEEKDAYS.index(day)))
            elif k == "BYMONTHDAY":
                for item in v.split(","):
                    n = int(item)
                    if n == 0 or abs(n) > 31:
                        raise RuleError("bad BYMONTHDAY")
                    bymd.append(n)
            elif k == "BYSETPOS":
                for item in v.split(","):
                    n = int(item)
                    if n == 0:
                        raise RuleError("bad BYSETPOS")
                    bysetpos.append(n)
            elif k == "WKST":
                if v.upper() not in dates.WEEKDAYS:
                    raise RuleError("bad WKST")
                wkst = dates.WEEKDAYS.index(v.upper())
            else:
                raise RuleError("unknown part %s" % k)
        except ValueError as e:
            if isinstance(e, RuleError):
                raise
            raise RuleError("bad value for %s" % k)
    if count is not None and until is not None:
        raise RuleError("COUNT and UNTIL together")
    if freq == "WEEKLY" and any(n is not None for n, _ in byday):
        raise RuleError("numeric BYDAY prefix needs MONTHLY")
    if freq in ("DAILY", "YEARLY") and any(n is not None for n, _ in byday):
        raise RuleError("numeric BYDAY prefix needs MONTHLY")
    if bymd and freq != "MONTHLY":
        raise RuleError("BYMONTHDAY needs MONTHLY")
    if bysetpos and freq != "MONTHLY":
        raise RuleError("BYSETPOS needs MONTHLY")
    return Rule(freq, interval, count, until, byday, bymd, bysetpos, wkst)
