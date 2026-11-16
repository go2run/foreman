"""TOML parser: loads() and load(). Add modules (lexer, values, ...) as you see fit."""
from .errors import TOMLDecodeError


def loads(s, *, parse_float=float):
    """Parse TOML text `s` into a dict. See TASK.md."""
    raise NotImplementedError


def load(fp, *, parse_float=float):
    """Parse TOML read from a binary file object (UTF-8). See TASK.md."""
    raise NotImplementedError
