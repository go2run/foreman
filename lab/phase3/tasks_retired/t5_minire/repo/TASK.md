# Task: finish and extend `minire`, a small backtracking regular-expression engine

`minire` is a tiny regex library for Python strings. The parser (`minire/parser.py`, with the
AST format documented at its top) handles the base syntax and is correct for it, but it does
not yet know the extensions listed below. The matcher (`minire/matcher.py`) and the public
API (`minire/api.py`) are stubs. Implement the matcher and the API, and extend the parser,
so that **for every pattern minire accepts, the results are exactly what Python's standard
`re` module gives** for the same pattern and string, and patterns that `re` rejects for the
reasons below raise `RegexError`. (You may not
import `re` in the library, but you can use it to check your understanding.)
Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests
than the public ones will be used to check your work; they compare against `re`.

## API

- `minire.compile(pattern)` returns a `Pattern` with attributes `.pattern`, `.groups` (number
  of capturing groups) and methods `.match(s)`, `.search(s)`, `.fullmatch(s)`,
  `.findall(s)`, `.finditer(s)`, `.sub(repl, s, count=0)`. Invalid patterns raise
  `RegexError` (the parser already does this).
- The module-level functions `match(pattern, s)`, `search`, `fullmatch`, `findall(pattern, s)` and
  `sub(pattern, repl, s, count=0)` take a pattern string and do the same.
- `match` anchors at index 0 only; `search` finds the leftmost match; `fullmatch` needs a
  match covering all of `s` (the engine must backtrack to find one, as `re` does).
- A `Match` has `.group(*indexes)` (no argument means group 0; one index returns a string
  or `None`; several return a tuple; a bad index raises `IndexError`), `.groups(default=None)`,
  `.span(n=0)`, `.start(n=0)`, `.end(n=0)` (spans of a group that did not take part are
  `(-1, -1)`), `.string` and `.re`.
- `findall` returns, like `re`: a list of strings when the pattern has no groups, a list of
  the group-1 strings when it has one group, otherwise a list of tuples of all groups; a
  group that did not take part gives `""`.
- `sub` replaces the leftmost non-overlapping matches (at most `count` of them when `count`
  is positive). In `repl`, `\1`..`\9` and `\g<N>` (N = 0 for the whole match) insert group text
  (`""` if the group did not take part), `\\` is a backslash, `\n` and `\t` are newline and tab; any other
  backslash sequence, or a reference to a group that does not exist, raises `RegexError`.
- Empty matches follow Python 3.7+ rules for `findall`, `finditer` and `sub`: an empty match
  is allowed right after a non-empty match, and after an empty match at position p the next
  match is searched from p again but must not be empty at p. For example
  `sub("x*", "-", "abxd")` is `"-a-b--d-"` and `findall("|a", "a")` is `["", "a", ""]`.

## Extensions to add (parser, matcher and API)

- **Named groups:** `(?P<name>...)` (numbered like any capturing group; the name must be an
  identifier and unique, else `RegexError`) and the back reference `(?P=name)` (the name must
  already be defined and its group closed, else `RegexError`). `Match.group`, `.span`, `.start`, `.end`
  also accept a group name (unknown name: `IndexError`); `Match.groupdict(default=None)`
  returns `{name: text or default}`; `Pattern.groupindex` is a dict `{name: index}`; `sub` templates
  accept `\g<name>`.
- **Lookaround:** `(?=...)`, `(?!...)`, `(?<=...)`, `(?<!...)`. Captures made inside a positive
  lookaround are kept; nothing is captured by a negative one. A lookbehind body must have a
  fixed width (all alternatives equal, no back references, repeats only with `{n}`), otherwise
  `RegexError` at compile time.
- **Atomic groups and possessive quantifiers:** `(?>...)`, and `*+`, `++`, `?+`, `{m,n}+`: once
  the atomic part has matched, the engine never backtracks into it.
- **`\A` and `\Z`:** the very start and the very end of the string (`\Z` does not accept a
  trailing newline, unlike `$`).
- **Leading flags:** a pattern may begin with `(?i)`, `(?s)`, `(?m)` or a combination such as `(?is)`:
  ignore case (the tests only use ASCII), `.` also matches `"\n"`, and `^`/`$` also match at line
  boundaries (`^` right after any `"\n"`; `$` right before any `"\n"`). Such a group anywhere else, or with
  another letter, is a `RegexError`.
- The parser's `parse(pattern)` must now return `(node, ngroups, names, flags)` (`names`
  maps group names to indexes; `flags` is the set of letters). The AST gets new nodes; document
  them at the top of `parser.py`. `matcher.run` receives the flags as its last argument.
  The existing public tests keep passing.

## Semantics to get right

Greedy and lazy quantifiers, alternation priority (first matching branch wins, not the
longest), captures inside repeated groups (the last iteration's capture is kept), back
references (`\1` fails when the group did not take part), `^`/`$` (`$` matches at the very
end or just before a final `"\n"`), `\b`/`\B`, and the iteration limits of `{m,n}`.
`\d`, `\w`, `\s` and `\b` are ASCII-only here (as the parser defines them); the tests only
compare with `re` on inputs where that makes no difference. Strings in tests are short (under 100 characters), but do not make patterns like `a*` slow
or crash on them.
