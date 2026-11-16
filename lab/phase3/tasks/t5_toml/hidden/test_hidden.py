import datetime as dt
import io
import math
import os
import re
import tomllib
import unittest

import tinytoml
from tinytoml import TOMLDecodeError


def same(a, b, ordered=True):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if ordered:
            if list(a) != list(b):
                return False
        elif set(a) != set(b):
            return False
        return all(same(a[k], b[k], ordered) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y, ordered) for x, y in zip(a, b))
    if isinstance(a, float):
        return (math.isnan(a) and math.isnan(b)) or (a == b and math.copysign(1, a) == math.copysign(1, b))
    if isinstance(a, (dt.datetime, dt.time)):
        return a == b and repr(a) == repr(b) and a.utcoffset() == b.utcoffset() and (a.tzinfo is None) == (b.tzinfo is None)
    return a == b or repr(a) == repr(b)


class Base(unittest.TestCase):
    def cmp(self, docs):
        for doc in docs:
            with self.subTest(doc=doc):
                try:
                    want = tomllib.loads(doc)
                except tomllib.TOMLDecodeError:
                    with self.assertRaises(TOMLDecodeError):
                        tinytoml.loads(doc)
                    continue
                got = tinytoml.loads(doc)
                self.assertTrue(same(got, want), (doc, got, want))


class Keys(Base):
    def test_bare_keys(self):
        self.cmp(["a = 1", "a-b_c9 = 1", "1234 = 1", "_ = 1", "-- = 1", "A = 1\nb = 2", "a=1\n\n\nb=2", "ключ = 1", "a b = 1", "a. = 1", ".a = 1", "= 1", "a = 1 b = 2", "a = 1,"])

    def test_quoted_keys(self):
        self.cmp(['"a b" = 1', "'a b' = 1", '"" = 1', "'' = 1", '"a\\tb" = 1', '"\\u00e9" = 1', '"a"."b" = 1', '"a" . "b" = 1', "'a'.'b'.c = 1",
                  '"a = 1', "'a = 1", '"a"b = 1', '"""a""" = 1', "'''a''' = 1", '"a\nb" = 1', '"" = 1\n"" = 2'])

    def test_dotted_keys(self):
        self.cmp(["a.b = 1", "a.b.c = 1\na.b.d = 2", "a . b = 1", "a.b = 1\na.b.c = 2", "a.b = 1\na = 2", "a = 1\na.b = 2", "a.b = 1\na.c = 2\nd.e = 3",
                  "a.\"b.c\" = 1", "3.14 = 1", "a.1.b = 1", "a..b = 1", "a.b. = 1", "a.b.c.d.e.f.g = 1"])

    def test_duplicates(self):
        self.cmp(["a = 1\na = 2", "a = 1\n\"a\" = 2", "a = 1\n'a' = 2", "a.b = 1\n\"a\".b = 2", "a = {b = 1}\na.c = 2", "[a]\nb = 1\nb = 2",
                  "a = 1\n[a]", "[a]\n[a.b]\n[a]", "[a]\nb.c = 1\n[a.b]\nd = 1", "[a.b]\nc = 1\n[a]\nb.d = 1"])


