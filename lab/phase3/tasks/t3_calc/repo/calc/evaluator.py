"""Tree-walking evaluator."""
from . import ast
from .errors import CalcError


class Environment:
    """A scope mapping names to values."""

    def __init__(self):
        self.vars = {}

    def lookup(self, name, node):
        if name in self.vars:
            return self.vars[name]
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
    return type(v).__name__


class Evaluator:
    def __init__(self, env=None):
        self.env = env if env is not None else Environment()

    def run(self, program):
        result = None
        for stmt in program.statements:
            result = self.eval(stmt, self.env)
        return result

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
    return False
