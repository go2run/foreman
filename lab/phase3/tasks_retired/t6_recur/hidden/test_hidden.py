import datetime as dt
import unittest

from recur import Calendar, Event, RuleError, parse_rule
from recur import dates

D = dt.date
T = dt.datetime


def gen(rule, start, n=60):
    out = []
    for d in parse_rule(rule).generate(start):
        out.append(d)
        if len(out) >= n:
            break
    return out


class DatesT(unittest.TestCase):
    def test_add_months(self):
        self.assertEqual(dates.add_months(2024, 11, 1), (2024, 12))
        self.assertEqual(dates.add_months(2024, 12, 1), (2025, 1))
        self.assertEqual(dates.add_months(2024, 1, 11), (2024, 12))
        self.assertEqual(dates.add_months(2024, 1, 12), (2025, 1))
        self.assertEqual(dates.add_months(2024, 12, 12), (2025, 12))
        self.assertEqual(dates.add_months(2024, 3, 0), (2024, 3))
        self.assertEqual(dates.add_months(2024, 12, 0), (2024, 12))
        self.assertEqual(dates.add_months(2024, 5, 30), (2026, 11))

    def test_nth_weekday(self):
        self.assertEqual(dates.nth_weekday(2024, 2, 3, 1), D(2024, 2, 1))
        self.assertEqual(dates.nth_weekday(2024, 2, 3, 5), D(2024, 2, 29))
        self.assertIsNone(dates.nth_weekday(2024, 3, 2, 5))
        self.assertIsNone(dates.nth_weekday(2024, 4, 2, 5))
        self.assertEqual(dates.nth_weekday(2024, 4, 0, -1), D(2024, 4, 29))
        self.assertEqual(dates.nth_weekday(2024, 4, 0, -2), D(2024, 4, 22))
        self.assertEqual(dates.nth_weekday(2024, 3, 6, -1), D(2024, 3, 31))
        self.assertIsNone(dates.nth_weekday(2024, 2, 3, -6))

    def test_month_day(self):
        self.assertIsNone(dates.month_day(2023, 2, 30))
        self.assertIsNone(dates.month_day(2023, 4, 31))
        self.assertEqual(dates.month_day(2024, 2, 29), D(2024, 2, 29))
        self.assertEqual(dates.month_day(2024, 2, -1), D(2024, 2, 29))
        self.assertEqual(dates.month_day(2023, 2, -1), D(2023, 2, 28))
        self.assertEqual(dates.month_day(2023, 2, -28), D(2023, 2, 1))
        self.assertIsNone(dates.month_day(2023, 2, -29))

    def test_week_start(self):
        self.assertEqual(dates.week_start(D(2024, 1, 7)), D(2024, 1, 1))
        self.assertEqual(dates.week_start(D(2024, 1, 1)), D(2024, 1, 1))


