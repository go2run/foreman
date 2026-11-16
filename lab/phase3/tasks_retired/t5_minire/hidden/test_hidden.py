import re
import unittest

import minire


def sm(m):
    if m is None:
        return None
    return (m.span(), m.groups(), tuple(m.span(i) for i in range(1, len(m.groups()) + 1)))


class Base(unittest.TestCase):
    def check(self, pattern, strings):
        rp, mp = re.compile(pattern), minire.compile(pattern)
        for s in strings:
            for f in ("match", "search", "fullmatch"):
                self.assertEqual(sm(getattr(mp, f)(s)), sm(getattr(rp, f)(s)), (pattern, s, f))
            self.assertEqual(mp.findall(s), rp.findall(s), (pattern, s, "findall"))
            self.assertEqual([sm(m) for m in mp.finditer(s)], [sm(m) for m in rp.finditer(s)], (pattern, s, "finditer"))
            self.assertEqual(mp.sub("<\\g<0>>", s), rp.sub("<\\g<0>>", s), (pattern, s, "sub"))


S = ["", "a", "ab", "abc", "aab", "abab", "aaa", "ba", "b", "xaby", "a b", "abcabc", "aXb\n", "x\ny", "_a1 b2"]


class Hidden(Base):
    def test_literals(self):
        self.check("abc", S)
        self.check("a.b", S)
        self.check(r"a\.b", ["a.b", "axb"])

    def test_classes(self):
        for p in ("[ab]", "[^ab]", "[a-c]+", r"[\d_]+", r"[^\s]+", "[]a]+", "[a-]+", r"[\w-]+", "[.]"):
            self.check(p, S + ["]a", "a-b", "1_2", ".."])

    def test_escapes(self):
        for p in (r"\d+", r"\D+", r"\w+", r"\W+", r"\s+", r"\S+", r"a\tb", r"\n"):
            self.check(p, S + ["a\tb", "12 34", "!!", " "])

    def test_greedy(self):
        for p in ("a*", "a+", "a?", "a*b", "(a+)(a*)", "a{2}", "a{1,2}", "a{2,}", "a{,2}", "(ab){2}", "(ab){1,}"):
            self.check(p, S)

    def test_lazy(self):
        for p in ("a*?", "a+?", "a??", "a*?b", "(a+?)(a*)", "a{1,3}?", "a{2,}?", "(a|ab)*?c", "<.+?>"):
            self.check(p, S + ["<a><b>", "aabc", "abac"])

    def test_brace_literals(self):
        for p in ("a{", "a{x}", "a{1,x}", "{", "a{}", "x{1", "a{,}b"):
            if p == "a{,}b":
                continue
            self.check(p, ["a{", "a{x}", "{", "a{}", "x{1", "a{1,x}", "aa"])

    def test_alternation_priority(self):
        for p in ("a|ab", "ab|a", "(a|ab)(c|bcd)", "(a|ab)*", "(?:a|b)+", "a||b", "(|a)+", "x(a|)y"):
            self.check(p, S + ["abcd", "xay", "xy"])

    def test_fullmatch_backtracking(self):
        for p, ss in (("a|ab", ["ab"]), ("(a*)(ab)*b*", ["aab", "abab", "aabb", "b"]),
                      (".*?c", ["abc", "abcabc"]), ("(a|ab)(c|bcd)", ["abcd"]), ("a*?", ["aaa"]),
                      ("(a+)(a+)", ["aaa"]), ("a?a?a?aaa", ["aaa"])):
            self.check(p, ss)

    def test_groups_numbering(self):
        for p in ("(a)(b)(c)", "((a)(b))c", "(a(b(c)))", "(a)|(b)", "((a)|(b))+", "(?:(a)|b)*", "(a)?(b)?"):
            self.check(p, S + ["abc", "abcabc", "aba"])

    def test_repeated_group_captures(self):
        for p in ("(a|b)*", "(a|b)+c", "(ab|a)*", "(a)|(b)", "((a)|(b))*", "(?:(a)|(b))+", "(a*)+", "(a+)*b", "(a?)*", "(a|b)*?c"):
            self.check(p, S + ["abc", "bbbc", "abab", "aabbc"])

    def test_nonparticipating(self):
        m = minire.match(r"(a)|(b)", "b")
        self.assertEqual(m.groups(), (None, "b"))
        self.assertEqual(m.groups("-"), ("-", "b"))
        self.assertEqual(m.span(1), (-1, -1))
        self.assertIsNone(m.group(1))
        self.assertEqual(m.group(0, 2), ("b", "b"))

    def test_match_api(self):
        p = minire.compile(r"(\w)(\d)?")
        m = p.search("  a1 ")
        self.assertEqual((m.start(), m.end(), m.start(1), m.end(2)), (2, 4, 2, 4))
        self.assertEqual(m.string, "  a1 ")
        self.assertIs(m.re, p)
        self.assertEqual(p.groups, 2)
        self.assertEqual(p.pattern, r"(\w)(\d)?")
        with self.assertRaises(IndexError):
            m.group(3)
        with self.assertRaises(IndexError):
            m.span(-1)

    def test_anchors(self):
        for p in ("^a", "a$", "^$", "^a*$", "(^|b)a", "a($|b)", "^", "$", "a^", "$a"):
            self.check(p, S + ["a\n", "\n", "ba", "b\na"])

    def test_word_boundary(self):
        for p in (r"\b", r"\bab", r"ab\b", r"\Bb", r"\b\w+\b", r"\w+\B", r"a\b.", r"\B"):
            self.check(p, ["ab", "a b", " ab ", "a-b", "_a", "x ab y", "ab_", "a1 b"])

    def test_backrefs(self):
        for p in (r"(a)\1", r"(a+)\1", r"(\w)\1+", r"(a)|b\1", r"(a)?\1", r"(a)?b\1", r"(\w+) \1", r"(a|b)\1*", r"((a)\2)+"):
            self.check(p, ["aa", "aaa", "aaaa", "b", "ab", "bb", "abab", "foo foo", "aa aa", "bbba", "aaaa a"])

    def test_empty_matches(self):
        for p in ("", "a*", "x*", "|a", "a|", "(a*)*b?", r"\b", "^", "$", "a*?", "(?:)", "(a|)", "b*|a"):
            self.check(p, ["", "a", "aa", "baab", "abxd", "xx", "b ba"])

    def test_findall_shapes(self):
        self.assertEqual(minire.findall(r"\d", "a1b2"), ["1", "2"])
        self.assertEqual(minire.findall(r"(\d)", "a1b2"), ["1", "2"])
        self.assertEqual(minire.findall(r"(\d)(\w)?", "a1b2"), [("1", "b"), ("2", "")])
        self.assertEqual(minire.findall(r"(a)|(b)", "ab"), [("a", ""), ("", "b")])
        self.assertEqual(minire.findall(r"(a)?b", "bab"), ["", "a"])
        self.assertEqual(minire.findall("|a", "a"), ["", "a", ""])

    def test_sub_templates(self):
        cases = [(r"(a)(b)?", r"[\1|\2]", "ab a"), (r"(a)", r"\g<1>\g<1>", "banana"), (r"a", r"\\", "aa"),
                 (r"a", r"\n", "a"), (r"a", r"\t.", "a"), (r"(a)|b", r"<\1>", "ab"), (r"a", "x\\g<0>x", "aba"),
                 (r"", "-", "abc"), (r"x*", "-", "abxd"), (r"a*", "X", "baac")]
        for p, r, s in cases:
            self.assertEqual(minire.sub(p, r, s), re.sub(p, r, s), (p, r, s))

    def test_sub_count(self):
        self.assertEqual(minire.sub("a", "b", "aaaa", 2), "bbaa")
        self.assertEqual(minire.sub("a*", "-", "baac", count=2), re.sub("a*", "-", "baac", count=2))
        self.assertEqual(minire.compile("a").sub("b", "aaa", 0), "bbb")
        self.assertEqual(minire.sub("x", "y", "abc"), "abc")

    def test_sub_bad_templates(self):
        for r in (r"\2", r"\g<2>", r"\q", "\\", r"\g<x>", r"\g<1"):
            with self.assertRaises(minire.RegexError, msg=r):
                minire.sub("(a)", r, "a") if r not in (r"\2", r"\g<2>") else minire.sub("a", r, "a")

    def test_bad_patterns(self):
        for p in ("(", ")", "(a", "a)", "*a", "+", "a**", "[a", "[b-a]", "(?P", r"\1", r"(a\1)", "\\", r"\q",
                  "a{3,2}", "?", "(*)", "a|*"):
            with self.assertRaises(minire.RegexError, msg=p):
                minire.compile(p)

    def test_nested_quantifiers(self):
        for p in ("(a+)+b", "(a|b)+?c", "(ab?)+", "(a{1,2}b?){2}", "((a)|b){2,3}", "(?:ab|a)+?c?", "a+?a+?", "(a+?)+"):
            self.check(p, S + ["aaab", "aabc", "abab", "aaaa", "aab" * 3])

    def test_backtracking_stress(self):
        s = "ab" * 20
        for p in (r"(a|b)*", r"(ab)*", r"(?:a|b)*c", r".*b.*b.*b", r"(.*)(.*)(.*)", r"^(a|ab)*$", r"(a*)*c?"):
            self.check(p, [s, s + "c", s[:-1]])

    def test_long_string(self):
        s = "x" * 80
        self.assertEqual(minire.fullmatch(".*", s).span(), (0, 80))
        self.assertEqual(len(minire.findall("x", s)), 80)
        self.assertEqual(minire.sub("x", "y", s), "y" * 80)
        self.assertEqual(minire.search("x*$", s).span(), (0, 80))
        self.assertEqual(minire.match("(x)+", s).span(), (0, 80))

    def test_unicode_and_dotall(self):
        for p in (".", ".+", "[^a]", "[a-z]+"):
            self.check(p, ["é", "aé\n", "日本 語", " x"])

    def test_module_functions_cache_free(self):
        self.assertEqual(minire.match("a", "ab").span(), (0, 1))
        self.assertIsNone(minire.match("b", "ab"))
        self.assertEqual(minire.search("b", "ab").span(), (1, 2))
        self.assertIsNone(minire.fullmatch("a", "ab"))
        self.assertEqual(minire.findall("a", "aba"), ["a", "a"])


