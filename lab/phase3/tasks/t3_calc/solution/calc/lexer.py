"""Turns source text into tokens."""
from dataclasses import dataclass

from .errors import CalcError

KEYWORDS = {"let", "if", "then", "else", "and", "or", "not", "true", "false", "fn"}
# longest first
OPERATORS = ["=>", "==", "!=", "<=", ">=", "+", "-", "*", "/", "%", "(", ")", "=", "<", ">", ";", ","]


@dataclass
class Token:
    kind: str      # NUMBER, IDENT, KEYWORD, OP, EOF
    value: object
    line: int
    col: int


def tokenize(src):
    tokens = []
    i, line, col = 0, 1, 1
    n = len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            i += 1; line += 1; col = 1
            continue
        if c in " \t\r":
            i += 1; col += 1
            continue
        if c == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        start_col = col
        if c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit()):
            j = i
            while j < n and src[j].isdigit():
                j += 1
            is_float = False
            if j < n and src[j] == "." and j + 1 < n and src[j + 1].isdigit():
                is_float = True
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            text = src[i:j]
            tokens.append(Token("NUMBER", float(text) if is_float else int(text), line, start_col))
            col += j - i; i = j
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            tokens.append(Token("KEYWORD" if word in KEYWORDS else "IDENT", word, line, start_col))
            col += j - i; i = j
            continue
        for op in OPERATORS:
            if src.startswith(op, i):
                tokens.append(Token("OP", op, line, start_col))
                i += len(op); col += len(op)
                break
        else:
            raise CalcError(f"unexpected character {c!r}", line, col)
    tokens.append(Token("EOF", None, line, col))
    return tokens
