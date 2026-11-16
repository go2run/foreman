"""Backtracking matcher over the AST produced by minire.parser (see its docstring)."""


def run(node, ngroups, s, st, must_advance, must_end=False, flags=frozenset()):
    """Try to match `node` against string `s` starting exactly at index `st`.

    Return (end, caps) for the first match in backtracking priority order, or None.
    `caps` is a tuple of length `ngroups`; entry i is (start, end) for group i+1, or None if
    that group did not take part in the match.
    If must_advance is true, a match that is empty (end == st) is not acceptable (the matcher
    must backtrack for another way to match). If must_end is true, only a match with
    end == len(s) is acceptable. `flags` is a set of the letters i, s, m (see TASK.md).
    """
    raise NotImplementedError
