# Task: fix the `recur` library

`recur` expands recurring calendar events (`recur/rules.py`: rule parsing and expansion,
`recur/dates.py`: date helpers, `recur/calendar.py`: events, window queries and conflict
detection). Users report wrong or missing occurrences in several situations, and conflict
reports that look odd. The module docstrings in `rules.py` and `calendar.py` (and the
docstrings of the functions in `dates.py`) are the specification of the intended behaviour.
The library has several bugs, in more than one module; find and fix them all. Fix the
library, not the tests, and keep the public API unchanged.

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work; they follow the docstrings.