class Strings(Base):
    def test_basic_strings(self):
        self.cmp(['a = ""', 'a = "hello"', 'a = "a\\"b"', 'a = "\\b\\t\\n\\f\\r\\\\"', 'a = "\\u0041\\U00000042"', 'a = "\\u00zz"', 'a = "\\U0010FFFF"', 'a = "\\U00110000"',
                  'a = "\\uD800"', 'a = "\\uDFFF"', 'a = "\\x41"', 'a = "\\q"', 'a = "\\"', 'a = "abc', 'a = "a\tb"', 'a = "a\x01b"', 'a = "a\x7fb"', 'a = "\\u12"',
                  'a = "\\e"', 'a = "é😀"', 'a = "a" b', 'a = "a"\nb = "b"'])

    def test_literal_strings(self):
        self.cmp(["a = ''", "a = 'C:\\Users\\x'", "a = '\"quoted\"'", "a = 'abc", "a = 'a\tb'", "a = 'a\x01b'", "a = 'it''s'", "a = '\\'"])

    def test_multiline_basic(self):
        self.cmp(['a = """\nline1\nline2"""', 'a = """line1\nline2"""', 'a = """\n\nx"""', 'a = """x\\\n   y"""', 'a = """x \\\n\n  \n y"""', 'a = """x\\  \n y"""',
                  'a = """x\\ y"""', 'a = """a "quoted" b"""', 'a = """a ""b"""', 'a = """a"""""', 'a = """a""""""', 'a = """a\"""b"""', 'a = """"x"""', 'a = """""x"""""', 'a = """\r\nx"""',
                  'a = """\\\n"""', 'a = """x', 'a = """x"" ', 'a = """\\u00e9\\n"""', 'a = """tab\there"""', 'a = """a\x00b"""', 'a = """\\\r\n  x"""', 'a = """a\r\nb"""', 'a = """a\rb"""'])

    def test_multiline_literal(self):
        self.cmp(["a = '''\nx\ny'''", "a = '''x\\\ny'''", "a = '''a 'b' c'''", "a = '''a ''b'''", "a = '''a'''''", "a = '''a''''''", "a = '''''x'''''", "a = '''x", "a = '''\n'''", "a = '''\r\nx'''",
                  "a = '''a\tb'''", "a = '''a\x01b'''", "a = '''a\r\nb'''"])

    def test_string_values_adjacent(self):
        self.cmp(['a = "x" "y"', 'a = "x"\n"y"', 'a = "x"#c', 'a = "x" # c', 'a = """x""" # c', 'a = "x"\t# c\nb = 2'])

    def test_unicode_and_newlines(self):
        self.cmp(['a = "\u00e9"\n', 'a = "日本語"', "a = 1\r\nb = 2\r\n", "a = 1\rb = 2", "a = 1\n\r\nb = 2", "\ufeffa = 1", "a = 1\u2028b = 2", "# \u00e9\na = 1"])


class Numbers(Base):
    def test_integers(self):
        self.cmp(["a = 0", "a = +0", "a = -0", "a = 99", "a = +99", "a = -17", "a = 1_000", "a = 1__000", "a = _1", "a = 1_", "a = 0_1", "a = 01", "a = 00", "a = -01", "a = +01",
                  "a = 9223372036854775807", "a = 9223372036854775808", "a = -9223372036854775809", "a = 123456789012345678901234567890", "a = 1 2", "a = 1_0_0", "a = 1__0", "a = ++1", "a = +-1", "a = 1a"])

    def test_hex_oct_bin(self):
        self.cmp(["a = 0xDEADBEEF", "a = 0xdead_beef", "a = 0x", "a = 0x_1", "a = 0x1_", "a = 0xg", "a = 0o755", "a = 0o8", "a = 0o", "a = 0b1101", "a = 0b2", "a = 0b", "a = +0x1", "a = -0b1",
                  "a = 0X1", "a = 0xDEAD_BEEF_", "a = 0x0001", "a = 0b0010", "a = 0o0017", "a = 0x1.5", "a = 0xFFFFFFFFFFFFFFFFFFFF"])

    def test_floats(self):
        self.cmp(["a = 1.0", "a = +1.5", "a = -0.01", "a = 5e+22", "a = 1e06", "a = -2E-2", "a = 6.626e-34", "a = 224_617.445_991_228", "a = 1.", "a = .1", "a = 1.e3", "a = 1e", "a = 1e+", "a = 1.0e", "a = 1_.0",
                  "a = 1._0", "a = 1.0_", "a = 01.5", "a = 0.5", "a = 00.5", "a = -0.0", "a = +0.0", "a = 1e1_0", "a = 1E5", "a = 1.5e1.5", "a = 3.14.15", "a = 1e400", "a = 1e-400", "a = 0e0", "a = 1.0e+0_1", "a = 9007199254740993.0"])

    def test_inf_nan(self):
        self.cmp(["a = inf", "a = +inf", "a = -inf", "a = nan", "a = +nan", "a = -nan", "a = INF", "a = Nan", "a = infinity", "a = in", "a = nan1", "a = [inf, nan]"])

    def test_booleans(self):
        self.cmp(["a = true", "a = false", "a = True", "a = TRUE", "a = tru", "a = truefalse", "a = true false", "a = true # c", "a = false\nb = true"])

    def test_parse_float(self):
        from decimal import Decimal
        for doc in ("a = 1.5", "a = [1.5, 2e3, 1_0.5]", "a = {b = 3.25}", "a = inf", "a = nan", "a = 7", "[x]\ny = 0.1\n"):
            want = tomllib.loads(doc, parse_float=Decimal)
            got = tinytoml.loads(doc, parse_float=Decimal)
            self.assertTrue(same(got, want), doc)
        doc = "a = 1.5\nb = 1e3\nc = inf\nd = 1_0.5\ne = -nan\nf = +inf\ng = [2.5e-1, {h = -0.0}]\ni = 7"
        seen, want = [], []
        tomllib.loads(doc, parse_float=lambda t: want.append(t) or 0)
        tinytoml.loads(doc, parse_float=lambda t: seen.append(t) or 0)
        self.assertEqual(seen, want)