class RulesT(unittest.TestCase):
    def test_monthly_31st_skips(self):
        self.assertEqual(gen("FREQ=MONTHLY;COUNT=4", D(2024, 1, 31)),
                         [D(2024, 1, 31), D(2024, 3, 31), D(2024, 5, 31), D(2024, 7, 31)])

    def test_monthly_across_december(self):
        self.assertEqual(gen("FREQ=MONTHLY;COUNT=4", D(2024, 11, 10)),
                         [D(2024, 11, 10), D(2024, 12, 10), D(2025, 1, 10), D(2025, 2, 10)])

    def test_monthly_interval_year_wrap(self):
        self.assertEqual(gen("FREQ=MONTHLY;INTERVAL=5;COUNT=4", D(2024, 9, 1)),
                         [D(2024, 9, 1), D(2025, 2, 1), D(2025, 7, 1), D(2025, 12, 1)])

    def test_monthly_interval_lands_december(self):
        self.assertEqual(gen("FREQ=MONTHLY;INTERVAL=2;COUNT=4", D(2024, 8, 5)),
                         [D(2024, 8, 5), D(2024, 10, 5), D(2024, 12, 5), D(2025, 2, 5)])

    def test_yearly_leap(self):
        self.assertEqual(gen("FREQ=YEARLY;COUNT=3", D(2024, 2, 29)), [D(2024, 2, 29), D(2028, 2, 29), D(2032, 2, 29)])

    def test_yearly_interval(self):
        self.assertEqual(gen("FREQ=YEARLY;INTERVAL=2;UNTIL=2028-03-01", D(2024, 3, 1)),
                         [D(2024, 3, 1), D(2026, 3, 1), D(2028, 3, 1)])

    def test_until_inclusive(self):
        self.assertEqual(gen("FREQ=WEEKLY;UNTIL=2024-01-15", D(2024, 1, 1)), [D(2024, 1, 1), D(2024, 1, 8), D(2024, 1, 15)])
        self.assertEqual(gen("FREQ=MONTHLY;UNTIL=2024-03-15", D(2024, 1, 15)), [D(2024, 1, 15), D(2024, 2, 15), D(2024, 3, 15)])

    def test_until_before_start(self):
        self.assertEqual(gen("FREQ=DAILY;UNTIL=2023-12-31", D(2024, 1, 1)), [])

    def test_weekly_byday_unsorted_input(self):
        self.assertEqual(gen("FREQ=WEEKLY;BYDAY=FR,MO;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 1), D(2024, 1, 5), D(2024, 1, 8), D(2024, 1, 12)])

    def test_weekly_byday_duplicates(self):
        self.assertEqual(gen("FREQ=WEEKLY;BYDAY=MO,MO,TU;COUNT=3", D(2024, 1, 1)), [D(2024, 1, 1), D(2024, 1, 2), D(2024, 1, 8)])

    def test_weekly_start_midweek(self):
        self.assertEqual(gen("FREQ=WEEKLY;BYDAY=MO,TU,TH;COUNT=4", D(2024, 1, 3)),
                         [D(2024, 1, 4), D(2024, 1, 8), D(2024, 1, 9), D(2024, 1, 11)])

    def test_weekly_interval_two(self):
        self.assertEqual(gen("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,FR;COUNT=5", D(2024, 1, 3)),
                         [D(2024, 1, 5), D(2024, 1, 15), D(2024, 1, 19), D(2024, 1, 29), D(2024, 2, 2)])

    def test_weekly_interval_sunday_start(self):
        # Sunday 2024-01-07 belongs to the week of Monday 2024-01-01 (weeks start on Monday)
        self.assertEqual(gen("FREQ=WEEKLY;INTERVAL=2;BYDAY=SU,MO;COUNT=4", D(2024, 1, 7)),
                         [D(2024, 1, 7), D(2024, 1, 15), D(2024, 1, 21), D(2024, 1, 29)])

    def test_daily_byday_filter(self):
        self.assertEqual(gen("FREQ=DAILY;BYDAY=SA,SU;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 6), D(2024, 1, 7), D(2024, 1, 13), D(2024, 1, 14)])

    def test_daily_interval_byday(self):
        # every 2nd day from Mon 2024-01-01: Jan 1 (Mo), 3 (We), 5 (Fr), 7 (Su), 9 (Tu), 11 (Th), 13 (Sa), 15 (Mo)
        self.assertEqual(gen("FREQ=DAILY;INTERVAL=2;BYDAY=MO,TU,WE;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 1), D(2024, 1, 3), D(2024, 1, 9), D(2024, 1, 15)])

    def test_monthly_every_weekday_occurrence(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=MO;COUNT=6", D(2024, 2, 1)),
                         [D(2024, 2, 5), D(2024, 2, 12), D(2024, 2, 19), D(2024, 2, 26), D(2024, 3, 4), D(2024, 3, 11)])

    def test_monthly_fifth_weekday(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=5MO;COUNT=3", D(2024, 1, 1)), [D(2024, 1, 29), D(2024, 4, 29), D(2024, 7, 29)])

    def test_monthly_last_weekday_variants(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=-1SU,-2SU;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 21), D(2024, 1, 28), D(2024, 2, 18), D(2024, 2, 25)])

    def test_monthly_bymonthday_negative(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYMONTHDAY=-1;COUNT=4", D(2024, 1, 10)),
                         [D(2024, 1, 31), D(2024, 2, 29), D(2024, 3, 31), D(2024, 4, 30)])

    def test_monthly_bymonthday_multiple_sorted_and_clipped(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYMONTHDAY=20,5,31;COUNT=6", D(2024, 1, 10)),
                         [D(2024, 1, 20), D(2024, 1, 31), D(2024, 2, 5), D(2024, 2, 20), D(2024, 3, 5), D(2024, 3, 20)])

    def test_monthly_bymonthday_30_in_february(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYMONTHDAY=30;COUNT=3", D(2024, 1, 1)), [D(2024, 1, 30), D(2024, 3, 30), D(2024, 4, 30)])

    def test_monthly_byday_and_bymonthday_union_dedup(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=1MO;BYMONTHDAY=1,2;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 1), D(2024, 1, 2), D(2024, 2, 1), D(2024, 2, 2)])

    def test_monthly_not_before_dtstart(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYMONTHDAY=1,15;COUNT=3", D(2024, 1, 10)), [D(2024, 1, 15), D(2024, 2, 1), D(2024, 2, 15)])

    def test_count_and_until_rejected(self):
        with self.assertRaises(RuleError):
            parse_rule("FREQ=DAILY;COUNT=3;UNTIL=2024-02-01")

    def test_parse_errors(self):
        for bad in ("FREQ=DAILY;FREQ=WEEKLY", "FREQ=DAILY;COUNT=0", "FREQ=DAILY;UNTIL=2024-13-01", "FREQ=DAILY;BYDAY=XX",
                    "FREQ=DAILY;BYDAY=1MO", "FREQ=YEARLY;BYDAY=1MO", "FREQ=WEEKLY;BYMONTHDAY=1", "FREQ=MONTHLY;BYMONTHDAY=0",
                    "FREQ=MONTHLY;BYDAY=0MO", "FREQ=DAILY;FOO=1", "FREQ=DAILY;COUNT=x", "FREQ", "FREQ=DAILY;INTERVAL=-1"):
            with self.assertRaises(RuleError, msg=bad):
                parse_rule(bad)

    def test_parse_lenient_case_and_spaces(self):
        r = parse_rule("freq=WEEKLY; byday=mo , we")
        self.assertEqual([w for _, w in r.byday], [0, 2])


class CalBase(unittest.TestCase):
    def cal(self, *events):
        c = Calendar()
        for e in events:
            c.add(e)
        return c


class CalendarT(CalBase):

    def test_count_includes_exdates(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=5", [D(2024, 1, 2), D(2024, 1, 3)]))
        occ = c.occurrences(T(2024, 1, 1), T(2024, 2, 1))
        self.assertEqual([o[0].day for o in occ], [1, 4, 5])

    def test_exdate_on_non_occurrence_is_harmless(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=2", [D(2024, 1, 20)]))
        self.assertEqual(len(c.occurrences(T(2024, 1, 1), T(2024, 2, 1))), 2)

    def test_exdate_single_event(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, None, [D(2024, 1, 1)]))
        self.assertEqual(c.occurrences(T(2024, 1, 1), T(2024, 2, 1)), [])

    def test_window_half_open_end(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30))
        self.assertEqual(c.occurrences(T(2024, 1, 1), T(2024, 1, 1, 9)), [])
        self.assertEqual(len(c.occurrences(T(2024, 1, 1), T(2024, 1, 1, 9, 1))), 1)

    def test_window_start_boundary(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30))
        self.assertEqual(c.occurrences(T(2024, 1, 1, 9, 30), T(2024, 1, 2)), [])
        self.assertEqual(len(c.occurrences(T(2024, 1, 1, 9, 29), T(2024, 1, 2))), 1)

    def test_running_occurrence_counts(self):
        c = self.cal(Event("a", "Night", T(2024, 1, 1, 23), 180, "FREQ=DAILY;COUNT=2"))
        occ = c.occurrences(T(2024, 1, 2), T(2024, 1, 2, 1))
        self.assertEqual([(o[0], o[1]) for o in occ], [(T(2024, 1, 1, 23), T(2024, 1, 2, 2)), (T(2024, 1, 2, 23), T(2024, 1, 3, 2))][:1])

    def test_tie_order_by_id(self):
        c = self.cal(Event("z", "Z", T(2024, 1, 1, 9), 30), Event("m", "M", T(2024, 1, 1, 9), 30),
                     Event("b", "B", T(2024, 1, 1, 8), 120))
        self.assertEqual([o[2] for o in c.occurrences(T(2024, 1, 1), T(2024, 1, 2))], ["b", "m", "z"])

    def test_order_across_rules(self):
        c = self.cal(Event("x", "X", T(2024, 1, 1, 10), 10, "FREQ=DAILY;COUNT=3"),
                     Event("y", "Y", T(2024, 1, 1, 12), 10, "FREQ=DAILY;COUNT=3"))
        got = [(o[0].day, o[2]) for o in c.occurrences(T(2024, 1, 1), T(2024, 1, 5))]
        self.assertEqual(got, [(1, "x"), (1, "y"), (2, "x"), (2, "y"), (3, "x"), (3, "y")])

    def test_infinite_rule_window(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=WEEKLY;BYDAY=MO,TH"))
        occ = c.occurrences(T(2025, 6, 1), T(2025, 6, 15))
        self.assertEqual([o[0].date() for o in occ], [D(2025, 6, 2), D(2025, 6, 5), D(2025, 6, 9), D(2025, 6, 12)])

    def test_remove(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30))
        c.remove("a")
        self.assertEqual(c.occurrences(T(2024, 1, 1), T(2024, 2, 1)), [])
        with self.assertRaises(KeyError):
            c.remove("a")

    def test_conflicts_touching_not_conflict(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60), Event("b", "B", T(2024, 1, 1, 10), 60))
        self.assertEqual(c.conflicts(T(2024, 1, 1), T(2024, 1, 2)), [])

    def test_conflicts_ids_ordered(self):
        c = self.cal(Event("b", "B", T(2024, 1, 1, 9), 60), Event("a", "A", T(2024, 1, 1, 9, 15), 15))
        self.assertEqual(c.conflicts(T(2024, 1, 1), T(2024, 1, 2)),
                         [("a", "b", T(2024, 1, 1, 9, 15), T(2024, 1, 1, 9, 30))])

    def test_conflicts_containment(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 120), Event("b", "B", T(2024, 1, 1, 10), 15))
        self.assertEqual(c.conflicts(T(2024, 1, 1), T(2024, 1, 2)),
                         [("a", "b", T(2024, 1, 1, 10), T(2024, 1, 1, 10, 15))])

    def test_conflicts_recurring_sorted(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60, "FREQ=DAILY;COUNT=3"),
                     Event("b", "B", T(2024, 1, 1, 9, 30), 60, "FREQ=DAILY;INTERVAL=2;COUNT=2"))
        got = c.conflicts(T(2024, 1, 1), T(2024, 1, 10))
        self.assertEqual([(x[0], x[1], x[2].day) for x in got], [("a", "b", 1), ("a", "b", 3)])

    def test_conflicts_window(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60), Event("b", "B", T(2024, 1, 2, 9), 60),
                     Event("c", "C", T(2024, 1, 2, 9, 30), 60))
        got = c.conflicts(T(2024, 1, 2), T(2024, 1, 3))
        self.assertEqual(got, [("b", "c", T(2024, 1, 2, 9, 30), T(2024, 1, 2, 10))])

    def test_conflicts_three_way(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60), Event("b", "B", T(2024, 1, 1, 9, 10), 60),
                     Event("c", "C", T(2024, 1, 1, 9, 20), 10))
        got = c.conflicts(T(2024, 1, 1), T(2024, 1, 2))
        self.assertEqual([(x[0], x[1]) for x in got], [("a", "b"), ("a", "c"), ("b", "c")])

    def test_monthly_event_end_to_end(self):
        c = self.cal(Event("a", "A", T(2024, 1, 31, 18), 45, "FREQ=MONTHLY;COUNT=3"))
        occ = c.occurrences(T(2024, 1, 1), T(2025, 1, 1))
        self.assertEqual([o[0].date() for o in occ], [D(2024, 1, 31), D(2024, 3, 31), D(2024, 5, 31)])


