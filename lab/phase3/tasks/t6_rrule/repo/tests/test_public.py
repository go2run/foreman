import datetime as dt
import unittest

from tinyrrule import expand

CASES = [
 [
  "daily",
  "FREQ=DAILY;INTERVAL=1;BYDAY=WE,FR,MO;UNTIL=20311216",
  "2023-09-29",
  40,
  [
   "2023-09-29",
   "2023-10-02",
   "2023-10-04",
   "2023-10-06",
   "2023-10-09",
   "2023-10-11",
   "2023-10-13",
   "2023-10-16",
   "2023-10-18",
   "2023-10-20",
   "2023-10-23",
   "2023-10-25",
   "2023-10-27",
   "2023-10-30",
   "2023-11-01",
   "2023-11-03",
   "2023-11-06",
   "2023-11-08",
   "2023-11-10",
   "2023-11-13",
   "2023-11-15",
   "2023-11-17",
   "2023-11-20",
   "2023-11-22",
   "2023-11-24",
   "2023-11-27",
   "2023-11-29",
   "2023-12-01",
   "2023-12-04",
   "2023-12-06",
   "2023-12-08",
   "2023-12-11",
   "2023-12-13",
   "2023-12-15",
   "2023-12-18",
   "2023-12-20",
   "2023-12-22",
   "2023-12-25",
   "2023-12-27",
   "2023-12-29"
  ]
 ],
 [
  "monthly_weekday",
  "FREQ=MONTHLY;INTERVAL=1;BYDAY=TH;COUNT=8",
  "2027-08-01",
  40,
  [
   "2027-08-05",
   "2027-08-12",
   "2027-08-19",
   "2027-08-26",
   "2027-09-02",
   "2027-09-09",
   "2027-09-16",
   "2027-09-23"
  ]
 ],
 [
  "yearly_month",
  "FREQ=YEARLY;INTERVAL=1;BYMONTH=1,5,6,12;BYMONTHDAY=-25,16,24;COUNT=1",
  "2026-05-15",
  40,
  [
   "2026-05-16"
  ]
 ]
]


class Public(unittest.TestCase):
    def test_examples(self):
        for name, rule, start, limit, expected in CASES:
            with self.subTest(name):
                got = expand(rule, dt.date.fromisoformat(start), limit)
                self.assertEqual([d.isoformat() for d in got], expected)

    def test_count_and_return_type(self):
        got = expand("FREQ=DAILY;COUNT=3", dt.date(2024, 2, 28))
        self.assertEqual(got, [dt.date(2024, 2, 28), dt.date(2024, 2, 29), dt.date(2024, 3, 1)])

    def test_limit(self):
        self.assertEqual(len(expand("FREQ=DAILY", dt.date(2024, 1, 1), 10)), 10)

    def test_errors(self):
        for bad in ("", "FREQ=HOURLY", "FREQ=DAILY;COUNT=0", "FREQ=DAILY;COUNT=2;UNTIL=20250101", "FREQ=WEEKLY;BYDAY=1MO"):
            with self.assertRaises(ValueError):
                expand(bad, dt.date(2024, 1, 1))


if __name__ == "__main__":
    unittest.main()