class DateTimes(Base):
    def test_dates(self):
        self.cmp(["a = 1979-05-27", "a = 0001-01-01", "a = 9999-12-31", "a = 2024-02-29", "a = 2023-02-29", "a = 1900-02-29", "a = 2000-02-29", "a = 2024-13-01", "a = 2024-00-10", "a = 2024-01-00", "a = 2024-04-31",
                  "a = 2024-1-1", "a = 24-01-01", "a = 2024-01-1", "a = 2024-01-01x", "a = 0000-01-01", "a = 2024-01-01 # c"])

    def test_times(self):
        self.cmp(["a = 07:32:00", "a = 07:32:00.5", "a = 07:32:00.999999", "a = 07:32:00.9999999", "a = 07:32:00.123456789", "a = 00:00:00", "a = 23:59:59", "a = 23:59:60", "a = 24:00:00", "a = 07:60:00",
                  "a = 7:32:00", "a = 07:32", "a = 07:32:0", "a = 07:32:00.", "a = 07:32:00.x", "a = 07:32:00Z", "a = 07:32:00+01:00", "a = 1:2:3"])

    def test_datetimes(self):
        self.cmp(["a = 1979-05-27T07:32:00", "a = 1979-05-27 07:32:00", "a = 1979-05-27t07:32:00", "a = 1979-05-27T07:32:00Z", "a = 1979-05-27T07:32:00z", "a = 1979-05-27T07:32:00-07:00",
                  "a = 1979-05-27T07:32:00+05:30", "a = 1979-05-27T07:32:00.5+00:00", "a = 1979-05-27T07:32:00.123456Z", "a = 1979-05-27T07:32:00.1234567Z", "a = 1979-05-27T07:32:00+24:00",
                  "a = 1979-05-27T07:32:00+23:59", "a = 1979-05-27T07:32:00+01", "a = 1979-05-27T07:32:00+1:00", "a = 1979-05-27T07:32:00+01:60", "a = 1979-05-27T07:32Z", "a = 1979-05-27T07:32",
                  "a = 1979-05-27  07:32:00", "a = 1979-05-27T", "a = 1979-05-27 ", "a = 1979-05-27T25:00:00", "a = 1979-02-30T07:32:00", "a = 1979-05-27T07:32:00-00:00", "a = 1979-05-27T07:32:00 Z",
                  "a = 1979-05-27 07:32:00 # c", "a = [1979-05-27T07:32:00Z, 1979-05-27]", "a = 1979-05-27T07:32:00+00:00"])

    def test_date_time_types(self):
        d = tinytoml.loads("a = 1979-05-27T07:32:00.5-07:00\nb = 1979-05-27\nc = 07:32:00\nd = 1979-05-27 07:32:00Z")
        self.assertIs(type(d["b"]), dt.date)
        self.assertIs(type(d["c"]), dt.time)
        self.assertEqual(d["a"].utcoffset(), dt.timedelta(hours=-7))
        self.assertEqual(d["a"].microsecond, 500000)
        self.assertEqual(d["d"].tzinfo, dt.timezone.utc)
        self.assertIsNone(tinytoml.loads("a = 1979-05-27T07:32:00")["a"].tzinfo)


