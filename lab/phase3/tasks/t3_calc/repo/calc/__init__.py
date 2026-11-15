"""calc: a tiny expression language. Use run(source) or an Interpreter for state across runs."""
from .errors import CalcError
from .evaluator import Environment, Evaluator
from .parser import parse


class Interpreter:
    def __init__(self):
        self.evaluator = Evaluator()

    def run(self, source):
        return self.evaluator.run(parse(source))


def run(source):
    return Interpreter().run(source)


__all__ = ["CalcError", "Interpreter", "run", "parse"]
