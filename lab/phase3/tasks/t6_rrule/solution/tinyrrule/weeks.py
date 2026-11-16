import datetime as dt


def week1_start(year, wkst):
    jan1 = dt.date(year, 1, 1)
    off = (jan1.weekday() - wkst) % 7
    start = jan1 - dt.timedelta(days=off)
    if 7 - off < 4:
        start += dt.timedelta(days=7)
    return start


def weeks_in_year(year, wkst):
    return (week1_start(year + 1, wkst) - week1_start(year, wkst)).days // 7


def week_of(d, wkst):
    """(week_year, week_number, weeks_in_week_year)"""
    for wy in (d.year + 1, d.year, d.year - 1):
        if wy > 9999 or wy < 1:
            continue
        s = week1_start(wy, wkst)
        if d >= s:
            return wy, (d - s).days // 7 + 1, weeks_in_year(wy, wkst)
    raise AssertionError