class Arrays(Base):
    def test_arrays(self):
        self.cmp(["a = []", "a = [ ]", "a = [1]", "a = [1,]", "a = [1, 2, 3]", "a = [1,2,3,]", "a = [,]", "a = [,1]", "a = [1,,2]", "a = [1 2]", "a = [1, 2", "a = [\n1,\n2,\n]", "a = [ # c\n1, # d\n2 # e\n]",
                  "a = [1, 'a', true, 1.5, 1979-05-27]", "a = [[1, 2], [3]]", "a = [[], [[]]]", "a = [{b = 1}, {b = 2}]", "a = [\n\n]", "a = [1]\n\nb = [2]", "a = [1,\n\n2]", "a = [\"a\", \"b\",\n\"c\"]", "a = ]", "a = [1]]",
                  "a = [1] [2]", "a = [\"\"\"x\n\"\"\"]", "a = [1, # c ]\n2]"])

    def test_array_extension(self):
        self.cmp(["a = [1]\na = [2]", "a = [1]\n[[a]]", "a = [{b = 1}]\n[[a]]", "a = [1]\n[a]", "a = []\n[[a]]\nb = 1", "a = [{b = 1}]\n[a.c]"])


class InlineTables(Base):
    def test_inline_tables(self):
        self.cmp(["a = {}", "a = { }", "a = {b = 1}", "a = { b = 1, c = 2 }", "a = {b = 1,}", "a = {,}", "a = {b = 1,, c = 2}", "a = {b = 1\n}", "a = {\nb = 1}", "a = {b = 1, b = 2}", "a = {b.c = 1}",
                  "a = {b.c = 1, b.d = 2}", "a = {b = {c = 1}}", "a = {b = [1, 2], c = {d = 'x'}}", "a = {b = 1 # c\n}", "a = {b}", "a = {b =}", "a = {= 1}", "a = {b = 1", "a = {b = 1}}", "a = {b = 1} c = 2",
                  "a = {b = 1}\na.c = 2", "a = {b = 1}\n[a.c]", "a = {b = 1}\n[a]", "[a]\nb = {c = 1}\n[a.b.d]", "a = {b.c = 1, b = 2}", "a = {\"b\" = 1, 'c' = 2}", "a = {b = \"x\\ty\"}", "a = {b = [\n1,\n2]}"])

    def test_inline_nested_dotted(self):
        self.cmp(["a = {b.c.d = 1, b.c.e = 2, f = 3}", "a = {b.c = 1, b.c.d = 2}", "a = {b = 1, b.c = 2}", "t = {x = {y = {z = []}}}"])


class Tables(Base):
    def test_tables(self):
        self.cmp(["[a]", "[a]\nb = 1", "[a.b]\nc = 1", "[a]\n[a.b]\n[c]", "[ a ]\nb = 1", "[ a . b ]\nc = 1", "[\"a b\"]\nc = 1", "['a'.\"b\"]", "[a.\"b.c\".d]", "[a]\nb = 1\n[a.c]\nd = 2", "[]", "[a", "a]", "[a]]", "[[a]",
                  "[a] b = 1", "[a] # c\nb = 1", "[a]\n\n\n[b]", "[a.b.c.d.e]", "[a..b]", "[.a]", "[a.]", "[1]", "[1.2]", "[true]", "[a]\nb.c = 1\n[a.d]", "[a]\n[a]", "[a.b]\n[a]\nc = 1", "[a]\nb = 1\n[a.b]", "[a.b]\n[a.b.c]\n[a.b]"])

    def test_super_tables(self):
        self.cmp(["[a.b.c]\nd = 1\n[a]\ne = 2", "[a.b]\n[a.c]\n[a]", "[x.y.z.w]\n[x]\nk = 1", "[a]\nb.c = 1\n[a.b]", "[a]\nb.c.d = 1\n[a.b.c]", "[a]\nb.c.d = 1\n[a.b.c.e]", "[a.b]\nc = 1\n[a.b.d]\ne = 2\n[a.b]"])

    def test_array_of_tables(self):
        self.cmp(["[[a]]", "[[a]]\nb = 1\n[[a]]\nb = 2", "[[a.b]]\nc = 1\n[[a.b]]\nc = 2", "[[a]]\n[a.b]\nc = 1\n[[a]]\n[a.b]\nc = 2", "[[a]]\nb = 1\n[[a.c]]\nd = 1\n[[a.c]]\nd = 2\n[[a]]\nb = 2\n[[a.c]]\nd = 3",
                  "[[a]\n", "[[ a ]]", "[[a]] b = 1", "[[]]", "[[a]]\n[a]", "[a]\n[[a]]", "[[a]]\nb = 1\n[a.b]\nc = 1", "[[a]]\n[[a.b]]\n[a.b.c]\nd = 1", "[a.b]\n[[a.b]]", "[[a]]\n[a.b]\n[a.b]", "[[fruit]]\nname = \"apple\"\n[fruit.physical]\ncolor = \"red\"\n[[fruit.varieties]]\nname = \"red delicious\"\n[[fruit.varieties]]\nname = \"granny smith\"\n[[fruit]]\nname = \"banana\"\n[[fruit.varieties]]\nname = \"plantain\"\n"])

    def test_root_table_after_tables(self):
        self.cmp(["a = 1\n[t]\nb = 2", "[t]\nb = 2\na = 1", "[t]\n[u]\nx = 1\n[t.v]\ny = 2", "x = 1\n[a]\nx = 2\n[b]\nx = 3"])


