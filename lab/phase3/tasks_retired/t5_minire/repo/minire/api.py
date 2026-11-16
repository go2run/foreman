"""Public API: compile/match/search/fullmatch/findall/sub, Pattern and Match."""
from .errors import RegexError
from .matcher import run
from .parser import parse


class Match:
    pass


class Pattern:
    def __init__(self, pattern):
        self.pattern = pattern
        self._node, self.groups = parse(pattern)


def compile(pattern):
    return Pattern(pattern)


def match(pattern, s):
    raise NotImplementedError


def search(pattern, s):
    raise NotImplementedError


def fullmatch(pattern, s):
    raise NotImplementedError


def findall(pattern, s):
    raise NotImplementedError


def sub(pattern, repl, s, count=0):
    raise NotImplementedError
