import datetime as dt
import unittest

import tinytoml


class Public(unittest.TestCase):
    def test_basic(self):
        doc = 'title = "x"\nn = 42\nf = 1.5\nb = true\n[t]\nk = [1, 2, 3]\n'
        self.assertEqual(tinytoml.loads(doc), {"title": "x", "n": 42, "f": 1.5, "b": True, "t": {"k": [1, 2, 3]}})

    def test_dotted_and_tables(self):
        self.assertEqual(tinytoml.loads("a.b.c = 1\n[x.y]\nz = 2\n"), {"a": {"b": {"c": 1}}, "x": {"y": {"z": 2}}})

    def test_strings(self):
        self.assertEqual(tinytoml.loads(r'a = "t\tq\"é"' + "\n" + "b = 'lit\\n'\n"), {"a": 't\tq"é', "b": "lit\\n"})

    def test_array_of_tables(self):
        self.assertEqual(tinytoml.loads("[[p]]\nn = 1\n[[p]]\nn = 2\n"), {"p": [{"n": 1}, {"n": 2}]})

    def test_dates(self):
        d = tinytoml.loads("d = 2024-02-29\nt = 07:32:00\ndt = 1979-05-27T07:32:00Z\n")
        self.assertEqual(d["d"], dt.date(2024, 2, 29))
        self.assertEqual(d["t"], dt.time(7, 32))
        self.assertEqual(d["dt"], dt.datetime(1979, 5, 27, 7, 32, tzinfo=dt.timezone.utc))

    def test_numbers(self):
        d = tinytoml.loads("a = 0xff\nb = 1_000\nc = -inf\nd = 6.02e23\n")
        self.assertEqual((d["a"], d["b"], d["c"], d["d"]), (255, 1000, float("-inf"), 6.02e23))

    def test_invalid(self):
        for bad in ("a = ", "a = 1\na = 2\n", "[t]\n[t]\n", "a = 'x", "a = 01\n"):
            with self.assertRaises(tinytoml.TOMLDecodeError):
                tinytoml.loads(bad)

    def test_parse_float(self):
        from decimal import Decimal
        self.assertEqual(tinytoml.loads("x = 1.25", parse_float=Decimal), {"x": Decimal("1.25")})


if __name__ == "__main__":
    unittest.main()
