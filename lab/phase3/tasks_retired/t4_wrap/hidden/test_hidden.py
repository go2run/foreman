import itertools
import os
import re
import textwrap
import unittest

import tinywrap

TEXTS = [
    "",
    " ",
    "\n",
    "a",
    "Hello world",
    "The quick brown fox jumps over the lazy dog.",
    "  leading and trailing  spaces  ",
    "multiple    internal     spaces here",
    "line one\nline two\n\nline four after blank",
    "tabs\tin\ttext\tand\tmore\tof\tthem",
    "a well-known fact: re-do the semi-annual check-up of foo--bar and baz-",
    "pre-\npost-hyphen\nbreaks",
    "Supercalifragilisticexpialidocious is a very long word indeed",
    "x" * 50,
    "short " + "y" * 30 + " tail words follow",
    "Sentence one.  Sentence two!  Is it three?  Yes.\nMr. Smith went to Washington. He said hello.",
    "End of sentence.\nNext line after period. Another one.  Done!",
    "quoted \"sentence.\"  And 'another.'  Then (this.)  and that.)",
    "Dr.  Who? Not sure.  e.g. this one. i.e. that one.",
    "one-two-three-four-five-six-seven-eight-nine-ten",
    "---dashes--- and -leading and trailing- minus-signs -- spaced",
    "a-b c-d e-f g-h i-j k-l m-n o-p",
    "\tindented line\n\t\tdouble indented",
    "line with trailing space \nnext \n  \nlast",
    "vertical\x0btab and form\x0cfeed and\rcarriage",
    "word " * 40,
    "A B C D E F G H I J K L M N O P Q R S T U V W X Y Z",
    "numbers 1234567890 and 3.14159265358979 and 1,000,000.00 and $1,234.56",
    "unicode: café naïve 日本語のテキスト über-cool",
    "e-mail me at john.doe@example.com or visit http://example.com/a/very/long/path/to/resource?x=1&y=2",
    "ends with newline\n",
    "\n\nstarts with blank lines",
    "trailing hyphen word- next",
    "non-breaking space and em space",
]
WIDTHS = [1, 2, 3, 5, 8, 10, 15, 20, 30, 40, 70]


def both(text, width, **kw):
    # textwrap itself loops forever when an indent leaves no room for text; never feed it that
    if 0 < width <= max(len(kw.get("initial_indent", "")), len(kw.get("subsequent_indent", ""))):
        return [], []
    try:
        want = textwrap.wrap(text, width, **kw)
    except Exception as e:
        want = e
    try:
        got = tinywrap.wrap(text, width, **kw)
    except Exception as e:
        got = e
    return got, want


def same(got, want):
    if isinstance(want, Exception):
        return type(got) is type(want)
    return got == want


class Base(unittest.TestCase):
    def grid(self, texts=None, widths=None, **kw):
        for t in texts if texts is not None else TEXTS:
            for w in widths if widths is not None else WIDTHS:
                got, want = both(t, w, **kw)
                self.assertTrue(same(got, want), (t, w, kw, got, want))


