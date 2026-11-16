"""Parsing of recurrence rule strings into a Rule object. See TASK.md for the grammar and the errors."""


class Rule:
    """Parsed rule. Add the attributes you need (freq, interval, count, until, bymonth, ...)."""


def parse(text):
    """Parse a rule string such as "FREQ=MONTHLY;BYDAY=2TU;COUNT=5" into a Rule.
    Raise ValueError for invalid rules (see TASK.md)."""
    raise NotImplementedError