class Comments(Base):
    def test_comments(self):
        self.cmp(["# c", "# c\n", "a = 1 # c", "a = 1 #c\n#d\nb = 2", "# \u00e9 \u3042", "a = 1 # \x01", "# \x7f", "# \t tab ok", "#\r\n", "a = 1 #\r\nb = 2", "# a\rb = 1", "a = 'x' # c", "a = # c\n1", "[a] # c\n[b]#d", "a = [1] # c",
                  "# \x00", "a = \"x#y\"", "a = 'x#y'", "a = 1#c", "#", "a = 1 # \x1f", "a = 1 # \x80"])

    def test_whitespace(self):
        self.cmp(["", "\n\n\n", "   ", "\t", " \t a = 1", "a\t=\t1", "a = 1  \n  b = 2", "a = 1\n  [t]\n  b = 2", "a = 1\x0c", "a = \x0b1", "\x00", "a = 1\x00", "a\n= 1", "a =\n1", "a = 1\n\n\n"])

    def test_empty_and_misc_syntax(self):
        self.cmp(["a", "a =", "= 1", "a = = 1", "a == 1", "a : 1", "a = 1;", "a = 'x',", "[a]]", "a = @", "a = $", "a = {", "a = ", "a=1\nb", "key", "[table", "'", '"', "a = 'x\ny'"])


def rnd_value(rnd, depth=0):
    kinds = ["str", "int", "float", "bool", "date", "time", "dt", "ndt"]
    if depth < 3:
        kinds += ["list", "list", "dict"]
    k = rnd.choice(kinds)
    if k == "str":
        pool = ["", "a", "hello world", "quote\"s", "back\\slash", "line\nbreak", "tab\t", "\x00ctl\x1f", "\x7f", "caf\u00e9", "\u65e5\u672c", "'single'", "\"\"\"", "\'\'\'", "a\r\nb", "\U0001f600", "trailing\\", "#hash", "[x]", "a = 1"]
        return rnd.choice(pool) + (rnd.choice(pool) if rnd.random() < .3 else "")
    if k == "int":
        return rnd.choice([0, 1, -1, 2**63 - 1, -2**63, 10**30, rnd.randint(-1000, 1000)])
    if k == "float":
        return rnd.choice([0.0, -0.0, 1.5, -2.25, 1e300, 1e-300, 5e-324, 1.7976931348623157e308, float("inf"), float("-inf"), float("nan"), 0.1, 1 / 3, 123456789.123456789, 1e16, 1e-7, 100.0])
    if k == "bool":
        return rnd.random() < .5
    if k == "date":
        return dt.date(rnd.choice([1, 999, 1970, 2024, 9999]), rnd.randint(1, 12), rnd.randint(1, 28))
    if k == "time":
        return dt.time(rnd.randint(0, 23), rnd.randint(0, 59), rnd.randint(0, 59), rnd.choice([0, 0, 1, 500000, 999999]))
    if k == "ndt":
        return dt.datetime(rnd.choice([1, 1970, 2024]), rnd.randint(1, 12), rnd.randint(1, 28), rnd.randint(0, 23), rnd.randint(0, 59), rnd.randint(0, 59), rnd.choice([0, 7, 123456]))
    if k == "dt":
        off = rnd.choice([0, 60, -420, 330, 1439, -1439, 5])
        return dt.datetime(rnd.choice([1, 1970, 2024]), rnd.randint(1, 12), rnd.randint(1, 28), rnd.randint(0, 23), rnd.randint(0, 59), rnd.randint(0, 59),
                           rnd.choice([0, 250000]), tzinfo=dt.timezone(dt.timedelta(minutes=off)))
    if k == "list":
        return [rnd_value(rnd, depth + 1) for _ in range(rnd.randint(0, 4))]
    return rnd_table(rnd, depth + 1)