T2 = ["", "a", "ab", "abc", "foobar", "foo bar", "barfoo", "aaa", "AbC", "a\nb", "x\n", "ab\ncd\n", "12ab34", "aXbxA", "abab", "bb", "a1b2c3"]


class Extensions(Base):
    def test_named_groups(self):
        for p in (r"(?P<x>a)", r"(?P<x>a)(?P<y>b)?", r"(?P<x>\w)(?P=x)", r"(?P<first>a|b)(?P<second>\d)?", r"(?P<_n1>a)+"):
            self.check(p, T2 + ["aa", "bb", "a1"])

    def test_named_group_api(self):
        p = minire.compile(r"(?P<w>\w+) (?P<n>\d+)?(x)")
        m = p.search("hi  foo x")
        self.assertIsNotNone(m)
        m = p.search("foo 12x")
        self.assertEqual(m.group("w"), "foo")
        self.assertEqual(m.group("n", 3), ("12", "x"))
        self.assertEqual(m.span("n"), (4, 6))
        self.assertEqual((m.start("w"), m.end("n")), (0, 6))
        self.assertEqual(m.groupdict(), {"w": "foo", "n": "12"})
        self.assertEqual(p.groupindex, {"w": 1, "n": 2})
        m2 = p.search("foo x")
        self.assertEqual(m2.groupdict("-"), {"w": "foo", "n": "-"})
        with self.assertRaises(IndexError):
            m.group("zzz")

    def test_named_sub(self):
        self.assertEqual(minire.sub(r"(?P<a>\w)(?P<b>\d)", r"\g<b>\g<a>", "a1 b2"), "1a 2b")
        with self.assertRaises(minire.RegexError):
            minire.sub(r"(?P<a>x)", r"\g<nope>", "x")

    def test_named_errors(self):
        for p in ("(?P<1a>x)", "(?P<a>x)(?P<a>y)", "(?P=a)", "(?P<a>x(?P=a))", "(?P<a", "(?P<>x)", "(?Px)"):
            with self.assertRaises(minire.RegexError, msg=p):
                minire.compile(p)

    def test_lookahead(self):
        for p in (r"a(?=b)", r"a(?!b)", r"\w+(?=\d)", r"(?=(a))a", r"(?=a)", r"(?!a)b", r"(?=ab)(a)", r"a(?=b)b", r"(?!x)", r"\b(?=\w)"):
            self.check(p, T2)

    def test_lookahead_captures(self):
        m = minire.match(r"(?=(\w+))\w", "abc")
        self.assertEqual(m.groups(), ("abc",))
        m = minire.match(r"(?!(x))a", "ab")
        self.assertEqual(m.groups(), (None,))
        self.check(r"(?=(a))(a|b)", ["ab", "b"])

    def test_lookbehind(self):
        for p in (r"(?<=a)b", r"(?<!a)b", r"(?<=foo)bar", r"(?<!foo)bar", r"(?<=a|b)c", r"(?<=\d)[a-z]", r"(?<=^)a", r"(?<=ab)", r"(?<![a-z])\d", r"(?<=(a))b", r"\b(?<=\w)", r"(?<=a{2})a"):
            self.check(p, T2 + ["bc", "ac", "1a", "a1", "aaa", "xaab"])

    def test_lookbehind_edges(self):
        self.assertIsNone(minire.search(r"(?<=ab)c", "c"))
        self.assertEqual(minire.search(r"(?<!ab)c", "c").span(), (0, 1))
        self.assertEqual(minire.findall(r"(?<=a)", "aa"), ["", ""])

    def test_lookbehind_variable_width(self):
        for p in (r"(?<=a*)b", r"(?<=a|bc)d", r"(?<=a+)b", r"(?<=(a)\1)b", r"(?<=a?)b", r"(?<!a{1,2})b", r"(?<=a(b|cd))e"):
            with self.assertRaises(minire.RegexError, msg=p):
                minire.compile(p)

    def test_atomic_groups(self):
        for p in (r"(?>a+)b", r"(?>a+)a", r"(?>a|ab)c", r"(?>ab|a)c", r"(?>(a+))b", r"(?>.*)b", r"x(?>a*)", r"(?>a*?)a", r"(?>(a)|b)+", r"(?>a|ab)(?:c|$)"):
            self.check(p, T2 + ["aaab", "aaa", "abc", "ac", "xaaa"])

    def test_possessive(self):
        for p in (r"a++b", r"a++a", r"a*+a", r"a?+a", r"a{1,2}+a", r"a{2}+", r"\w*+\d", r"\w++\d", r".*+b", r"(a|b)*+b", r"(?:ab)*+a", r"a*+"):
            self.check(p, T2 + ["aaab", "aaaa", "aab", "ab1", "ab12", "xaaa"])

    def test_possessive_and_lazy_distinct(self):
        self.assertEqual(minire.match(r"a*?a", "aa").group(), "a")
        self.assertIsNone(minire.match(r"a*+a", "aa"))
        self.assertEqual(minire.match(r"a++", "aaa").group(), "aaa")

    def test_bos_eos(self):
        for p in (r"\Aa", r"a\Z", r"\A\Z", r"\Aa*\Z", r"\Z", r"\A", r"(?:\A|b)a", r"a(?:\Z|b)"):
            self.check(p, T2 + ["a\n", "\n", "ba"])

    def test_flag_i(self):
        for p in (r"(?i)abc", r"(?i)[a-c]+", r"(?i)[^a]", r"(?i)(a)\1", r"(?i)\w+", r"(?i)a|B", r"(?i)x*"):
            self.check(p, T2 + ["ABC", "aA", "Aa", "xX"])

    def test_flag_s(self):
        for p in (r"(?s).", r"(?s)a.b", r"(?s).+", r"(?s)a.*$", r"(?s).*?b"):
            self.check(p, T2 + ["a\nb\n", "\n\n"])

    def test_flag_m(self):
        for p in (r"(?m)^a", r"(?m)b$", r"(?m)^$", r"(?m)^.*$", r"(?m)^\w+", r"(?m)$", r"(?m)^", r"(?m)a$\n^c"):
            self.check(p, T2 + ["ab\ncd", "\n\n", "a\nb\nc", "a\nc"])

    def test_flag_combinations(self):
        for p in (r"(?is)A.B", r"(?im)^[a-z]+$", r"(?ms)^a.*c$", r"(?smi)^ab$"):
            self.check(p, ["a\nb", "A\nB", "ab\ncd", "AB\nCD", "ab", "a\nbc"])

    def test_flags_errors(self):
        for p in ("a(?i)b", "(?i)(?s)a", "(?x)a", "(?L)a", "(?i", "(?a)b", "(?i:a)", "(?)"):
            with self.assertRaises(minire.RegexError, msg=p):
                minire.compile(p)

    def test_flags_only_pattern(self):
        self.check("(?i)", ["", "a"])
        self.check("(?s)(?:)", ["", "a"])

    def test_findall_sub_with_extensions(self):
        self.assertEqual(minire.findall(r"(?i)[a-z]+(?=\d)", "ab1 CD2 ef"), re.findall(r"(?i)[a-z]+(?=\d)", "ab1 CD2 ef"))
        self.assertEqual(minire.sub(r"(?<=\d)(?=(?:\d{3})+\b)", ",", "1234567 89"), re.sub(r"(?<=\d)(?=(?:\d{3})+\b)", ",", "1234567 89"))
        self.assertEqual(minire.sub(r"(?m)^", "> ", "a\nb"), re.sub(r"(?m)^", "> ", "a\nb"))
        self.assertEqual(minire.findall(r"(?P<k>\w)=(?P<v>\d+)", "a=1 b=22"), re.findall(r"(?P<k>\w)=(?P<v>\d+)", "a=1 b=22"))
        self.assertEqual(minire.sub(r"\b(\w)(\w*)", r"\2\1", "ab cd"), "ba dc")

    def test_interactions(self):
        for p in (r"(?>(?=(a))a)b", r"(?<=(?P<x>a))b(?P=x)?", r"(?i)(?P<x>a)(?P=x)", r"(?m)(?<=^)a", r"(?s)(?<!\n)b", r"(?>a|ab)(?=c)",
                  r"(?i)(?<=A)b", r"(?=(?P<n>a))(?P=n)", r"(?:(?=a)|b)a*+"):
            self.check(p, T2 + ["aab", "abc", "aA", "AB", "ab\nb"])


if __name__ == "__main__":
    unittest.main()
