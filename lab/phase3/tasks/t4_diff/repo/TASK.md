# Task: implement `tinydiff`, a from-scratch clone of the core of Python's `difflib`

`tinydiff` must behave exactly like the standard library module `difflib` of the Python
installed here (3.14) for the parts listed below: the same results for every input, including
the tie-breaking rules that decide which of several equally good matches is chosen, the
junk and autojunk heuristics, the exact output text of the diff formats, and the same
exceptions for invalid arguments. You must **not** import `difflib` (or `__import__`/`importlib`):
write it yourself. Stubs are in `tinydiff/matcher.py` and `tinydiff/format.py`; you may add
modules. You may run `python3 -c "import difflib; ..."` to compare behaviours while you work;
importing it in the library is not allowed.

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work: they compare your results with `difflib` on
many random and hand-made inputs (strings, lists of strings, lists of other hashables).

## Scope

- `SequenceMatcher(isjunk=None, a="", b="", autojunk=True)` with `set_seqs`, `set_seq1`,
  `set_seq2`, `find_longest_match(alo=0, ahi=None, blo=0, bhi=None)` (returns a named tuple
  `Match(a, b, size)`), `get_matching_blocks()` (list of `Match`, ending with the sentinel
  `Match(len(a), len(b), 0)`), `get_opcodes()` (list of `(tag, i1, i2, j1, j2)`),
  `get_grouped_opcodes(n=3)`, `ratio()`, `quick_ratio()`, `real_quick_ratio()`, and the
  public attributes `a`, `b`, `isjunk`, `autojunk`, `bjunk`, `bpopular`, `b2j`
  (`bjunk` is a set, `bpopular` a set, `b2j` a dict mapping each element of b that is neither junk nor
  popular to the list of its indices in b).
  Junk handling, the "popular element" heuristic for sequences of 200 or more items
  (`autojunk`), the extension of matches over junk, and caching behaviour after `set_seq*` follow
  `difflib`.
- `get_close_matches(word, possibilities, n=3, cutoff=0.6)` (with the same `ValueError`s).
- `unified_diff` and `context_diff` with all their arguments (header lines, the hunk range
  formatting rules such as `1,0` vs `1`, `lineterm`, empty inputs, `n=0`).