class SetPos(unittest.TestCase):
    def test_last_weekday_of_month(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 31), D(2024, 2, 29), D(2024, 3, 29), D(2024, 4, 30)])

    def test_first_and_last(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=SA,SU;BYSETPOS=1,-1;COUNT=4", D(2024, 2, 1)),
                         [D(2024, 2, 3), D(2024, 2, 25), D(2024, 3, 2), D(2024, 3, 31)])

    def test_second_of_bymonthday(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYMONTHDAY=5,10,15;BYSETPOS=2;COUNT=3", D(2024, 1, 1)),
                         [D(2024, 1, 10), D(2024, 2, 10), D(2024, 3, 10)])

    def test_position_beyond_set_ignored(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYMONTHDAY=5,10;BYSETPOS=3,1;COUNT=3", D(2024, 1, 1)),
                         [D(2024, 1, 5), D(2024, 2, 5), D(2024, 3, 5)])

    def test_positions_chosen_on_complete_month(self):
        # dtstart is Jan 20: the first Monday-Friday of January is Jan 1, before dtstart, so dropped
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=1;COUNT=3", D(2024, 1, 20)),
                         [D(2024, 2, 1), D(2024, 3, 1), D(2024, 4, 1)])

    def test_setpos_with_interval(self):
        self.assertEqual(gen("FREQ=MONTHLY;INTERVAL=3;BYDAY=FR;BYSETPOS=-1;COUNT=3", D(2024, 1, 1)),
                         [D(2024, 1, 26), D(2024, 4, 26), D(2024, 7, 26)])

    def test_setpos_with_nth_byday(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=1MO,3MO,-1MO;BYSETPOS=2;COUNT=3", D(2024, 1, 1)),
                         [D(2024, 1, 15), D(2024, 2, 19), D(2024, 3, 18)])

    def test_setpos_dedups_union(self):
        self.assertEqual(gen("FREQ=MONTHLY;BYDAY=1MO;BYMONTHDAY=1,5;BYSETPOS=-1;COUNT=2", D(2024, 1, 1)),
                         [D(2024, 1, 5), D(2024, 2, 5)])

    def test_setpos_errors(self):
        for bad in ("FREQ=WEEKLY;BYSETPOS=1", "FREQ=MONTHLY;BYSETPOS=0", "FREQ=MONTHLY;BYSETPOS=x", "FREQ=DAILY;BYSETPOS=-1"):
            with self.assertRaises(RuleError, msg=bad):
                parse_rule(bad)


