"""AST node types. Every node records the line/col where it starts."""
from dataclasses import dataclass, field


@dataclass
class Node:
    line: int = field(default=0, kw_only=True)
    col: int = field(default=0, kw_only=True)


@dataclass
class Num(Node):
    value: object


@dataclass
class Bool(Node):
    value: bool


@dataclass
class Var(Node):
    name: str


@dataclass
class Unary(Node):
    op: str
    operand: Node


@dataclass
class Binary(Node):
    op: str
    left: Node
    right: Node


@dataclass
class If(Node):
    cond: Node
    then: Node
    otherwise: Node


@dataclass
class Fn(Node):
    params: list
    body: Node


@dataclass
class Call(Node):
    callee: Node
    args: list


@dataclass
class Let(Node):
    name: str
    value: Node


@dataclass
class Program(Node):
    statements: list
