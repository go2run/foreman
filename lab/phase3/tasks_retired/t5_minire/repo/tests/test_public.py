import unittest

import minire


class Public(unittest.TestCase):
    def test_literals_and_dot(self):
        m = minire.match("a.c", "abcd")
        self.assertEqual((m.group(), m.span()), ("abc", (0, 3)))
        self.assertIsNone(minire.match("a.c", "a\nc"))

    def test_search(self):
        m = minire.search(r"\d+", "ab 123 45")
        self.assertEqual(m.span(), (3, 6))

    def test_classes(self):
        self.assertEqual(minire.findall(r"[a-c]+", "abxcab"), ["ab", "cab"])
        self.assertEqual(minire.findall(r"[^a-c ]", "ab xy"), ["x", "y"])

    def test_greedy_vs_lazy(self):
        self.assertEqual(minire.match("a.*b", "axbxb").group(), "axbxb")
        self.assertEqual(minire.match("a.*?b", "axbxb").group(), "axb")

    def test_groups(self):
        m = minire.match(r"(a)(b)?(c)", "ac")
        self.assertEqual(m.groups(), ("a", None, "c"))
        self.assertEqual(m.span(2), (-1, -1))

    def test_alternation(self):
        self.assertEqual(minire.match("a|ab", "ab").group(), "a")
        self.assertEqual(minire.fullmatch("a|ab", "ab").group(), "ab")

    def test_findall_groups(self):
        self.assertEqual(minire.findall(r"(\w)(\d)", "a1 b2"), [("a", "1"), ("b", "2")])

    def test_sub(self):
        self.assertEqual(minire.sub(r"(\w+)@(\w+)", r"\2 at \1", "joe@home"), "home at joe")

    def test_bad_pattern(self):
        with self.assertRaises(minire.RegexError):
            minire.compile("(ab")


if __name__ == "__main__":
    unittest.main()