class Wkst(unittest.TestCase):
    def test_default_monday(self):
        self.assertEqual(gen("FREQ=WEEKLY;INTERVAL=2;BYDAY=SU,MO;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 1), D(2024, 1, 7), D(2024, 1, 15), D(2024, 1, 21)])

    def test_sunday_start(self):
        # with weeks starting on Sunday, Sunday 2024-01-07 begins week 1 of 2024-01-01's week 0 (Sun 12-31 .. Sat 01-06)
        self.assertEqual(gen("FREQ=WEEKLY;INTERVAL=2;WKST=SU;BYDAY=SU,MO;COUNT=4", D(2024, 1, 1)),
                         [D(2024, 1, 1), D(2024, 1, 14), D(2024, 1, 15), D(2024, 1, 28)])

    def test_wkst_orders_days_within_week(self):
        self.assertEqual(gen("FREQ=WEEKLY;WKST=WE;BYDAY=MO,FR,WE;COUNT=6", D(2024, 1, 3)),
                         [D(2024, 1, 3), D(2024, 1, 5), D(2024, 1, 8), D(2024, 1, 10), D(2024, 1, 12), D(2024, 1, 15)])

    def test_wkst_start_midweek_skips_before_dtstart(self):
        self.assertEqual(gen("FREQ=WEEKLY;WKST=SU;INTERVAL=2;BYDAY=SA,SU;COUNT=3", D(2024, 1, 3)),
                         [D(2024, 1, 6), D(2024, 1, 14), D(2024, 1, 20)])

    def test_wkst_case_and_errors(self):
        r = parse_rule("FREQ=WEEKLY;WKST=su")
        self.assertEqual(r.wkst, 6)
        with self.assertRaises(RuleError):
            parse_rule("FREQ=WEEKLY;WKST=XX")

    def test_week_start_helper(self):
        self.assertEqual(dates.week_start(D(2024, 1, 7), 6), D(2024, 1, 7))
        self.assertEqual(dates.week_start(D(2024, 1, 6), 6), D(2023, 12, 31))
        self.assertEqual(dates.week_start(D(2024, 1, 4), 2), D(2024, 1, 3))
        self.assertEqual(dates.week_start(D(2024, 1, 4)), D(2024, 1, 1))


class RDatesOverrides(CalBase):
    def test_rdates_added(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=WEEKLY;COUNT=2", [], [D(2024, 1, 3), D(2023, 12, 25)]))
        got = [o[0] for o in c.occurrences(T(2023, 1, 1), T(2025, 1, 1))]
        self.assertEqual(got, [T(2023, 12, 25, 9), T(2024, 1, 1, 9), T(2024, 1, 3, 9), T(2024, 1, 8, 9)])

    def test_rdate_duplicates_rule_date(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=3", [], [D(2024, 1, 2)]))
        self.assertEqual(len(c.occurrences(T(2024, 1, 1), T(2024, 2, 1))), 3)

    def test_rdates_do_not_use_up_count(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=2", [], [D(2024, 1, 10)]))
        self.assertEqual([o[0].day for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))], [1, 2, 10])

    def test_rdates_beyond_until(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;UNTIL=2024-01-02", [], [D(2024, 3, 1)]))
        self.assertEqual([o[0].date() for o in c.occurrences(T(2024, 1, 1), T(2024, 12, 1))], [D(2024, 1, 1), D(2024, 1, 2), D(2024, 3, 1)])

    def test_exdate_beats_rdate(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, None, [D(2024, 1, 5)], [D(2024, 1, 5), D(2024, 1, 6)]))
        self.assertEqual([o[0].day for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))], [1, 6])

    def test_rdates_on_single_event(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, None, [], [D(2024, 1, 4)]))
        self.assertEqual([o[0].day for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))], [1, 4])

    def test_occurrence_starts_merges_rdates(self):
        e = Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=3", [D(2024, 1, 2)], [D(2023, 12, 30), D(2024, 1, 2), D(2024, 1, 20)])
        self.assertEqual([x.day for x in e.occurrence_starts()], [30, 1, 3, 20])

    def test_override_moves_occurrence(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=3", [], [], {D(2024, 1, 2): T(2024, 1, 2, 15)}))
        got = [(o[0], o[1]) for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))]
        self.assertEqual(got, [(T(2024, 1, 1, 9), T(2024, 1, 1, 9, 30)), (T(2024, 1, 2, 15), T(2024, 1, 2, 15, 30)),
                               (T(2024, 1, 3, 9), T(2024, 1, 3, 9, 30))])

    def test_override_to_other_day_reorders(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=3", [], [], {D(2024, 1, 1): T(2024, 1, 5, 8)}))
        self.assertEqual([o[0] for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))], [T(2024, 1, 2, 9), T(2024, 1, 3, 9), T(2024, 1, 5, 8)])

    def test_override_into_window_from_outside(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=WEEKLY", [], [], {D(2024, 3, 4): T(2024, 1, 10, 9)}))
        occ = c.occurrences(T(2024, 1, 10), T(2024, 1, 11))
        self.assertEqual([o[0] for o in occ], [T(2024, 1, 10, 9)])
        occ = c.occurrences(T(2024, 3, 4), T(2024, 3, 5))
        self.assertEqual(occ, [])

    def test_override_out_of_window(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=3", [], [], {D(2024, 1, 2): T(2024, 2, 20, 9)}))
        self.assertEqual([o[0].day for o in c.occurrences(T(2024, 1, 1), T(2024, 1, 31))], [1, 3])
        self.assertEqual([o[0] for o in c.occurrences(T(2024, 2, 20), T(2024, 2, 21))], [T(2024, 2, 20, 9)])

    def test_override_ignored_when_not_occurrence_or_exdate(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, "FREQ=DAILY;COUNT=2", [D(2024, 1, 2)], [], {D(2024, 1, 2): T(2024, 1, 7, 9), D(2024, 1, 20): T(2024, 1, 21, 9)}))
        self.assertEqual([o[0].day for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))], [1])

    def test_override_on_rdate(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 30, None, [], [D(2024, 1, 4)], {D(2024, 1, 4): T(2024, 1, 4, 18)}))
        self.assertEqual([o[0] for o in c.occurrences(T(2024, 1, 1), T(2024, 2, 1))], [T(2024, 1, 1, 9), T(2024, 1, 4, 18)])

    def test_override_conflicts(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60, "FREQ=DAILY;COUNT=2", [], [], {D(2024, 1, 2): T(2024, 1, 1, 9, 30)}),
                     Event("b", "B", T(2024, 1, 1, 9), 30))
        got = c.conflicts(T(2024, 1, 1), T(2024, 1, 3))
        self.assertEqual(got, [("a", "b", T(2024, 1, 1, 9), T(2024, 1, 1, 9, 30)), ("a", "a", T(2024, 1, 1, 9, 30), T(2024, 1, 1, 10))])

    def test_window_filters_overridden_by_new_time(self):
        c = self.cal(Event("a", "A", T(2024, 1, 5, 9), 30, None, [], [], {D(2024, 1, 5): T(2024, 1, 1, 9)}))
        self.assertEqual(c.occurrences(T(2024, 1, 4), T(2024, 1, 6)), [])
        self.assertEqual(len(c.occurrences(T(2024, 1, 1), T(2024, 1, 2))), 1)