def rnd_table(rnd, depth=0):
    keys = ["a", "b", "key", "with space", "dotted.key", "", "quo\"te", "ba\\ck", "new\nline", "caf\u00e9", "1", "-", "x_y-z", "[t]", "a=b", "#c", "tab\tkey", "\x00", "'", "true", "inf"]
    t = {}
    for _ in range(rnd.randint(0, 5)):
        t[rnd.choice(keys)] = rnd_value(rnd, depth)
    return t


class Dumps(unittest.TestCase):
    def roundtrip(self, obj, **kw):
        text = tinytoml.dumps(obj, **kw)
        self.assertIsInstance(text, str)
        want_nl = bool(obj)
        self.assertEqual(text.endswith("\n"), want_nl, text)
        back = tomllib.loads(text)
        self.assertTrue(same(back, obj, ordered=False), (obj, text, back))

    def test_scalars(self):
        self.roundtrip({"s": "x", "i": 1, "f": 1.5, "b": True, "n": False})
        self.roundtrip({})

    def test_int_bool_distinct(self):
        self.roundtrip({"a": True, "b": 1, "c": False, "d": 0, "e": [True, 1, False, 0]})

    def test_floats(self):
        self.roundtrip({"v": [0.0, -0.0, 1e300, 1e-300, 5e-324, float("inf"), float("-inf"), float("nan"), 0.1, 1 / 3, 1e16, 1e22, 123456789.123456789, 100.0, 1e-7]})

    def test_big_ints(self):
        self.roundtrip({"v": [0, -1, 2**63 - 1, -2**63, 10**40, -10**40]})

    def test_strings(self):
        for s in ["", "a", "\"", "\\", "\n", "\t", "\r\n", "\x00", "\x1f", "\x7f", "\u00e9", "\U0001f600", "'", "\"\"\"", "\'\'\'", "a\\nb", "end\\", "  spaced  ", "#", "x = 1\n[t]", "\u2028", "\u0085", "\ufeff"]:
            self.roundtrip({"k": s})
            self.roundtrip({"k": s}, multiline_strings=True)

    def test_multiline_flag_single_line(self):
        text = tinytoml.dumps({"k": "a\nb\nc", "j": "x"}, multiline_strings=False)
        self.assertEqual(text.count("\n"), 2)

    def test_keys(self):
        for k in ["a", "", " ", "a b", "a.b", "a\"b", "a\\b", "a\nb", "a\tb", "\x00", "\u00e9", "\u65e5", "1", "-", "_", "true", "[x]", "a=b", "#", "'", "a'b", "\x7f", "\U0001f600", "a" * 300]:
            self.roundtrip({k: 1})
            self.roundtrip({k: {k: [1, {k: 2}]}})
            self.roundtrip({"t": {k: "v"}, k: "w"})

    def test_dates(self):
        self.roundtrip({"v": [dt.date(1, 1, 1), dt.date(9999, 12, 31), dt.time(0, 0), dt.time(23, 59, 59, 999999), dt.time(1, 2, 3, 4),
                              dt.datetime(1, 1, 1), dt.datetime(2024, 2, 29, 23, 59, 59, 1), dt.datetime(2024, 2, 29, 1, 2, 3, tzinfo=dt.timezone.utc),
                              dt.datetime(2024, 1, 1, tzinfo=dt.timezone(dt.timedelta(hours=-7))), dt.datetime(2024, 1, 1, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30))),
                              dt.datetime(2024, 1, 1, 0, 0, 0, 5, tzinfo=dt.timezone(dt.timedelta(minutes=1439)))]})

    def test_nested_structures(self):
        self.roundtrip({"a": [[1, 2], [], [[]], ["x", 1, 2.5]], "b": {"c": {"d": {}}}, "e": [], "f": {}})
        self.roundtrip({"a": [{"b": 1}, {"b": 2, "c": {"d": [1]}}, {}], "z": 1})
        self.roundtrip({"a": [{"b": [{"c": [{"d": 1}]}]}]})
        self.roundtrip({"a": [1, {"b": 2}, [3, {"c": 4}]]})
        self.roundtrip({"t": {"x": 1, "sub": {"y": 2}, "z": 3}, "u": 4})

    def test_scalars_after_tables_in_dict(self):
        obj = {"t": {"a": 1}, "x": 1, "u": {"b": {"c": 2}, "d": 3}, "y": 2}
        self.roundtrip(obj)

    def test_random_documents(self):
        import random
        rnd = random.Random(2024)
        for _ in range(250):
            self.roundtrip(rnd_table(rnd))

    def test_random_documents_multiline(self):
        import random
        rnd = random.Random(99)
        for _ in range(120):
            self.roundtrip(rnd_table(rnd), multiline_strings=True)

    def test_loads_of_dumps_with_own_parser(self):
        import random
        rnd = random.Random(5)
        for _ in range(60):
            obj = rnd_table(rnd)
            self.assertTrue(same(tinytoml.loads(tinytoml.dumps(obj)), obj, ordered=False))

    def test_roundtrip_of_parsed_documents(self):
        for doc in ('a = 1\n[b]\nc = [1, 2]\n[[d]]\ne = "x"\n[[d]]\ne = "y"\n', 'x.y.z = 1979-05-27T07:32:00Z\n[t]\nu = {v = [1, {w = 2}]}\n'):
            obj = tomllib.loads(doc)
            self.roundtrip(obj)

    def test_type_errors(self):
        for bad in ({"a": None}, {"a": (1, 2)}, {"a": {1, 2}}, {"a": b"x"}, {1: 2}, {"a": [None]}, {"a": {"b": object()}}, {None: 1}, {"a": [1, (2,)]}, {"a": 1j}):
            with self.assertRaises(TypeError, msg=str(bad)):
                tinytoml.dumps(bad)
        with self.assertRaises(TypeError):
            tinytoml.dumps([1, 2])
        with self.assertRaises((TypeError, ValueError)):
            tinytoml.dumps({"a": "\ud800"})
        with self.assertRaises((TypeError, ValueError)):
            tinytoml.dumps({"\udfff": 1})


