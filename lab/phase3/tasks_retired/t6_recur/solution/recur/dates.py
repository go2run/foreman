"""Date helpers."""
import calendar as _cal
import datetime as dt

WEEKDAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def days_in_month(year, month):
    return _cal.monthrange(year, month)[1]


def add_months(year, month, n):
    """(year, month) shifted by n months."""
    idx = year * 12 + (month - 1) + n
    return idx // 12, idx % 12 + 1


def week_start(d, wkst=0):
    """The first day of the week containing d; weeks start on weekday `wkst` (0=Monday, default)."""
    return d - dt.timedelta(days=(d.weekday() - wkst) % 7)


def nth_weekday(year, month, weekday, n):
    """The n-th `weekday` (0=Monday) of the month; n=-1 is the last one. None if it does not exist."""
    dim = days_in_month(year, month)
    if n > 0:
        first = dt.date(year, month, 1)
        day = 1 + (weekday - first.weekday()) % 7 + 7 * (n - 1)
    elif n < 0:
        last = dt.date(year, month, dim)
        day = dim - (last.weekday() - weekday) % 7 + 7 * (n + 1)
    else:
        raise ValueError("n must not be 0")
    if day < 1 or day > dim:
        return None
    return dt.date(year, month, day)


def month_day(year, month, day):
    """Day `day` of the month (negative counts from the end: -1 is the last day); None if absent."""
    dim = days_in_month(year, month)
    if day < 0:
        day = dim + 1 + day
    if day < 1 or day > dim:
        return None
    return dt.date(year, month, day)
