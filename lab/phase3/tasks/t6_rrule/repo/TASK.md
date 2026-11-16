# Task: implement `tinyrrule`, a small RFC 5545 recurrence-rule expander

`tinyrrule.expand(rule, dtstart, limit=366)` returns the first `limit` occurrences of a
recurrence rule as a list of `datetime.date`, in increasing order (fewer if the rule ends
earlier: COUNT or UNTIL). The package layout (`rule.py` parsing, `weeks.py` week numbering,
`expand.py` expansion) is a suggestion: stubs are in place, you may add modules. The results
must be exactly those of the well-known `dateutil.rrule` implementation of RFC 5545 for the
supported rule parts (see "Semantics" below for how to find out what dateutil does). Public tests:
`python3 -m unittest discover -s tests`. Do not edit the tests. More tests than the public
ones will be used to check your work; they compare against dateutil, on many rules.

## Rule strings

`PART=value` parts separated by `;`, upper case, optional leading `RRULE:`. Parts:

- `FREQ` (required): `DAILY`, `WEEKLY`, `MONTHLY` or `YEARLY`.
- `INTERVAL` (default 1, >= 1), `COUNT` (>= 1), `UNTIL` (`YYYYMMDD`, inclusive); not both
  COUNT and UNTIL.
- `BYMONTH` (1..12), `BYMONTHDAY` (-31..-1, 1..31; negative counts from the end of the month),
  `BYYEARDAY` (-366..-1, 1..366), `BYWEEKNO` (-53..-1, 1..53), `BYSETPOS` (-366..-1, 1..366):
  comma lists of integers, 0 is invalid.
- `BYDAY`: comma list of `MO TU WE TH FR SA SU`, each optionally prefixed by an integer
  ordinal such as `2TU`, `-1FR`, `+1MO` (1..53 or -53..-1, not 0). Ordinals are only allowed
  with FREQ=MONTHLY and FREQ=YEARLY. A BYDAY list is either all plain or all ordinal (mixing is
  an error).
- `WKST`: week start day, default `MO`.

`ValueError` for: missing or unknown FREQ, unknown part, a part given twice, malformed or
out-of-range values, INTERVAL or COUNT below 1, COUNT with UNTIL, ordinal BYDAY with DAILY or
WEEKLY, BYWEEKNO unless FREQ=YEARLY, BYYEARDAY unless FREQ=YEARLY, BYMONTHDAY with WEEKLY.
`limit` must be a positive integer.

## Semantics

Occurrences are those of RFC 5545 section 3.3.10 (RRULE), for a `dtstart` that is a plain date,
**as implemented by `dateutil.rrule`**: where the RFC is vague or leaves a choice, dateutil's
behaviour is the reference. This covers, among other things, how periods advance with INTERVAL
and WKST, the defaults used when a frequency has no BYxxx parts, how the BYxxx parts limit or
expand each other, BYSETPOS, week numbers, whether `dtstart` itself is returned when it does
not match, and how COUNT, UNTIL and invalid dates (like February 30) behave.

dateutil is not installed in this environment. Instead, an **oracle** is provided in
`tools/rrule_oracle.pyz`: `python3 tools/rrule_oracle.pyz "FREQ=MONTHLY;BYDAY=2TU" 2024-01-01 12`
prints dateutil's first 12 occurrences (one ISO date per line) or an `ERROR ...` line. Use it
to find out what dateutil does; do not unpack or read its internals, do not import `dateutil`,
and the library itself must be self-contained pure Python (it must not call the oracle,
`subprocess`, `zipimport` or similar). The errors listed above are required even where the
oracle accepts the rule.
`limit` caps the number of returned dates; do not iterate beyond year 9999.