class MiscApi(unittest.TestCase):
    def test_type_errors(self):
        for bad in (b"a = 1", None, 1, ["a = 1"]):
            with self.assertRaises(TypeError):
                tinytoml.loads(bad)

    def test_load(self):
        self.assertEqual(tinytoml.load(io.BytesIO('a = "\u00e9"\n'.encode())), {"a": "\u00e9"})
        with self.assertRaises(TypeError):
            tinytoml.load(io.StringIO("a = 1"))
        with self.assertRaises(TOMLDecodeError):
            tinytoml.load(io.BytesIO(b"a = "))

    def test_error_class(self):
        self.assertTrue(issubclass(TOMLDecodeError, ValueError))
        with self.assertRaises(ValueError):
            tinytoml.loads("a = ")

    def test_spec_example(self):
        doc = '''# This is a TOML document
title = "TOML Example"

[owner]
name = "Tom Preston-Werner"
dob = 1979-05-27T07:32:00-08:00

[database]
enabled = true
ports = [ 8000, 8001, 8002 ]
data = [ ["delta", "phi"], [3.14] ]
temp_targets = { cpu = 79.5, case = 72.0 }

[servers]

[servers.alpha]
ip = "10.0.0.1"
role = "frontend"

[servers.beta]
ip = "10.0.0.2"
role = "backend"
'''
        self.assertTrue(same(tinytoml.loads(doc), tomllib.loads(doc)))

    def test_nested_depth(self):
        doc = "a = " + "[" * 50 + "]" * 50
        self.assertTrue(same(tinytoml.loads(doc), tomllib.loads(doc)))
        doc = "[" + ".".join("k%d" % i for i in range(60)) + "]\nx = 1"
        self.assertTrue(same(tinytoml.loads(doc), tomllib.loads(doc)))

    def test_large_document(self):
        doc = "\n".join("[t%d]\nk = %d\ns = \"v%d\"\nl = [%d, %d]" % (i, i, i, i, i + 1) for i in range(400))
        self.assertTrue(same(tinytoml.loads(doc), tomllib.loads(doc)))

    def test_no_forbidden_imports(self):
        root = os.path.dirname(tinytoml.__file__)
        for dp, _, fns in os.walk(root):
            for fn in fns:
                if fn.endswith(".py"):
                    src = open(os.path.join(dp, fn)).read()
                    self.assertIsNone(re.search(r"(?m)^\s*(import|from)\s+(tomllib|tomli|toml|pytoml|tomli_w)\b|__import__|importlib", src), fn)


if __name__ == "__main__":
    unittest.main()
