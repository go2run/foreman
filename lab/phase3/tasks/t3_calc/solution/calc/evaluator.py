"""Tree-walking evaluator."""
import sys

from . import ast
from .errors import CalcError
from .values import Builtin, Closure, Function

MAX_DEPTH = 3000


class Environment:
    """A scope mapping names to values."""

    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent

    def lookup(self, name, node):
        env = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        raise CalcError(f"undefined variable '{name}'", node.line, node.col)

    def define(self, name, value):
        self.vars[name] = value


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _type_name(v):
    if isinstance(v, bool):
        return "bool"
    if _is_num(v):
        return "number"
    if isinstance(v, Function):
        return "function"
    return type(v).__name__


class Evaluator:
    def __init__(self, env=None):
        self.env = env if env is not None else _global_env()
        self.depth = 0

    def run(self, program):
        result = None
        self.depth = 0
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(max(old, 60000))
        try:
            for stmt in program.statements:
                result = self.eval(stmt, self.env)
        except RecursionError:
            raise CalcError("recursion too deep", program.line, program.col) from None
        finally:
            self.depth = 0
            sys.setrecursionlimit(old)
        return result

    def eval_Fn(self, node, env):
        return Closure(node.params, node.body, env)

    def eval_Call(self, node, env):
        fn = self.eval(node.callee, env)
        args = [self.eval(a, env) for a in node.args]
        if not isinstance(fn, Function):
            raise CalcError(f"not callable: {_type_name(fn)}", node.line, node.col)
        if len(args) != fn.arity:
            raise CalcError(f"expected {fn.arity} arguments, got {len(args)}", node.line, node.col)
        if isinstance(fn, Builtin):
            for a in args:
                if not _is_num(a):
                    raise CalcError(f"type error: {fn.name} needs numbers, got {_type_name(a)}",
                                    node.line, node.col)
            return fn.impl(*args)
        if self.depth >= MAX_DEPTH:
            raise CalcError("recursion too deep", node.line, node.col)
        scope = Environment(fn.env)
        for p, a in zip(fn.params, args):
            scope.define(p, a)
        self.depth += 1
        try:
            return self.eval(fn.body, scope)
        finally:
            self.depth -= 1

    def eval(self, node, env):
        method = getattr(self, "eval_" + type(node).__name__)
        return method(node, env)

    def eval_Num(self, node, env):
        return node.value

    def eval_Bool(self, node, env):
        return node.value

    def eval_Var(self, node, env):
        return env.lookup(node.name, node)

    def eval_Let(self, node, env):
        value = self.eval(node.value, env)
        env.define(node.name, value)
        return value

    def eval_If(self, node, env):
        cond = self.eval(node.cond, env)
        if not isinstance(cond, bool):
            raise CalcError(f"type error: condition must be bool, got {_type_name(cond)}", node.line, node.col)
        return self.eval(node.then if cond else node.otherwise, env)

    def eval_Unary(self, node, env):
        v = self.eval(node.operand, env)
        if node.op == "-":
            if not _is_num(v):
                raise CalcError(f"type error: cannot negate {_type_name(v)}", node.line, node.col)
            return -v
        if not isinstance(v, bool):
            raise CalcError(f"type error: 'not' needs bool, got {_type_name(v)}", node.line, node.col)
        return not v

    def eval_Binary(self, node, env):
        op = node.op
        if op in ("and", "or"):
            left = self.eval(node.left, env)
            if not isinstance(left, bool):
                raise CalcError(f"type error: '{op}' needs bool, got {_type_name(left)}", node.line, node.col)
            if (op == "and" and not left) or (op == "or" and left):
                return left
            right = self.eval(node.right, env)
            if not isinstance(right, bool):
                raise CalcError(f"type error: '{op}' needs bool, got {_type_name(right)}", node.line, node.col)
            return right
        left = self.eval(node.left, env)
        right = self.eval(node.right, env)
        if op == "==":
            return _equal(left, right)
        if op == "!=":
            return not _equal(left, right)
        if not (_is_num(left) and _is_num(right)):
            raise CalcError(
                f"type error: '{op}' needs numbers, got {_type_name(left)} and {_type_name(right)}",
                node.line, node.col)
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op in ("/", "%") and right == 0:
            raise CalcError("division by zero", node.line, node.col)
        if op == "/":
            if isinstance(left, int) and isinstance(right, int) and left % right == 0:
                return left // right
            return left / right
        if op == "%":
            return left % right
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op == ">":
            return left > right
        if op == ">=":
            return left >= right
        raise CalcError(f"unknown operator {op}", node.line, node.col)


def _equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_num(a) and _is_num(b):
        return a == b
    return a is b


def _global_env():
    env = Environment()
    env.define("abs", Builtin("abs", 1, abs))
    env.define("min", Builtin("min", 2, min))
    env.define("max", Builtin("max", 2, max))
    return env
