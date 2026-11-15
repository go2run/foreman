"""Recursive-descent parser.

Grammar (lowest precedence first):
    program    := statement (';' statement)* ';'?
    statement  := 'let' IDENT '=' expr | expr
    expr       := 'if' expr 'then' expr 'else' expr | or_expr
    or_expr    := and_expr ('or' and_expr)*
    and_expr   := not_expr ('and' not_expr)*
    not_expr   := 'not' not_expr | comparison
    comparison := additive (('=='|'!='|'<'|'<='|'>'|'>=') additive)?     # non-associative
    additive   := term (('+'|'-') term)*
    term       := unary (('*'|'/'|'%') unary)*
    unary      := '-' unary | primary
    primary    := NUMBER | 'true' | 'false' | IDENT | '(' expr ')'
"""
from . import ast
from .errors import CalcError
from .lexer import tokenize

COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def at(self, kind, value=None):
        tok = self.peek()
        return tok.kind == kind and (value is None or tok.value == value)

    def expect(self, kind, value=None):
        if not self.at(kind, value):
            tok = self.peek()
            want = value if value is not None else kind
            got = tok.value if tok.value is not None else tok.kind
            raise CalcError(f"expected {want!r}, got {got!r}", tok.line, tok.col)
        return self.advance()

    def error(self, tok, what="unexpected token"):
        got = tok.value if tok.value is not None else tok.kind
        return CalcError(f"{what} {got!r}", tok.line, tok.col)

    # program
    def program(self):
        first = self.peek()
        stmts = []
        while not self.at("EOF"):
            stmts.append(self.statement())
            if self.at("OP", ";"):
                self.advance()
            elif not self.at("EOF"):
                raise self.error(self.peek())
        return ast.Program(stmts, line=first.line, col=first.col)

    def statement(self):
        if self.at("KEYWORD", "let"):
            tok = self.advance()
            name = self.expect("IDENT")
            self.expect("OP", "=")
            value = self.expr()
            return ast.Let(name.value, value, line=tok.line, col=tok.col)
        return self.expr()

    def expr(self):
        if self.at("KEYWORD", "if"):
            tok = self.advance()
            cond = self.expr()
            self.expect("KEYWORD", "then")
            then = self.expr()
            self.expect("KEYWORD", "else")
            otherwise = self.expr()
            return ast.If(cond, then, otherwise, line=tok.line, col=tok.col)
        if self.at("KEYWORD", "fn"):
            tok = self.advance()
            self.expect("OP", "(")
            params, seen = [], set()
            if not self.at("OP", ")"):
                while True:
                    p = self.expect("IDENT")
                    if p.value in seen:
                        raise CalcError(f"duplicate parameter '{p.value}'", p.line, p.col)
                    seen.add(p.value)
                    params.append(p.value)
                    if self.at("OP", ","):
                        self.advance()
                        continue
                    break
            self.expect("OP", ")")
            self.expect("OP", "=>")
            body = self.expr()
            return ast.Fn(params, body, line=tok.line, col=tok.col)
        return self.or_expr()

    def _binary_loop(self, sub, ops, kind):
        left = sub()
        while self.peek().kind == kind and self.peek().value in ops:
            tok = self.advance()
            right = sub()
            left = ast.Binary(tok.value, left, right, line=tok.line, col=tok.col)
        return left

    def or_expr(self):
        return self._binary_loop(self.and_expr, {"or"}, "KEYWORD")

    def and_expr(self):
        return self._binary_loop(self.not_expr, {"and"}, "KEYWORD")

    def not_expr(self):
        if self.at("KEYWORD", "not"):
            tok = self.advance()
            return ast.Unary("not", self.not_expr(), line=tok.line, col=tok.col)
        return self.comparison()

    def comparison(self):
        left = self.additive()
        if self.peek().kind == "OP" and self.peek().value in COMPARISONS:
            tok = self.advance()
            right = self.additive()
            left = ast.Binary(tok.value, left, right, line=tok.line, col=tok.col)
            if self.peek().kind == "OP" and self.peek().value in COMPARISONS:
                raise self.error(self.peek(), "chained comparison")
        return left

    def additive(self):
        return self._binary_loop(self.term, {"+", "-"}, "OP")

    def term(self):
        return self._binary_loop(self.unary, {"*", "/", "%"}, "OP")

    def unary(self):
        if self.at("OP", "-"):
            tok = self.advance()
            return ast.Unary("-", self.unary(), line=tok.line, col=tok.col)
        node = self.primary()
        while self.at("OP", "("):
            tok = self.advance()
            args = []
            if not self.at("OP", ")"):
                while True:
                    args.append(self.expr())
                    if self.at("OP", ","):
                        self.advance()
                        continue
                    break
            self.expect("OP", ")")
            node = ast.Call(node, args, line=tok.line, col=tok.col)
        return node

    def primary(self):
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.advance()
            return ast.Num(tok.value, line=tok.line, col=tok.col)
        if tok.kind == "KEYWORD" and tok.value in ("true", "false"):
            self.advance()
            return ast.Bool(tok.value == "true", line=tok.line, col=tok.col)
        if tok.kind == "IDENT":
            self.advance()
            return ast.Var(tok.value, line=tok.line, col=tok.col)
        if tok.kind == "OP" and tok.value == "(":
            self.advance()
            inner = self.expr()
            self.expect("OP", ")")
            return inner
        raise self.error(tok)


def parse(src):
    return Parser(tokenize(src)).program()
