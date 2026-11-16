import datetime as dt

DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


class Rule:
    def __init__(self):
        self.freq = None
        self.interval = 1
        self.count = None
        self.until = None
        self.bymonth = []
        self.bymonthday = []
        self.byyearday = []
        self.byweekno = []
        self.bysetpos = []
        self.byday = []   # (ordinal or None, weekday index)
        self.wkst = 0


def _ints(v, lo, hi, name):
    out = []
    for x in v.split(","):
        try:
            n = int(x)
        except ValueError:
            raise ValueError("bad %s" % name)
        if n == 0 or n < lo or n > hi:
            raise ValueError("%s out of range" % name)
        out.append(n)
    return out


def parse(text):
    if text.startswith("RRULE:"):
        text = text[6:]
    r = Rule()
    seen = set()
    for chunk in text.split(";"):
        if "=" not in chunk:
            raise ValueError("bad part %r" % chunk)
        k, v = chunk.split("=", 1)
        if k in seen:
            raise ValueError("duplicate %s" % k)
        seen.add(k)
        if k == "FREQ":
            if v not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
                raise ValueError("bad FREQ")
            r.freq = v
        elif k in ("INTERVAL", "COUNT"):
            try:
                n = int(v)
            except ValueError:
                raise ValueError("bad " + k)
            if n < 1:
                raise ValueError("bad " + k)
            if k == "INTERVAL":
                r.interval = n
            else:
                r.count = n
        elif k == "UNTIL":
            if len(v) != 8 or not v.isdigit():
                raise ValueError("bad UNTIL")
            r.until = dt.date(int(v[:4]), int(v[4:6]), int(v[6:]))
        elif k == "BYMONTH":
            r.bymonth = _ints(v, 1, 12, k)
        elif k == "BYMONTHDAY":
            r.bymonthday = _ints(v, -31, 31, k)
        elif k == "BYYEARDAY":
            r.byyearday = _ints(v, -366, 366, k)
        elif k == "BYWEEKNO":
            r.byweekno = _ints(v, -53, 53, k)
        elif k == "BYSETPOS":
            r.bysetpos = _ints(v, -366, 366, k)
        elif k == "BYDAY":
            for item in v.split(","):
                d = item[-2:]
                if d not in DAYS:
                    raise ValueError("bad BYDAY")
                pre = item[:-2]
                n = None
                if pre:
                    body = pre[1:] if pre[0] in "+-" else pre
                    if not body.isdigit():
                        raise ValueError("bad BYDAY")
                    n = int(pre)
                    if n == 0 or abs(n) > 53:
                        raise ValueError("bad BYDAY")
                r.byday.append((n, DAYS.index(d)))
        elif k == "WKST":
            if v not in DAYS:
                raise ValueError("bad WKST")
            r.wkst = DAYS.index(v)
        else:
            raise ValueError("unknown part %s" % k)
    if r.freq is None:
        raise ValueError("FREQ missing")
    if r.count is not None and r.until is not None:
        raise ValueError("COUNT and UNTIL")
    if any(n is None for n, _ in r.byday) and any(n is not None for n, _ in r.byday):
        raise ValueError("mixed BYDAY")
    if r.freq in ("DAILY", "WEEKLY") and any(n is not None for n, _ in r.byday):
        raise ValueError("ordinal BYDAY")
    if r.byweekno and r.freq != "YEARLY":
        raise ValueError("BYWEEKNO")
    if r.byyearday and r.freq != "YEARLY":
        raise ValueError("BYYEARDAY")
    if r.bymonthday and r.freq == "WEEKLY":
        raise ValueError("BYMONTHDAY with WEEKLY")
    return r
