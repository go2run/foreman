# Task: implement `tinywrap`, a from-scratch clone of Python's `textwrap`

`tinywrap` must behave exactly like the standard library module `textwrap` (as in the
Python version installed here, 3.14): the same functions `wrap`, `fill`, `shorten`, `dedent`,
`indent`, the class `TextWrapper` with the same constructor arguments, defaults, attributes
and methods (`wrap`, `fill`), and the same results for every input and option combination,
including the same `ValueError`s for invalid arguments (`width <= 0`, `tabsize` is not an
issue, `max_lines` too small for the placeholder, `shorten` placeholder too large, ...).
You must **not** import `textwrap` (or `__import__`/`importlib`): write it yourself. Stubs
are in `tinywrap/wrapper.py` and `tinywrap/dedent.py`; add modules as you like. You may read
the documentation in your memory of `textwrap`, but the behaviour of the installed module
is the reference; you can run `python3 -c "import textwrap; ..."` to compare behaviours
while you work (running it is fine, importing it in the library is not).

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work: they run many texts and option combinations
through both implementations and compare the results.

Scope: everything `textwrap` documents for `TextWrapper` options (`width`, `initial_indent`,
`subsequent_indent`, `expand_tabs`, `tabsize`, `replace_whitespace`, `fix_sentence_endings`,
`break_long_words`, `break_on_hyphens`, `drop_whitespace`, `max_lines`, `placeholder`),
the way it splits text into chunks (words, whitespace runs, hyphenated pieces), how it handles
long words, sentence endings, newlines, tabs and empty or whitespace-only input.
