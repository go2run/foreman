import datetime as dt
import unittest

from recur import Calendar, Event, RuleError, parse_rule

D = dt.date


def dts(rule, start, n=50):
    r = parse_rule(rule)
    out = []
    for d in r.generate(start):
        out.append(d)
        if len(out) >= n:
            break
    return out


class Rules(unittest.TestCase):
    def test_daily_count(self):
        self.assertEqual(dts("FREQ=DAILY;COUNT=3", D(2024, 1, 30)), [D(2024, 1, 30), D(2024, 1, 31), D(2024, 2, 1)])

    def test_daily_interval(self):
        self.assertEqual(dts("FREQ=DAILY;INTERVAL=3;COUNT=3", D(2024, 3, 1)), [D(2024, 3, 1), D(2024, 3, 4), D(2024, 3, 7)])

    def test_weekly_default_day(self):
        self.assertEqual(dts("FREQ=WEEKLY;COUNT=3", D(2024, 1, 3)), [D(2024, 1, 3), D(2024, 1, 10), D(2024, 1, 17)])

    def test_weekly_byday(self):
        self.assertEqual(dts("FREQ=WEEKLY;BYDAY=MO,WE;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 1), D(2024, 1, 3), D(2024, 1, 8), D(2024, 1, 10)])

    def test_monthly_default(self):
        self.assertEqual(dts("FREQ=MONTHLY;COUNT=3", D(2024, 1, 15)), [D(2024, 1, 15), D(2024, 2, 15), D(2024, 3, 15)])

    def test_monthly_nth(self):
        self.assertEqual(dts("FREQ=MONTHLY;BYDAY=2TU;COUNT=2", D(2024, 1, 1)), [D(2024, 1, 9), D(2024, 2, 13)])

    def test_monthly_last_friday(self):
        self.assertEqual(dts("FREQ=MONTHLY;BYDAY=-1FR;COUNT=2", D(2024, 1, 1)), [D(2024, 1, 26), D(2024, 2, 23)])

    def test_until(self):
        self.assertEqual(dts("FREQ=DAILY;UNTIL=2024-01-03", D(2024, 1, 1)), [D(2024, 1, 1), D(2024, 1, 2), D(2024, 1, 3)])

    def test_yearly(self):
        self.assertEqual(dts("FREQ=YEARLY;COUNT=2", D(2024, 5, 6)), [D(2024, 5, 6), D(2025, 5, 6)])

    def test_bad_rules(self):
        for bad in ("", "FREQ=HOURLY", "FREQ=DAILY;INTERVAL=0", "FREQ=WEEKLY;BYDAY=2MO", "BYDAY=MO"):
            with self.assertRaises(RuleError):
                parse_rule(bad)


class Calendars(unittest.TestCase):
    def test_single_event(self):
        cal = Calendar()
        cal.add(Event("a", "Standup", dt.datetime(2024, 1, 1, 9), 30))
        occ = cal.occurrences(dt.datetime(2024, 1, 1), dt.datetime(2024, 1, 2))
        self.assertEqual(occ, [(dt.datetime(2024, 1, 1, 9), dt.datetime(2024, 1, 1, 9, 30), "a", "Standup")])

    def test_ordering_ties_by_id(self):
        cal = Calendar()
        cal.add(Event("b", "B", dt.datetime(2024, 1, 1, 9), 30))
        cal.add(Event("a", "A", dt.datetime(2024, 1, 1, 9), 30))
        occ = cal.occurrences(dt.datetime(2024, 1, 1), dt.datetime(2024, 1, 2))
        self.assertEqual([o[2] for o in occ], ["a", "b"])

    def test_exdate(self):
        cal = Calendar()
        cal.add(Event("a", "A", dt.datetime(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=5", [D(2024, 1, 3)]))
        occ = cal.occurrences(dt.datetime(2024, 1, 1), dt.datetime(2024, 2, 1))
        self.assertEqual([o[0].day for o in occ], [1, 2, 4, 5])

    def test_duplicate_id(self):
        cal = Calendar()
        cal.add(Event("a", "A", dt.datetime(2024, 1, 1, 9), 30))
        with self.assertRaises(ValueError):
            cal.add(Event("a", "A2", dt.datetime(2024, 1, 2, 9), 30))

    def test_conflict(self):
        cal = Calendar()
        cal.add(Event("a", "A", dt.datetime(2024, 1, 1, 9), 60))
        cal.add(Event("b", "B", dt.datetime(2024, 1, 1, 9, 30), 60))
        c = cal.conflicts(dt.datetime(2024, 1, 1), dt.datetime(2024, 1, 2))
        self.assertEqual(c, [("a", "b", dt.datetime(2024, 1, 1, 9, 30), dt.datetime(2024, 1, 1, 10))])

    def test_new_rdates(self):
        cal = Calendar()
        cal.add(Event("a", "A", dt.datetime(2024, 1, 1, 9), 30, None, [], [D(2024, 1, 4)]))
        occ = cal.occurrences(dt.datetime(2024, 1, 1), dt.datetime(2024, 2, 1))
        self.assertEqual([o[0].day for o in occ], [1, 4])

    def test_new_free_slots(self):
        cal = Calendar()
        cal.add(Event("a", "A", dt.datetime(2024, 1, 1, 9), 60))
        self.assertEqual(cal.free_slots(dt.datetime(2024, 1, 1, 8), dt.datetime(2024, 1, 1, 11)),
                         [(dt.datetime(2024, 1, 1, 8), dt.datetime(2024, 1, 1, 9)), (dt.datetime(2024, 1, 1, 10), dt.datetime(2024, 1, 1, 11))])


if __name__ == "__main__":
    unittest.main()
