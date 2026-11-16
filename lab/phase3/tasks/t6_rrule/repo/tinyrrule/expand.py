"""Expansion of a rule into dates."""
from .rule import parse


def expand(rule, dtstart, limit=366):
    """Return the list of the first `limit` occurrences (datetime.date, increasing) of `rule`
    starting from `dtstart` (a datetime.date). `rule` is a rule string (see TASK.md)."""
    raise NotImplementedError
