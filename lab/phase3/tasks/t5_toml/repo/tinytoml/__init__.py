from .errors import TOMLDecodeError
from .parser import load, loads
from .writer import dumps

__all__ = ["loads", "load", "dumps", "TOMLDecodeError"]
