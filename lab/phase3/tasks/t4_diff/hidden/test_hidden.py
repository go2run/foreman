import difflib
import os
import random
import re
import unittest

import tinydiff
from tinydiff import SequenceMatcher as Mine
from tinydiff import get_close_matches, unified_diff, context_diff

Ref = difflib.SequenceMatcher


def rnd_seq(rnd, alphabet, lo, hi, as_list=False):
    n = rnd.randint(lo, hi)
    s = [rnd.choice(alphabet) for _ in range(n)]
    return s if as_list else "".join(s)


def pairs(seed, count, alphabet="abcd ", lo=0, hi=14, as_list=False):
    rnd = random.Random(seed)
    for _ in range(count):
        a = rnd_seq(rnd, alphabet, lo, hi, as_list)
        # make b a mutation of a half of the time so there are real matches
        if rnd.random() < .5:
            b = list(a)
            for _ in range(rnd.randint(0, 4)):
                op = rnd.random()
                if b and op < .4:
                    del b[rnd.randrange(len(b))]
                elif op < .8:
                    b.insert(rnd.randint(0, len(b)), rnd.choice(alphabet))
                elif b:
                    b[rnd.randrange(len(b))] = rnd.choice(alphabet)
            b = b if as_list else "".join(b)
        else:
            b = rnd_seq(rnd, alphabet, lo, hi, as_list)
        yield a, b


def tup(blocks):
    return [(m.a, m.b, m.size) for m in blocks]


