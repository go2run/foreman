import unittest

import tinywrap


class Public(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(tinywrap.wrap("The quick brown fox jumps over the lazy dog", 15),
                         ["The quick brown", "fox jumps over", "the lazy dog"])

    def test_fill(self):
        self.assertEqual(tinywrap.fill("one two three four", 9), "one two\nthree\nfour")

    def test_long_word(self):
        self.assertEqual(tinywrap.wrap("abcdefghij", 4), ["abcd", "efgh", "ij"])
        self.assertEqual(tinywrap.wrap("abcdefghij", 4, break_long_words=False), ["abcdefghij"])

    def test_hyphens(self):
        self.assertEqual(tinywrap.wrap("a well-known fact", 10), ["a well-", "known fact"])

    def test_indent_options(self):
        self.assertEqual(tinywrap.wrap("aaa bbb ccc", 8, initial_indent="> ", subsequent_indent="  "), ["> aaa", "  bbb", "  ccc"])

    def test_shorten(self):
        self.assertEqual(tinywrap.shorten("Hello  world, how are you", width=14), "Hello [...]")

    def test_dedent_indent(self):
        self.assertEqual(tinywrap.dedent("  a\n    b\n"), "a\n  b\n")
        self.assertEqual(tinywrap.indent("a\n\nb\n", "# "), "# a\n\n# b\n")

    def test_errors(self):
        with self.assertRaises(ValueError):
            tinywrap.wrap("x", 0)


if __name__ == "__main__":
    unittest.main()