class Wrap(Base):
    def test_defaults(self):
        self.grid()

    def test_default_width(self):
        for t in TEXTS:
            self.assertEqual(tinywrap.wrap(t), textwrap.wrap(t))
            self.assertEqual(tinywrap.fill(t), textwrap.fill(t))

    def test_fill(self):
        for t in TEXTS:
            for w in (3, 10, 25):
                self.assertEqual(tinywrap.fill(t, w), textwrap.fill(t, w), (t, w))

    def test_no_break_long_words(self):
        self.grid(break_long_words=False)

    def test_no_break_on_hyphens(self):
        self.grid(break_on_hyphens=False)

    def test_no_break_long_and_hyphens(self):
        self.grid(break_long_words=False, break_on_hyphens=False)

    def test_keep_whitespace(self):
        self.grid(drop_whitespace=False)

    def test_keep_whitespace_nobreak(self):
        self.grid(drop_whitespace=False, break_long_words=False, break_on_hyphens=False)

    def test_replace_whitespace_off(self):
        self.grid(replace_whitespace=False)

    def test_expand_tabs_off(self):
        self.grid(expand_tabs=False)

    def test_expand_tabs_off_replace_off(self):
        self.grid(expand_tabs=False, replace_whitespace=False)

    def test_tabsize(self):
        for ts in (1, 2, 4, 8):
            self.grid(texts=[t for t in TEXTS if "\t" in t], tabsize=ts)

    def test_tabsize_columns(self):
        self.grid(texts=["a\tb\tc", "abcdefgh\tx", "ab\ncd\tef", "\t\tx", "1234567\t8"], widths=[5, 12, 30], tabsize=4)
        self.grid(texts=["a\tb\tc", "abcdefgh\tx", "ab\ncd\tef", "\t\tx", "1234567\t8"], widths=[5, 12, 30], tabsize=0)

    def test_fix_sentence_endings(self):
        self.grid(fix_sentence_endings=True)

    def test_fix_sentence_endings_nobreak(self):
        self.grid(fix_sentence_endings=True, break_long_words=False, break_on_hyphens=False)

    def test_fix_sentence_endings_keep_ws(self):
        self.grid(fix_sentence_endings=True, drop_whitespace=False)

    def test_indents(self):
        self.grid(initial_indent="> ", subsequent_indent="  ")
        self.grid(initial_indent="", subsequent_indent="    ")
        self.grid(initial_indent="    ", subsequent_indent="")
        self.grid(initial_indent="*", subsequent_indent="**")

    def test_indents_wide(self):
        self.grid(initial_indent=" " * 12, subsequent_indent=" " * 12, widths=[5, 10, 12, 13, 20])

    def test_indents_with_options(self):
        self.grid(initial_indent="- ", subsequent_indent="  ", break_long_words=False)
        self.grid(initial_indent="- ", subsequent_indent="  ", drop_whitespace=False)
        self.grid(initial_indent="\t", subsequent_indent="\t\t", widths=[10, 30])

    def test_width_errors(self):
        for w in (0, -1, -100):
            got, want = both("some text", w)
            self.assertTrue(isinstance(want, ValueError) and isinstance(got, ValueError))

    def test_weird_widths(self):
        for w in (1, 2):
            self.grid(texts=["ab cd", "a b c", "abcdef", "a-b-c", "x  y"], widths=[w], break_long_words=False)
            self.grid(texts=["ab cd", "a b c", "abcdef", "a-b-c", "x  y"], widths=[w])

    def test_max_lines(self):
        for ml in (1, 2, 3, 5, 100):
            self.grid(max_lines=ml, widths=[10, 20, 40])

    def test_max_lines_placeholder(self):
        for ph in ("...", " [...]", "", "[more]", "…", "  ", " ... ", "x" * 12):
            for ml in (1, 2, 3):
                self.grid(texts=[t for t in TEXTS if len(t) > 20], max_lines=ml, placeholder=ph, widths=[10, 20, 40])

    def test_max_lines_with_indents(self):
        self.grid(max_lines=2, initial_indent="> ", subsequent_indent="  ", widths=[10, 20, 40])
        self.grid(max_lines=3, initial_indent="> ", subsequent_indent="    ", widths=[10, 20], placeholder="...")

    def test_max_lines_options(self):
        self.grid(max_lines=2, drop_whitespace=False, widths=[10, 20])
        self.grid(max_lines=2, break_long_words=False, widths=[10, 20])
        self.grid(max_lines=2, break_on_hyphens=False, widths=[10, 20])

    def test_max_lines_errors(self):
        for ml, ph, w in ((1, " [...]", 5), (1, "x" * 30, 10), (2, "...", 3), (1, "...", 3), (0, "...", 10), (-1, "...", 10)):
            got, want = both("some quite long text that needs several lines", w, max_lines=ml, placeholder=ph)
            self.assertTrue(same(got, want), (ml, ph, w, got, want))

    def test_non_str_text(self):
        for bad in (None, 5, b"abc"):
            with self.assertRaises(Exception) as cm1:
                textwrap.wrap(bad)
            with self.assertRaises(Exception) as cm2:
                tinywrap.wrap(bad)
            self.assertIs(type(cm1.exception), type(cm2.exception))


