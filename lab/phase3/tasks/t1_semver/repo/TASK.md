# Task: implement version ranges in `semverkit/ranges.py`

`semverkit/version.py` (complete, do not change its behaviour) parses semantic
versions and orders them by SemVer 2.0.0 precedence. Implement
`semverkit/ranges.py` so that it follows this specification exactly. The
public tests are in `tests/`; run them with `python3 -m unittest discover -s tests`.
Do not edit the tests. More tests than the public ones will be used to check
your work, and they follow this specification.

## API

```python
class Range:
    def __init__(self, spec: str): ...            # raises ValueError on an invalid spec
    def matches(self, version, include_prerelease=False) -> bool: ...
    def __str__(self) -> str: ...                 # normalized form, see below

def satisfies(version, spec, include_prerelease=False) -> bool: ...
def max_satisfying(versions, spec, include_prerelease=False): ...
```

- `version` may be a `Version` or a string; an invalid version string raises `ValueError`.
- `max_satisfying` returns the element of `versions` (the original object, for
  example the original string) with the highest precedence that matches, or
  `None`. Invalid version strings in the list are skipped, not raised. If several
  elements have equal precedence (for example `1.2.3` and `v1.2.3+build`), return
  the first of them in list order. An invalid `spec` raises `ValueError`.

## Grammar

- A range is one or more **comparator sets** separated by `||`. A version matches
  the range if it matches **any** set.
- A set is zero or more **comparators** separated by whitespace. A version matches a
  set if it matches **all** of its comparators (and the prerelease rule below).
  A set that is empty or consists only of `*` matches any version.
- Whitespace is allowed between an operator and its version: `>= 1.2.3` equals `>=1.2.3`.
- Versions in a range may have a leading `v` or `=` (`v1.2.3`, `=1.2.3`, `=v1.2.3`).
- A **partial version** has 1 to 3 parts where missing parts or parts written as
  `x`, `X` or `*` are wildcards (`1`, `1.2`, `1.x`, `1.2.*`, `*`). Once a part is a
  wildcard, all later parts are ignored (`1.x.3` equals `1.x`). Prerelease tags
  are only allowed on full versions (`1.2.3-beta.1`).
- Anything else (for example `1.2.3.4`, `>=`, `^`, `a.b.c`, `1.02.3`, `=>1.2.3`,
  `1.2.3 -`, `1.2-beta`) raises `ValueError`.

## Desugaring

Every form below is turned into primitive comparators `<op><full version>` with
`op` one of `>=`, `>`, `<=`, `<`, `=`. Upper bounds that exclude a whole
major/minor/patch line end in `-0`, the lowest possible prerelease, so that
prereleases of the excluded version never match.

| Input | Comparators |
|---|---|
| `1.2.3`, `=1.2.3` | `=1.2.3` |
| `>1.2.3`, `>=1.2.3`, `<1.2.3`, `<=1.2.3` | unchanged |
| `*`, `x`, empty | (none: any version) |
| `1`, `1.x`, `1.x.x`, `1.*` | `>=1.0.0 <2.0.0-0` |
| `1.2`, `1.2.x` | `>=1.2.0 <1.3.0-0` |
| `>1` / `>1.2` | `>=2.0.0` / `>=1.3.0` |
| `>=1` / `>=1.2` | `>=1.0.0` / `>=1.2.0` |
| `<1` / `<1.2` | `<1.0.0-0` / `<1.2.0-0` |
| `<=1` / `<=1.2` | `<2.0.0-0` / `<1.3.0-0` |
| `>=*`, `<=*` | (none: any version) |
| `>*`, `<*` | `ValueError` |
| `~1.2.3` | `>=1.2.3 <1.3.0-0` |
| `~1.2` | `>=1.2.0 <1.3.0-0` |
| `~1` | `>=1.0.0 <2.0.0-0` |
| `~1.2.3-beta.2` | `>=1.2.3-beta.2 <1.3.0-0` |
| `^1.2.3` | `>=1.2.3 <2.0.0-0` |
| `^0.2.3` | `>=0.2.3 <0.3.0-0` |
| `^0.0.3` | `>=0.0.3 <0.0.4-0` |
| `^1.2` / `^1` | `>=1.2.0 <2.0.0-0` / `>=1.0.0 <2.0.0-0` |
| `^0.2` | `>=0.2.0 <0.3.0-0` |
| `^0.0` | `>=0.0.0 <0.1.0-0` |
| `^0` | `>=0.0.0 <1.0.0-0` |
| `^1.2.3-beta.2` | `>=1.2.3-beta.2 <2.0.0-0` |
| `^0.0.3-beta` | `>=0.0.3-beta <0.0.4-0` |
| `A - B` (hyphen range, spaces required) | lower: `>=A` with missing parts filled by 0; upper: full `B` gives `<=B`, partial `2.3` gives `<2.4.0-0`, partial `2` gives `<3.0.0-0` |

Examples: `1.2 - 2.3.4` gives `>=1.2.0 <=2.3.4`; `1.2.3 - 2` gives `>=1.2.3 <3.0.0-0`.
`^`, `~` treat `x` parts as missing: `^1.x` equals `^1`, `~1.2.x` equals `~1.2`.

## Prerelease rule

By default a prerelease version (one with a `-tag`) matches a comparator set only
if the version satisfies all comparators **and** at least one comparator in that
same set has a prerelease and the same major.minor.patch as the version. So
`1.2.3-beta.3` matches `>=1.2.3-beta.2 <1.3.0-0` but `1.2.4-beta` does not, and
`3.0.0-rc.1` does not match `>=2.0.0`.

With `include_prerelease=True` this extra condition is dropped; only the
comparators decide (so `2.0.0-alpha` still does not match `^1.2.3`, because it is
not below `2.0.0-0`).

Build metadata (`+build`) is ignored everywhere.

## Normalized string

`str(Range(spec))` joins the comparators of a set with one space, in the order
they appear in the input, and joins sets with ` || `. A set without comparators
prints as `*`. Versions print without `v`/`=` prefixes and without build metadata.
Examples: `str(Range("^1.2 || >= 3"))` is `">=1.2.0 <2.0.0-0 || >=3.0.0"`,
`str(Range("1.2.3"))` is `"=1.2.3"`, `str(Range("*"))` is `"*"`.
