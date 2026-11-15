"""Version ranges. See TASK.md for the specification."""
from .version import Version


class Range:
    def __init__(self, spec):
        raise NotImplementedError

    def matches(self, version, include_prerelease=False):
        raise NotImplementedError

    def __str__(self):
        raise NotImplementedError


def satisfies(version, spec, include_prerelease=False):
    raise NotImplementedError


def max_satisfying(versions, spec, include_prerelease=False):
    raise NotImplementedError
