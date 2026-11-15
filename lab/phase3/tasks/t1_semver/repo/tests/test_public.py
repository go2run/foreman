import unittest

from semverkit import Range, Version, max_satisfying, satisfies


class PublicRangeTests(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3"))
        self.assertFalse(satisfies("1.2.4", "1.2.3"))

    def test_simple_comparators(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.3 <2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.2.3 <2.0.0"))
        self.assertTrue(satisfies("0.9.0", "<1.0.0"))

    def test_caret(self):
        self.assertTrue(satisfies("1.9.9", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))
        self.assertFalse(satisfies("1.2.2", "^1.2.3"))

    def test_tilde(self):
        self.assertTrue(satisfies("1.2.9", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))

    def test_x_range(self):
        self.assertTrue(satisfies("1.7.0", "1.x"))
        self.assertFalse(satisfies("2.0.0", "1.x"))
        self.assertTrue(satisfies("42.0.0", "*"))

    def test_union(self):
        r = Range("^1.0.0 || ^3.0.0")
        self.assertTrue(r.matches("3.4.0"))
        self.assertFalse(r.matches("2.4.0"))

    def test_hyphen(self):
        self.assertTrue(satisfies("2.3.4", "1.2.3 - 2.3.4"))
        self.assertFalse(satisfies("2.3.5", "1.2.3 - 2.3.4"))

    def test_prerelease_excluded_by_default(self):
        self.assertFalse(satisfies("1.5.0-beta", "^1.2.3"))

    def test_normalized_caret(self):
        self.assertEqual(str(Range("^1.2.3")), ">=1.2.3 <2.0.0-0")

    def test_max_satisfying(self):
        self.assertEqual(max_satisfying(["1.2.3", "1.4.0", "2.0.0"], "^1.0.0"), "1.4.0")
        self.assertIsNone(max_satisfying(["0.1.0"], "^1.0.0"))

    def test_invalid_spec(self):
        with self.assertRaises(ValueError):
            Range("not a range")

    def test_version_object_accepted(self):
        self.assertTrue(Range(">=1.0.0").matches(Version.parse("1.0.1")))


if __name__ == "__main__":
    unittest.main()