class Shorten(unittest.TestCase):
    def test_shorten(self):
        for t in TEXTS:
            for w in (1, 5, 6, 8, 10, 15, 20, 30, 50, 100):
                for kw in ({}, {"placeholder": "..."}, {"placeholder": ""}, {"placeholder": " (more)"}, {"break_long_words": False},
                           {"break_on_hyphens": False}, {"fix_sentence_endings": True}, {"tabsize": 2}, {"expand_tabs": False}):
                    try:
                        want = textwrap.shorten(t, w, **kw)
                    except Exception as e:
                        want = e
                    try:
                        got = tinywrap.shorten(t, w, **kw)
                    except Exception as e:
                        got = e
                    self.assertTrue(same(got, want), (t, w, kw, got, want))

    def test_shorten_examples(self):
        self.assertEqual(tinywrap.shorten("Hello  world!", width=12), "Hello world!")
        self.assertEqual(tinywrap.shorten("Hello  world!", width=11), "Hello [...]")
        self.assertEqual(tinywrap.shorten("Hello world", width=10, placeholder="..."), "Hello...")


class Dedent(unittest.TestCase):
    CASES = [
        "", "a", "  a", "  a\n  b", "  a\n    b", "    a\n  b", "  a\n\n  b", "  a\n   \n  b", "  a\n\t\n  b", "\ta\n\tb", "\ta\n  b", "  a\n\tb", " \ta\n \tb", "  \ta\n  b",
        "a\n  b", "  a\nb", "\n  a\n  b\n", "  a\n  b\n\n", "  a\n  b\n   ", "   \n  a", "   ", "\n\n", " \n \n", "  a\n \n  b\n", "\t\n\ta", "    \n    a\n    b", "  a\r\n  b\r\n",
        "    def f():\n        return 1\n", "  one\n   two\n    three\n   four\n  five", "\t\tx\n\t\t\ty\n\t\tz", "  x\n  y", "　a\n　b", " a\n  b\n   c\n    d",
        "   a\n\n\n   b\n\n", "   a  \n   b  ", "  a\n  \n  b\n  ", "  a\n \t \n  b", "x\n\n  y", "\n\n  y\n  z",
    ]

    def test_dedent(self):
        for c in self.CASES:
            self.assertEqual(tinywrap.dedent(c), textwrap.dedent(c), repr(c))

    def test_dedent_triple(self):
        c = """
            first
              second
            third
        """
        self.assertEqual(tinywrap.dedent(c), textwrap.dedent(c))

    def test_dedent_type_errors(self):
        for bad in (None, 3, b"x"):
            with self.assertRaises(Exception) as c1:
                textwrap.dedent(bad)
            with self.assertRaises(Exception) as c2:
                tinywrap.dedent(bad)
            self.assertIs(type(c1.exception), type(c2.exception))


class Indent(unittest.TestCase):
    TEXTS = ["", "a", "a\n", "a\nb", "a\n\nb", "a\n  \nb", "\n", "\n\n", "  \n", "a\r\nb\r\n", "a\rb", "a\n\tb\n", "x y", "a\nb\n\n", "  a  \n  b  ", "a\x0bb\x0cc\nd"]

    def test_indent(self):
        for t in self.TEXTS:
            for p in ("", "> ", "\t", "  # ", "• "):
                self.assertEqual(tinywrap.indent(t, p), textwrap.indent(t, p), (t, p))

    def test_indent_predicate(self):
        preds = [lambda l: True, lambda l: False, lambda l: l.strip() != "", lambda l: len(l) > 1, lambda l: l.startswith("a"), lambda l: l.endswith("\n"), lambda l: bool(l.strip()) and l[0] != "\t"]
        for t in self.TEXTS:
            for pr in preds:
                self.assertEqual(tinywrap.indent(t, "+ ", pr), textwrap.indent(t, "+ ", pr), t)

    def test_indent_predicate_receives_lines_with_endings(self):
        seen1, seen2 = [], []
        textwrap.indent("a\nb\r\nc\n\nd", "x", lambda l: seen1.append(l) or True)
        tinywrap.indent("a\nb\r\nc\n\nd", "x", lambda l: seen2.append(l) or True)
        self.assertEqual(seen1, seen2)


