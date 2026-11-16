"""Events and calendar queries."""
import datetime as dt

from .rules import parse_rule


class Event:
    def __init__(self, event_id, title, start, minutes, rule=None, exdates=()):
        """start: datetime of the first occurrence; minutes: duration (positive int);
        rule: rule string or None (single event); exdates: dates (datetime.date) that are skipped."""
        self.id = event_id
        self.title = title
        self.start = start
        self.minutes = minutes
        self.rule = parse_rule(rule) if rule else None
        self.exdates = set(exdates)

    def occurrence_starts(self):
        """Yield start datetimes in increasing order (infinite for rules without COUNT/UNTIL)."""
        if self.rule is None:
            if self.start.date() not in self.exdates:
                yield self.start
            return
        t = self.start.time()
        for d in self.rule.generate(self.start.date()):
            if d in self.exdates:
                continue
            yield dt.datetime.combine(d, t)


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
        is still running counts; one that ends exactly at `start` does not)."""
        out = []
        for ev in self.events.values():
            length = dt.timedelta(minutes=ev.minutes)
            for s in ev.occurrence_starts():
                if s >= end:
                    break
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
