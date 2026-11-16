# Task: implement `tinytoml`, a TOML 1.0 parser and writer

`tinytoml.loads(s)` parses a TOML v1.0.0 document (a `str`) and returns a dict, exactly like
`tomllib.loads` from the Python standard library: same values, same Python types, and an
invalid document raises `tinytoml.TOMLDecodeError` (a `ValueError`; the message text is up to
you). You must not import `tomllib` (or any third-party TOML package) and must not call
`__import__`/`importlib`; the library is written from scratch. The package layout is a
suggestion (stubs in `errors.py`, `parser.py`); you may add modules.
Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work: they run many valid and invalid documents
through `tomllib` and through your parser and compare the results.

## API

- `loads(s, *, parse_float=float)`: `s` must be a `str` (anything else: `TypeError`).
  `parse_float` is called with the text of every float literal exactly as written, in document order (`"3.14"`, `"1e3"`, and
  also `inf`, `nan` with their sign if any), and its return value is used instead of the `float`.
- `load(fp, *, parse_float=float)`: `fp` is a file opened in binary mode; read it, decode as
  UTF-8 and parse. If `fp.read()` returns a `str`, raise `TypeError`.
- Result types: tables are `dict`, arrays are `list`, strings `str`, integers `int` (arbitrary
  size), floats `float` (`inf`, `nan` and signs as in TOML), booleans `bool`, dates
  `datetime.date`, times `datetime.time`, local date-times a naive `datetime.datetime`,
  offset date-times an aware `datetime.datetime` whose tzinfo is `datetime.timezone` (`Z` is
  UTC). Fractional seconds are kept to microseconds (extra digits are truncated).

## What must match tomllib

Everything in the TOML 1.0.0 specification, in particular: comments; bare and quoted keys and
dotted keys (with whitespace around dots); basic strings with all escapes (`\b \t \n \f \r
\" \\ \uXXXX \UXXXXXXXX`; surrogates and out-of-range code points are errors); literal
strings; multi-line basic and literal strings (leading newline trimmed, line-ending
backslash, quotes inside, up to two quotes next to the closing delimiter); integers (decimal
with underscores, `0x` `0o` `0b`, signs only on decimal, no leading zeros), floats (fraction,
exponent, underscores, `inf`, `nan`), booleans, the four date/time forms; arrays (mixed types
allowed, newlines and comments inside, trailing comma); inline tables (single line, no
trailing comma); tables `[a.b]`; arrays of tables `[[a.b]]`; and all the rules that make a
document invalid: duplicate keys, redefining a table, defining a table twice or through
dotted keys, inline tables and static arrays being closed to extension, control characters
in strings and comments, invalid dates and times (month 13, Feb 30, hour 24), line breaks in
the wrong places, junk after a value, and so on. When in doubt, tomllib's behaviour is the
reference.

## The writer: `dumps`

`dumps(obj, *, multiline_strings=False)` turns a dict into TOML text such that **`tomllib.loads(dumps(obj))`
gives back exactly `obj`** (same values and same Python types; key order does not matter), for every
`obj` that is a dict whose keys are `str` and whose values are built from: `str`, `int`,
`bool`, `float` (including `inf`, `-inf`, `nan`, `-0.0` and very large or small values; the text must read back to the
identical float), `datetime.date`, `datetime.time`, `datetime.datetime` (naive, or aware with a
`datetime.timezone` offset, with or without microseconds), lists of these (mixed element types
allowed, nested lists, lists of dicts, empty lists) and nested dicts (including empty ones).
Keys may be any string: empty, containing dots, spaces, quotes, backslashes, newlines, other
control characters or non-ASCII text; they must be quoted when a bare key would not be valid or
would read back differently. String values may contain any character except lone surrogates:
quotes, backslashes, newlines, control characters (e.g. `\x00`, `\x7f`), non-ASCII text; escapes
must be correct. `multiline_strings=True` may emit `"""` strings for values containing
newlines, `False` must emit single-line strings only; either way the data must round-trip.
Any other type (`None`, `tuple`, `set`, `bytes`, ...), a non-`str` key, or a lone surrogate
raises `TypeError` (or `ValueError` for the surrogate). Formatting is free (inline tables or
`[table]` headers, as you prefer), but the output must be valid TOML 1.0 and end with a
newline unless the dict is empty (then `""`).
