import unittest

from tinydiff import SequenceMatcher, get_close_matches, unified_diff


class Public(unittest.TestCase):
    def test_matching_blocks(self):
        s = SequenceMatcher(None, "abxcd", "abcd")
        self.assertEqual([tuple(m) for m in s.get_matching_blocks()], [(0, 0, 2), (3, 2, 2), (5, 4, 0)])

    def test_opcodes(self):
        s = SequenceMatcher(None, "qabxcd", "abycdf")
        self.assertEqual(s.get_opcodes(), [("delete", 0, 1, 0, 0), ("equal", 1, 3, 0, 2), ("replace", 3, 4, 2, 3),
                                           ("equal", 4, 6, 3, 5), ("insert", 6, 6, 5, 6)])

    def test_ratio(self):
        self.assertAlmostEqual(SequenceMatcher(None, "abcd", "bcde").ratio(), 0.75)

    def test_longest_match(self):
        s = SequenceMatcher(None, " abcd", "abcd abcd")
        self.assertEqual(tuple(s.find_longest_match(0, 5, 0, 9)), (0, 4, 5))

    def test_close_matches(self):
        self.assertEqual(get_close_matches("appel", ["ape", "apple", "peach", "puppy"]), ["apple", "ape"])

    def test_unified(self):
        got = list(unified_diff(["a\n", "b\n", "c\n"], ["a\n", "x\n", "c\n"], "f1", "f2"))
        self.assertEqual(got, ["--- f1\n", "+++ f2\n", "@@ -1,3 +1,3 @@\n", " a\n", "-b\n", "+x\n", " c\n"])


if __name__ == "__main__":
    unittest.main()
