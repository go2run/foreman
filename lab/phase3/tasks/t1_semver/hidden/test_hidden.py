import unittest

from semverkit import Range, Version, max_satisfying, satisfies


def norm(spec):
    return str(Range(spec))


class HiddenNormalization(unittest.TestCase):
    def test_exact_prints_equals(self):
        self.assertEqual(norm("1.2.3"), "=1.2.3")
        self.assertEqual(norm("=v1.2.3"), "=1.2.3")

    def test_star_and_empty(self):
        self.assertEqual(norm("*"), "*")
        self.assertEqual(norm(""), "*")
        self.assertEqual(norm("x"), "*")

    def test_x_ranges(self):
        self.assertEqual(norm("1"), ">=1.0.0 <2.0.0-0")
        self.assertEqual(norm("1.x.x"), ">=1.0.0 <2.0.0-0")
        self.assertEqual(norm("1.2.*"), ">=1.2.0 <1.3.0-0")
        self.assertEqual(norm("1.x.3"), ">=1.0.0 <2.0.0-0")

    def test_partial_comparators(self):
        self.assertEqual(norm(">1"), ">=2.0.0")
        self.assertEqual(norm(">1.2"), ">=1.3.0")
        self.assertEqual(norm(">=1.2"), ">=1.2.0")
        self.assertEqual(norm("<1.2"), "<1.2.0-0")
        self.assertEqual(norm("<=1"), "<2.0.0-0")
        self.assertEqual(norm("<=1.2"), "<1.3.0-0")

    def test_star_with_operator(self):
        self.assertEqual(norm(">=*"), "*")
        with self.assertRaises(ValueError):
            Range(">*")

    def test_tilde_forms(self):
        self.assertEqual(norm("~1.2"), ">=1.2.0 <1.3.0-0")
        self.assertEqual(norm("~1"), ">=1.0.0 <2.0.0-0")
        self.assertEqual(norm("~0.2.3"), ">=0.2.3 <0.3.0-0")
        self.assertEqual(norm("~1.2.3-beta.2"), ">=1.2.3-beta.2 <1.3.0-0")
        self.assertEqual(norm("~1.2.x"), ">=1.2.0 <1.3.0-0")

    def test_caret_zero_forms(self):
        self.assertEqual(norm("^0.2.3"), ">=0.2.3 <0.3.0-0")
        self.assertEqual(norm("^0.0.3"), ">=0.0.3 <0.0.4-0")
        self.assertEqual(norm("^0.2"), ">=0.2.0 <0.3.0-0")
        self.assertEqual(norm("^0.0"), ">=0.0.0 <0.1.0-0")
        self.assertEqual(norm("^0"), ">=0.0.0 <1.0.0-0")
        self.assertEqual(norm("^1.x"), ">=1.0.0 <2.0.0-0")

    def test_caret_prerelease(self):
        self.assertEqual(norm("^1.2.3-beta.2"), ">=1.2.3-beta.2 <2.0.0-0")
        self.assertEqual(norm("^0.0.3-beta"), ">=0.0.3-beta <0.0.4-0")

    def test_hyphen_partials(self):
        self.assertEqual(norm("1.2 - 2.3.4"), ">=1.2.0 <=2.3.4")
        self.assertEqual(norm("1.2.3 - 2"), ">=1.2.3 <3.0.0-0")
        self.assertEqual(norm("1.2.3 - 2.3"), ">=1.2.3 <2.4.0-0")

    def test_spacing_and_union(self):
        self.assertEqual(norm("^1.2 || >= 3"), ">=1.2.0 <2.0.0-0 || >=3.0.0")
        self.assertEqual(norm(">= 1.2.3   < 1.5"), ">=1.2.3 <1.5.0-0")

    def test_build_metadata_dropped(self):
        self.assertEqual(norm(">=1.2.3+build.5"), ">=1.2.3")