class Class(unittest.TestCase):
    def test_attributes_and_defaults(self):
        a, b = textwrap.TextWrapper(), tinywrap.TextWrapper()
        for name in ("width", "initial_indent", "subsequent_indent", "expand_tabs", "replace_whitespace", "fix_sentence_endings",
                     "break_long_words", "drop_whitespace", "break_on_hyphens", "tabsize", "max_lines", "placeholder"):
            self.assertEqual(getattr(a, name), getattr(b, name), name)

    def test_attributes_mutable(self):
        a, b = textwrap.TextWrapper(width=20), tinywrap.TextWrapper(width=20)
        for t in TEXTS[:12]:
            a.width, b.width = 12, 12
            a.initial_indent = b.initial_indent = "* "
            a.subsequent_indent = b.subsequent_indent = "  "
            self.assertEqual(b.wrap(t), a.wrap(t), t)
            self.assertEqual(b.fill(t), a.fill(t), t)
            a.max_lines = b.max_lines = 2
            self.assertEqual(b.wrap(t), a.wrap(t), t)
            a.max_lines = b.max_lines = None
            a.break_long_words = b.break_long_words = False
            self.assertEqual(b.wrap(t), a.wrap(t), t)
            a.break_long_words = b.break_long_words = True

    def test_reuse(self):
        b = tinywrap.TextWrapper(width=9)
        self.assertEqual(b.wrap("aaa bbb ccc ddd"), b.wrap("aaa bbb ccc ddd"))
        self.assertEqual(b.wrap(""), [])

    def test_positional_and_keyword_only(self):
        a = textwrap.TextWrapper(20, "> ", "  ", False, False, True, False, False, False, 4)
        b = tinywrap.TextWrapper(20, "> ", "  ", False, False, True, False, False, False, 4)
        for t in TEXTS:
            self.assertEqual(b.wrap(t), a.wrap(t), t)
        with self.assertRaises(TypeError):
            tinywrap.TextWrapper(20, "", "", True, True, False, True, True, True, 8, 3)

    def test_wrap_kwargs_unknown(self):
        with self.assertRaises(TypeError):
            tinywrap.wrap("x", 10, bogus=1)

    def test_no_forbidden_imports(self):
        root = os.path.dirname(tinywrap.__file__)
        for dp, _, fns in os.walk(root):
            for fn in fns:
                if fn.endswith(".py"):
                    src = open(os.path.join(dp, fn)).read()
                    self.assertIsNone(re.search(r"(?m)^\s*(import|from)\s+textwrap\b|__import__|importlib", src), fn)


class Random(Base):
    def test_random_texts(self):
        import random
        rnd = random.Random(7)
        atoms = ["a", "bb", "ccc", "dddd", "hello", "world.", "Mr.", "end!", "x-y", "p-q-r", "--", "-", " ", "  ", "\t", "\n", "\n\n", "foo.", "bar?", "\"q.\"", "(z.)", "very-long-hyphenated-word", "supercalifragilistic"]
        opts = [{}, {"break_long_words": False}, {"break_on_hyphens": False}, {"drop_whitespace": False}, {"fix_sentence_endings": True},
                {"replace_whitespace": False}, {"expand_tabs": False}, {"max_lines": 2}, {"initial_indent": "> ", "subsequent_indent": "  "}]
        for _ in range(300):
            t = "".join(rnd.choice(atoms) + rnd.choice(["", " ", " ", "  "]) for _ in range(rnd.randint(0, 25)))
            w = rnd.choice([1, 3, 6, 9, 14, 20, 33])
            kw = rnd.choice(opts)
            got, want = both(t, w, **kw)
            self.assertTrue(same(got, want), (t, w, kw, got, want))


if __name__ == "__main__":
    unittest.main()
