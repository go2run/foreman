# Task: fix the `recur` library and add five features

`recur` expands recurring calendar events (`recur/rules.py`: rule parsing and expansion,
`recur/dates.py`: date helpers, `recur/calendar.py`: events, window queries and conflict
detection). Users report wrong or missing occurrences in several situations, and conflict
reports that look odd. The module docstrings in `rules.py` and `calendar.py` (and the
docstrings of the functions in `dates.py`) are the specification of the existing behaviour.
The library has several bugs, in more than one module; find and fix them all. Then add the
five features below. Fix the library, not the tests, and keep the existing public API
unchanged (new arguments go at the end and are optional).

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work; they follow the docstrings and this text.
Update the docstrings for the behaviour you add.

## New features

1. **`BYSETPOS`** (rule part, MONTHLY only, else `RuleError`): comma list of nonzero
   integers. After the month's dates are built (BYDAY / BYMONTHDAY as documented, sorted
   ascending, no duplicates), only the dates at those 1-based positions are kept (negative
   positions count from the end, -1 is the last date); positions beyond the set are ignored.
   Positions are chosen on the complete month; dates before dtstart are dropped afterwards.
   Example: `FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1` is the last weekday of each month.
2. **`WKST`** (rule part, `MO`..`SU`, any case, default `MO`; invalid values `RuleError`): the
   first day of the week for WEEKLY rules. It decides which week dtstart is in (week 0),
   which days belong to the same INTERVAL week, and the order of days inside a week.
   `dates.week_start(d, wkst=0)` gets an optional weekday argument (0=Monday .. 6=Sunday), and
   the parsed `Rule` gets a `wkst` attribute (0..6).
3. **`rdates`** (`Event(..., rdates=())`, a collection of `datetime.date`): extra dates on which
   the event also occurs, at the time of day of `start`. They are not limited by COUNT or UNTIL, do not
   use up COUNT, may be earlier than `start`, and a date the rule also produces occurs only
   once. `exdates` still win. They also work for single events. `Event.occurrence_starts()`
   yields rule dates and rdates merged in increasing order (still ignoring overrides).
4. **`overrides`** (`Event(..., overrides=None)`, a dict `date -> datetime`): the occurrence that
   falls on that date (from the rule or from rdates) is moved to the given datetime, keeping its
   duration; the new datetime may be on another day, before or after the original. An
   override for a date that is not an occurrence, or that is in `exdates`, is ignored. Moved
   occurrences take part in `Calendar.occurrences` (judged at their new time, so a
   moved occurrence can enter or leave a window) and in `conflicts` and ordering.
5. **`Calendar.free_slots(start, end, min_minutes=1)`**: the free time inside `[start, end)`:
   the gaps not covered by any occurrence (occurrences that touch or overlap form one busy
   block; occurrences are clipped to the window), as a sorted list of `(gap_start, gap_end)`
   keeping only gaps of at least `min_minutes` minutes.