class HiddenMatching(unittest.TestCase):
    def test_caret_zero_matching(self):
        self.assertTrue(satisfies("0.2.9", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))
        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))

    def test_partial_greater(self):
        self.assertFalse(satisfies("1.9.9", ">1"))
        self.assertTrue(satisfies("2.0.0", ">1"))
        self.assertFalse(satisfies("1.2.9", ">1.2"))

    def test_partial_less_equal(self):
        self.assertTrue(satisfies("1.9.9", "<=1"))
        self.assertFalse(satisfies("2.0.0", "<=1"))

    def test_prerelease_same_tuple_allowed(self):
        self.assertTrue(satisfies("1.2.3-beta.3", ">=1.2.3-beta.2 <1.3.0"))
        self.assertTrue(satisfies("1.2.3-beta.3", "^1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.3-alpha", "^1.2.3-beta.2"))

    def test_prerelease_other_tuple_rejected(self):
        self.assertFalse(satisfies("1.2.4-beta", ">=1.2.3-beta.2 <1.3.0"))
        self.assertFalse(satisfies("3.0.0-rc.1", ">=2.0.0"))

    def test_include_prerelease(self):
        self.assertTrue(satisfies("1.2.4-beta", "^1.2.3", include_prerelease=True))
        self.assertTrue(satisfies("3.0.0-rc.1", ">=2.0.0", include_prerelease=True))

    def test_upper_bound_excludes_prereleases_of_next(self):
        self.assertFalse(satisfies("2.0.0-alpha", "^1.2.3", include_prerelease=True))
        self.assertFalse(satisfies("1.3.0-0", "~1.2.3", include_prerelease=True))
        self.assertFalse(satisfies("2.0.0-alpha", "1.x", include_prerelease=True))

    def test_prerelease_rule_is_per_set(self):
        r = Range(">=1.0.0-rc.1 <1.0.0 || >=2.0.0")
        self.assertTrue(r.matches("1.0.0-rc.2"))
        self.assertFalse(r.matches("2.1.0-rc.1"))

    def test_hyphen_upper_partial(self):
        self.assertTrue(satisfies("2.9.9", "1.2.3 - 2"))
        self.assertFalse(satisfies("3.0.0", "1.2.3 - 2"))
        self.assertTrue(satisfies("2.3.9", "1.2.3 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2.3 - 2.3"))

    def test_build_metadata_ignored(self):
        self.assertTrue(satisfies("1.2.3+build.9", "1.2.3"))
        self.assertTrue(satisfies("1.2.3", "=1.2.3+other"))

    def test_v_prefix(self):
        self.assertTrue(satisfies("v1.2.3", "^v1.0.0"))

    def test_invalid_version_raises(self):
        with self.assertRaises(ValueError):
            satisfies("1.2", "^1.0.0")
        with self.assertRaises(ValueError):
            Range("^1.0.0").matches("banana")


class HiddenInvalid(unittest.TestCase):
    def test_invalid_specs(self):
        for spec in ["1.2.3.4", ">=", "^", "a.b.c", "1.02.3", "=>1.2.3", "1.2.3 -", "1.2-beta", ">=1.2.3 <", "~"]:
            with self.subTest(spec=spec):
                with self.assertRaises(ValueError):
                    Range(spec)


class HiddenMaxSatisfying(unittest.TestCase):
    def test_skips_invalid(self):
        self.assertEqual(max_satisfying(["1.2.3", "junk", "1.3.0", "1.3"], "^1.0.0"), "1.3.0")

    def test_returns_first_of_equal(self):
        self.assertEqual(max_satisfying(["1.2.3", "v1.2.3+build", "1.0.0"], "^1.0.0"), "1.2.3")

    def test_prerelease_handling(self):
        vs = ["1.2.3", "1.2.4-beta", "1.2.3-rc.1"]
        self.assertEqual(max_satisfying(vs, "^1.2.0"), "1.2.3")
        self.assertEqual(max_satisfying(vs, "^1.2.0", include_prerelease=True), "1.2.4-beta")

    def test_returns_original_object(self):
        v = Version.parse("1.5.0")
        self.assertIs(max_satisfying([Version.parse("1.0.0"), v], ">=1"), v)

    def test_invalid_spec_raises(self):
        with self.assertRaises(ValueError):
            max_satisfying(["1.0.0"], "=>1")


if __name__ == "__main__":
    unittest.main()