class Matcher(unittest.TestCase):
    def test_matching_blocks(self):
        for a, b in pairs(1, 400):
            self.assertEqual(tup(Mine(None, a, b).get_matching_blocks()), tup(Ref(None, a, b).get_matching_blocks()), (a, b))

    def test_matching_block_types(self):
        m = Mine(None, "abc", "abd").get_matching_blocks()
        r = Ref(None, "abc", "abd").get_matching_blocks()
        self.assertEqual(m, r)
        self.assertEqual((m[0].a, m[0].b, m[0].size), (0, 0, 2))
        self.assertEqual(m[-1], (3, 3, 0))
        self.assertTrue(all(isinstance(x, tuple) for x in m))

    def test_opcodes(self):
        for a, b in pairs(2, 400):
            self.assertEqual(Mine(None, a, b).get_opcodes(), Ref(None, a, b).get_opcodes(), (a, b))

    def test_grouped_opcodes(self):
        for n in (0, 1, 2, 3, 5):
            for a, b in pairs(3 + n, 120, alphabet="abcdefgh", lo=5, hi=40):
                self.assertEqual(list(Mine(None, a, b).get_grouped_opcodes(n)), list(Ref(None, a, b).get_grouped_opcodes(n)), (a, b, n))

    def test_ratios(self):
        for a, b in pairs(4, 400):
            m, r = Mine(None, a, b), Ref(None, a, b)
            self.assertEqual(m.ratio(), r.ratio(), (a, b))
            self.assertEqual(m.quick_ratio(), r.quick_ratio(), (a, b))
            self.assertEqual(m.real_quick_ratio(), r.real_quick_ratio(), (a, b))

    def test_find_longest_match_defaults(self):
        for a, b in pairs(5, 400):
            self.assertEqual(tuple(Mine(None, a, b).find_longest_match()), tuple(Ref(None, a, b).find_longest_match()), (a, b))

    def test_find_longest_match_ranges(self):
        rnd = random.Random(6)
        for a, b in pairs(6, 400, alphabet="abc", lo=2, hi=20):
            alo = rnd.randint(0, len(a)); ahi = rnd.randint(alo, len(a))
            blo = rnd.randint(0, len(b)); bhi = rnd.randint(blo, len(b))
            self.assertEqual(tuple(Mine(None, a, b).find_longest_match(alo, ahi, blo, bhi)),
                             tuple(Ref(None, a, b).find_longest_match(alo, ahi, blo, bhi)), (a, b, alo, ahi, blo, bhi))

    def test_find_longest_match_ties(self):
        for a, b in (("abab", "ab"), ("ab", "abab"), ("xaxbx", "ab"), ("aaaa", "aa"), ("aa", "aaaa"), ("abcabc", "abc"), ("", "a"), ("a", "")):
            self.assertEqual(tuple(Mine(None, a, b).find_longest_match(0, len(a), 0, len(b))), tuple(Ref(None, a, b).find_longest_match(0, len(a), 0, len(b))), (a, b))

    def test_isjunk(self):
        rnd = random.Random(7)
        for isj in (lambda c: c == " ", lambda c: c in " ab", lambda c: True, lambda c: False):
            for a, b in pairs(rnd.randint(0, 99), 120, alphabet="ab cd", lo=3, hi=24):
                self.assertEqual(tup(Mine(isj, a, b).get_matching_blocks()), tup(Ref(isj, a, b).get_matching_blocks()), (a, b))
                self.assertEqual(Mine(isj, a, b).get_opcodes(), Ref(isj, a, b).get_opcodes(), (a, b))
                self.assertEqual(Mine(isj, a, b).ratio(), Ref(isj, a, b).ratio(), (a, b))

    def test_junk_extension(self):
        isj = lambda c: c == " "
        for a, b in ((" abcd", "abcd abcd"), ("a b c d", "a  b  c  d"), ("  x  ", " x "), ("q abcd r", "z abcd y"), ("ab  cd", "ab cd")):
            self.assertEqual(tup(Mine(isj, a, b).get_matching_blocks()), tup(Ref(isj, a, b).get_matching_blocks()), (a, b))
            self.assertEqual(tuple(Mine(isj, a, b).find_longest_match(0, len(a), 0, len(b))), tuple(Ref(isj, a, b).find_longest_match(0, len(a), 0, len(b))))

    def test_autojunk_popular(self):
        rnd = random.Random(8)
        for _ in range(25):
            a = rnd_seq(rnd, "abcdefghij" + "a" * 6 + "b" * 4, 200, 320)
            b = rnd_seq(rnd, "abcdefghij" + "a" * 6 + "b" * 4, 200, 320)
            for aj in (True, False):
                m, r = Mine(None, a, b, autojunk=aj), Ref(None, a, b, autojunk=aj)
                self.assertEqual(tup(m.get_matching_blocks()), tup(r.get_matching_blocks()))
                self.assertEqual(m.ratio(), r.ratio())

    def test_autojunk_boundary(self):
        for n in (198, 199, 200, 201, 202):
            b = "ab" * (n // 2) + "c" * (n % 2)
            a = "ba" * (n // 2)
            for aj in (True, False):
                m, r = Mine(None, a, b, autojunk=aj), Ref(None, a, b, autojunk=aj)
                self.assertEqual(tup(m.get_matching_blocks()), tup(r.get_matching_blocks()), n)
                self.assertEqual(m.bpopular, r.bpopular, n)

    def test_autojunk_lists(self):
        rnd = random.Random(9)
        for _ in range(10):
            a = [rnd.choice([1, 2, 3, 4, 5, 1, 1, 2]) for _ in range(260)]
            b = [rnd.choice([1, 2, 3, 4, 5, 1, 1, 2]) for _ in range(260)]
            self.assertEqual(Mine(None, a, b).get_opcodes(), Ref(None, a, b).get_opcodes())

    def test_internal_attributes(self):
        for a, b in pairs(10, 80, alphabet="ab cd", lo=3, hi=30):
            isj = lambda c: c == " "
            m, r = Mine(isj, a, b), Ref(isj, a, b)
            self.assertEqual((m.a, m.b, m.autojunk), (r.a, r.b, r.autojunk))
            self.assertIs(m.isjunk, isj)
            self.assertEqual(m.bjunk, r.bjunk)
            self.assertEqual(m.bpopular, r.bpopular)
            self.assertEqual(m.b2j, r.b2j)

    def test_set_seq_updates(self):
        m, r = Mine(None, "abcd", "bcde"), Ref(None, "abcd", "bcde")
        for step in range(5):
            self.assertEqual(tup(m.get_matching_blocks()), tup(r.get_matching_blocks()))
            self.assertEqual(m.ratio(), r.ratio())
            if step == 0:
                m.set_seq1("bcdx"); r.set_seq1("bcdx")
            elif step == 1:
                m.set_seq2("zbcd"); r.set_seq2("zbcd")
            elif step == 2:
                m.set_seqs("aaa", "aab"); r.set_seqs("aaa", "aab")
            elif step == 3:
                m.set_seq1("aaa"); r.set_seq1("aaa")
                self.assertEqual(m.get_opcodes(), r.get_opcodes())
        m, r = Mine(), Ref()
        self.assertEqual(m.ratio(), r.ratio())
        self.assertEqual(m.get_opcodes(), r.get_opcodes())

    def test_empty_inputs(self):
        for a, b in (("", ""), ("a", ""), ("", "a"), ([], []), ([1], []), ([], [1])):
            m, r = Mine(None, a, b), Ref(None, a, b)
            self.assertEqual(tup(m.get_matching_blocks()), tup(r.get_matching_blocks()))
            self.assertEqual(m.get_opcodes(), r.get_opcodes())
            self.assertEqual(list(m.get_grouped_opcodes()), list(r.get_grouped_opcodes()))
            self.assertEqual((m.ratio(), m.quick_ratio(), m.real_quick_ratio()), (r.ratio(), r.quick_ratio(), r.real_quick_ratio()))

    def test_lists_of_things(self):
        rnd = random.Random(11)
        for _ in range(150):
            pool = [1, "a", (1, 2), 2.5, None, "b", True]
            a = [rnd.choice(pool) for _ in range(rnd.randint(0, 12))]
            b = [rnd.choice(pool) for _ in range(rnd.randint(0, 12))]
            self.assertEqual(Mine(None, a, b).get_opcodes(), Ref(None, a, b).get_opcodes(), (a, b))

    def test_unhashable(self):
        for a, b in ((["a"], [["x"]]), ([[1]], [[1]])):
            with self.assertRaises(Exception) as c1:
                Ref(None, a, b).get_matching_blocks()
            with self.assertRaises(Exception) as c2:
                Mine(None, a, b).get_matching_blocks()
            self.assertIs(type(c1.exception), type(c2.exception))

    def test_find_longest_match_errors(self):
        for args in ((-1, 3, 0, 3), (0, 3, -1, 3), (0, 9, 0, 3), (0, 3, 0, 9), (2, 1, 0, 3)):
            r = m = None
            try:
                Ref(None, "abc", "abc").find_longest_match(*args)
            except Exception as e:
                r = type(e)
            try:
                Mine(None, "abc", "abc").find_longest_match(*args)
            except Exception as e:
                m = type(e)
            self.assertEqual(m, r, args)

    def test_get_matching_blocks_cached_same_object(self):
        m = Mine(None, "abcd", "abxd")
        self.assertEqual(m.get_matching_blocks(), m.get_matching_blocks())


class Close(unittest.TestCase):
    WORDS = ["apple", "ape", "peach", "puppy", "appel", "applesauce", "maple", "pineapple", "ample", "", "a", "aple", "APPLE", "apply", "happy", "papaya", "grape"]

    def test_close_matches(self):
        for word in ("appel", "apple", "pap", "", "z", "ape", "happle", "APPLE"):
            for n in (1, 2, 3, 5, 20):
                for cutoff in (0.0, 0.3, 0.6, 0.8, 1.0):
                    self.assertEqual(get_close_matches(word, self.WORDS, n, cutoff), difflib.get_close_matches(word, self.WORDS, n, cutoff), (word, n, cutoff))

    def test_defaults_and_iterables(self):
        self.assertEqual(get_close_matches("appel", self.WORDS), difflib.get_close_matches("appel", self.WORDS))
        self.assertEqual(get_close_matches("appel", iter(self.WORDS)), difflib.get_close_matches("appel", iter(self.WORDS)))
        self.assertEqual(get_close_matches("appel", []), [])

    def test_ties_keep_order(self):
        poss = ["abcx", "abcy", "abcz", "abcw", "abcv"]
        self.assertEqual(get_close_matches("abc", poss, 5, 0.1), difflib.get_close_matches("abc", poss, 5, 0.1))
        self.assertEqual(get_close_matches("abc", poss, 2, 0.1), difflib.get_close_matches("abc", poss, 2, 0.1))

    def test_errors(self):
        for n, cutoff in ((0, 0.6), (-1, 0.6), (3, -0.1), (3, 1.1), (0.5, 0.6)):
            r = m = None
            try:
                difflib.get_close_matches("a", ["a"], n, cutoff)
            except Exception as e:
                r = type(e)
            try:
                get_close_matches("a", ["a"], n, cutoff)
            except Exception as e:
                m = type(e)
            self.assertEqual(m, r, (n, cutoff))

    def test_random_words(self):
        rnd = random.Random(12)
        for _ in range(100):
            poss = [rnd_seq(rnd, "abcde", 1, 7) for _ in range(rnd.randint(0, 10))]
            w = rnd_seq(rnd, "abcde", 0, 7)
            self.assertEqual(get_close_matches(w, poss, 3, 0.4), difflib.get_close_matches(w, poss, 3, 0.4), (w, poss))


def lines(rnd, n, alphabet="abcdefgh"):
    return [rnd.choice(alphabet) * rnd.randint(1, 2) + "\n" for _ in range(n)]


def mutate(rnd, a):
    b = list(a)
    for _ in range(rnd.randint(0, 6)):
        op = rnd.random()
        if b and op < .35:
            del b[rnd.randrange(len(b))]
        elif op < .7:
            b.insert(rnd.randint(0, len(b)), rnd.choice("xyzw") + "\n")
        elif b:
            b[rnd.randrange(len(b))] = rnd.choice("xyzw") + "\n"
    return b


class Formats(unittest.TestCase):
    def cases(self, seed, count=150):
        rnd = random.Random(seed)
        for _ in range(count):
            a = lines(rnd, rnd.randint(0, 25))
            b = mutate(rnd, a) if rnd.random() < .8 else lines(rnd, rnd.randint(0, 12))
            yield a, b

    def test_unified_default(self):
        for a, b in self.cases(20):
            self.assertEqual(list(unified_diff(a, b)), list(difflib.unified_diff(a, b)), (a, b))

    def test_unified_headers(self):
        for a, b in self.cases(21, 60):
            self.assertEqual(list(unified_diff(a, b, "a.txt", "b.txt")), list(difflib.unified_diff(a, b, "a.txt", "b.txt")))
            self.assertEqual(list(unified_diff(a, b, "a.txt", "b.txt", "2020-01-01", "2021-02-02")),
                             list(difflib.unified_diff(a, b, "a.txt", "b.txt", "2020-01-01", "2021-02-02")))
            self.assertEqual(list(unified_diff(a, b, fromfile="only")), list(difflib.unified_diff(a, b, fromfile="only")))
            self.assertEqual(list(unified_diff(a, b, fromfiledate="d")), list(difflib.unified_diff(a, b, fromfiledate="d")))

    def test_unified_context(self):
        for n in (0, 1, 2, 3, 5, 10):
            for a, b in self.cases(22 + n, 60):
                self.assertEqual(list(unified_diff(a, b, "x", "y", n=n)), list(difflib.unified_diff(a, b, "x", "y", n=n)), (a, b, n))

    def test_unified_lineterm(self):
        for lt in ("", "\r\n", "|"):
            for a, b in self.cases(30, 40):
                a2 = [x.rstrip("\n") for x in a]; b2 = [x.rstrip("\n") for x in b]
                self.assertEqual(list(unified_diff(a2, b2, "f", "g", lineterm=lt)), list(difflib.unified_diff(a2, b2, "f", "g", lineterm=lt)))
                self.assertEqual(list(unified_diff(a, b, "f", "g", lineterm=lt)), list(difflib.unified_diff(a, b, "f", "g", lineterm=lt)))

    def test_unified_ranges(self):
        for a, b in (([], ["x\n"]), (["x\n"], []), (["x\n"], ["x\n"]), ([], []), (["a\n"], ["b\n"]), (["a\n", "b\n"], ["a\n"]),
                     (["a\n"] * 10, ["a\n"] * 9 + ["b\n"]), (["a\n"], ["a\n", "b\n"]), (["l%d\n" % i for i in range(30)], ["l%d\n" % i for i in range(30) if i not in (5, 25)])):
            for n in (0, 1, 3):
                self.assertEqual(list(unified_diff(a, b, "f", "g", n=n)), list(difflib.unified_diff(a, b, "f", "g", n=n)), (a, b, n))

    def test_unified_is_generator(self):
        g = unified_diff(["a\n"], ["b\n"])
        self.assertTrue(hasattr(g, "__next__"))

    def test_context_default(self):
        for a, b in self.cases(40):
            self.assertEqual(list(context_diff(a, b)), list(difflib.context_diff(a, b)), (a, b))

    def test_context_headers_and_n(self):
        for n in (0, 1, 3, 7):
            for a, b in self.cases(41 + n, 50):
                self.assertEqual(list(context_diff(a, b, "a.txt", "b.txt", "D1", "D2", n=n)), list(difflib.context_diff(a, b, "a.txt", "b.txt", "D1", "D2", n=n)), (a, b, n))

    def test_context_ranges(self):
        for a, b in (([], ["x\n"]), (["x\n"], []), (["x\n"], ["x\n"]), ([], []), (["a\n"], ["b\n"]), (["a\n", "b\n"], ["a\n"]), (["a\n"], ["a\n", "b\n"]),
                     (["a\n", "b\n", "c\n"], ["a\n", "x\n", "c\n"]), (["a\n", "b\n", "c\n", "d\n"], ["a\n", "d\n"])):
            for n in (0, 1, 3):
                self.assertEqual(list(context_diff(a, b, "f", "g", n=n)), list(difflib.context_diff(a, b, "f", "g", n=n)), (a, b, n))

    def test_context_lineterm(self):
        for lt in ("", "\r\n"):
            for a, b in self.cases(50, 30):
                a2 = [x.rstrip("\n") for x in a]; b2 = [x.rstrip("\n") for x in b]
                self.assertEqual(list(context_diff(a2, b2, "f", "g", lineterm=lt)), list(difflib.context_diff(a2, b2, "f", "g", lineterm=lt)))

    def test_formats_with_real_text(self):
        old = """def f(x):
    if x > 1:
        return x * 2
    return x
""".splitlines(True)
        new = """def f(x, y=0):
    if x > 1:
        return x * 2 + y
    # comment
    return x
""".splitlines(True)
        self.assertEqual(list(unified_diff(old, new, "old.py", "new.py")), list(difflib.unified_diff(old, new, "old.py", "new.py")))
        self.assertEqual(list(context_diff(old, new, "old.py", "new.py")), list(difflib.context_diff(old, new, "old.py", "new.py")))


class Meta(unittest.TestCase):
    def test_no_forbidden_imports(self):
        root = os.path.dirname(tinydiff.__file__)
        for dp, _, fns in os.walk(root):
            for fn in fns:
                if fn.endswith(".py"):
                    src = open(os.path.join(dp, fn)).read()
                    self.assertIsNone(re.search(r"(?m)^\s*(import|from)\s+difflib\b|__import__|importlib", src), fn)


if __name__ == "__main__":
    unittest.main()
