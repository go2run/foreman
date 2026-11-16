"""Events and calendar queries."""
import datetime as dt

from .rules import parse_rule


class Event:
    def __init__(self, event_id, title, start, minutes, rule=None, exdates=(), rdates=(), overrides=None):
        """start: datetime of the first occurrence; minutes: duration (positive int);
        rule: rule string or None (single event); exdates: dates (datetime.date) that are skipped;
        rdates: extra dates (datetime.date) that also occur, at the time of day of `start`; they are
        not limited by COUNT/UNTIL, do not use up COUNT, and may be earlier than `start`; a date that
        the rule also produces occurs once;
        overrides: dict date -> datetime: the occurrence on that date (rule or rdate) is moved to the
        given datetime (same duration; the new datetime may be on another day). An override for a date
        that is not an occurrence, or is in exdates, is ignored (exdates win)."""
        self.id = event_id
        self.title = title
        self.start = start
        self.minutes = minutes
        self.rule = parse_rule(rule) if rule else None
        self.exdates = set(exdates)
        self.rdates = set(rdates)
        self.overrides = dict(overrides or {})

    def _base_dates(self, upto):
        """Sorted occurrence dates (rule + rdates, minus exdates) that are <= upto (a date)."""
        out = set()
        if self.rule is None:
            out.add(self.start.date())
        else:
            for d in self.rule.generate(self.start.date()):
                if d > upto:
                    break
                out.add(d)
        out.update(d for d in self.rdates if d <= upto)
        return sorted(d for d in out if d not in self.exdates)

    def occurrence_starts(self):
        """Yield start datetimes in increasing order, ignoring overrides (infinite for rules
        without COUNT/UNTIL). Rule dates and rdates are merged; exdates removed."""
        t = self.start.time()
        if self.rule is None:
            dates_ = sorted(({self.start.date()} | self.rdates) - self.exdates)
            for d in dates_:
                yield dt.datetime.combine(d, t)
            return
        pending = sorted(self.rdates - self.exdates)
        seen = set()
        for d in self.rule.generate(self.start.date()):
            while pending and pending[0] < d:
                r = pending.pop(0)
                if r not in seen:
                    seen.add(r)
                    yield dt.datetime.combine(r, t)
            if d in self.exdates:
                continue
            if d not in seen:
                seen.add(d)
                yield dt.datetime.combine(d, t)
        for r in pending:
            if r not in seen:
                yield dt.datetime.combine(r, t)

    def occurrences_before(self, end):
        """All actual start datetimes (overrides applied) of occurrences whose start is < end, unsorted."""
        t = self.start.time()
        bound = end.date()
        for d in self.overrides:
            if d > bound:
                bound = d
        out = []
        for d in self._base_dates(bound):
            s = self.overrides.get(d, dt.datetime.combine(d, t))
            if s < end:
                out.append(s)
        return out


class Calendar:
    def __init__(self):
        self.events = {}

    def add(self, event):
        if event.id in self.events:
            raise ValueError("duplicate event id %r" % event.id)
        self.events[event.id] = event

    def remove(self, event_id):
        del self.events[event_id]

    def occurrences(self, start, end):
        """All occurrences overlapping the half-open window [start, end), as tuples
        (start, end, event_id, title) sorted by (start, event_id). An occurrence [s, e)
        overlaps the window when s < end and e > start (so one that began before `start` but
        is still running counts; one that ends exactly at `start` does not). Overrides are applied:
        a moved occurrence is judged at its new time."""
        out = []
        for ev in self.events.values():
            length = dt.timedelta(minutes=ev.minutes)
            for s in ev.occurrences_before(end):
                e = s + length
                if e > start:
                    out.append((s, e, ev.id, ev.title))
        out.sort(key=lambda o: (o[0], o[2]))
        return out

    def conflicts(self, start, end):
        """Pairs of occurrences inside the window that overlap each other. Intervals that merely
        touch (one ends exactly when the other starts) do not conflict. Returns a list of
        (event_id_a, event_id_b, overlap_start, overlap_end) with a < b (by id), sorted by
        (overlap_start, a, b); one entry per overlapping pair of occurrences."""
        occ = self.occurrences(start, end)
        out = []
        for i in range(len(occ)):
            for j in range(i + 1, len(occ)):
                a, b = occ[i], occ[j]
                if b[0] >= a[1]:
                    continue
                lo, hi = max(a[0], b[0]), min(a[1], b[1])
                ids = tuple(sorted((a[2], b[2])))
                out.append((ids[0], ids[1], lo, hi))
        out.sort(key=lambda c: (c[2], c[0], c[1]))
        return out

    def free_slots(self, start, end, min_minutes=1):
        """Free time inside [start, end): the gaps not covered by any occurrence (occurrences
        that touch or overlap merge into one busy block), as a list of (gap_start, gap_end)
        sorted by time, keeping only gaps of at least `min_minutes` minutes."""
        busy = sorted((max(s, start), min(e, end)) for s, e, _, _ in self.occurrences(start, end))
        out, cur = [], start
        for s, e in busy:
            if s > cur and (s - cur) >= dt.timedelta(minutes=min_minutes):
                out.append((cur, s))
            cur = max(cur, e)
        if end > cur and (end - cur) >= dt.timedelta(minutes=min_minutes):
            out.append((cur, end))
        return out