class FreeSlots(CalBase):
    def test_basic_gaps(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60), Event("b", "B", T(2024, 1, 1, 12), 60))
        self.assertEqual(c.free_slots(T(2024, 1, 1, 8), T(2024, 1, 1, 14)),
                         [(T(2024, 1, 1, 8), T(2024, 1, 1, 9)), (T(2024, 1, 1, 10), T(2024, 1, 1, 12)), (T(2024, 1, 1, 13), T(2024, 1, 1, 14))])

    def test_touching_and_overlapping_merge(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60), Event("b", "B", T(2024, 1, 1, 10), 30), Event("c", "C", T(2024, 1, 1, 9, 15), 60))
        self.assertEqual(c.free_slots(T(2024, 1, 1, 9), T(2024, 1, 1, 12)), [(T(2024, 1, 1, 10, 30), T(2024, 1, 1, 12))])

    def test_min_minutes(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60), Event("b", "B", T(2024, 1, 1, 10, 20), 30))
        self.assertEqual(c.free_slots(T(2024, 1, 1, 9), T(2024, 1, 1, 12), 30), [(T(2024, 1, 1, 10, 50), T(2024, 1, 1, 12))])
        self.assertEqual(len(c.free_slots(T(2024, 1, 1, 9), T(2024, 1, 1, 12), 20)), 2)
        self.assertEqual(len(c.free_slots(T(2024, 1, 1, 9), T(2024, 1, 1, 12), 1)), 2)

    def test_clipped_to_window(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 8), 120), Event("b", "B", T(2024, 1, 1, 13), 120))
        self.assertEqual(c.free_slots(T(2024, 1, 1, 9), T(2024, 1, 1, 14)), [(T(2024, 1, 1, 10), T(2024, 1, 1, 13))])

    def test_empty_calendar_and_full(self):
        c = self.cal()
        self.assertEqual(c.free_slots(T(2024, 1, 1), T(2024, 1, 2)), [(T(2024, 1, 1), T(2024, 1, 2))])
        c = self.cal(Event("a", "A", T(2024, 1, 1), 24 * 60))
        self.assertEqual(c.free_slots(T(2024, 1, 1), T(2024, 1, 2)), [])

    def test_recurring_and_override(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 9), 60, "FREQ=DAILY;COUNT=2", [], [], {D(2024, 1, 2): T(2024, 1, 2, 11)}))
        self.assertEqual(c.free_slots(T(2024, 1, 2, 9), T(2024, 1, 2, 13)),
                         [(T(2024, 1, 2, 9), T(2024, 1, 2, 11)), (T(2024, 1, 2, 12), T(2024, 1, 2, 13))])

    def test_started_before_window(self):
        c = self.cal(Event("a", "A", T(2024, 1, 1, 8), 120))
        self.assertEqual(c.free_slots(T(2024, 1, 1, 9), T(2024, 1, 1, 12)), [(T(2024, 1, 1, 10), T(2024, 1, 1, 12))])


if __name__ == "__main__":
    unittest.main()
