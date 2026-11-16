"""Pattern parser. parse(pattern) -> (node, ngroups).

AST nodes are tuples:
  ("lit", ch)                      one literal character
  ("any",)                         '.'  (any character except "\\n")
  ("set", negated, items)          character class; items is a list of (lo, hi) inclusive
                                   code point ranges (escapes like \\d are already expanded)
  ("cat", [nodes])                 concatenation (may be empty)
  ("alt", [nodes])                 alternation, at least two branches
  ("group", index, node)           capturing group, index starts at 1, numbered by '(' order
  ("ncgroup", node)                non-capturing group (?:...)
  ("rep", node, lo, hi, greedy)    repetition; hi is None for unbounded
  ("bol",) ("eol",)                '^' and '$'
  ("wordb", negated)               \\b (negated False) and \\B (negated True)
  ("backref", index)               \\1 .. \\9
"""
from .errors import RegexError

DIGIT = [(48, 57)]
WORD = [(48, 57), (65, 90), (95, 95), (97, 122)]
SPACE = [(9, 13), (32, 32)]
SIMPLE_ESC = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v"}


def _negate(ranges):
    out, nxt = [], 0
    for lo, hi in sorted(ranges):
        if lo > nxt:
            out.append((nxt, lo - 1))
        nxt = max(nxt, hi + 1)
    out.append((nxt, 0x10FFFF))
    return out


CLASS_ESC = {"d": DIGIT, "w": WORD, "s": SPACE,
             "D": _negate(DIGIT), "W": _negate(WORD), "S": _negate(SPACE)}


class _P:
    def __init__(self, s):
        self.s, self.i, self.ngroups, self.open = s, 0, 0, []

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else None

    def alt(self):
        branches = [self.cat()]
        while self.peek() == "|":
            self.i += 1
            branches.append(self.cat())
        return branches[0] if len(branches) == 1 else ("alt", branches)

    def cat(self):
        items = []
        while self.peek() not in (None, "|", ")"):
            items.append(self.quantified())
        return ("cat", items)

    def quantified(self):
        atom = self.atom()
        if True:
            c = self.peek()
            if c == "*":
                lo, hi = 0, None
            elif c == "+":
                lo, hi = 1, None
            elif c == "?":
                lo, hi = 0, 1
            elif c == "{":
                br = self.brace()
                if br is None:
                    return atom
                lo, hi = br
                self.i -= 1  # brace() consumed through '}', compensate for the common += 1
            else:
                return atom
            if atom[0] in ("bol", "eol", "wordb"):
                raise RegexError("nothing to repeat")
            self.i += 1
            greedy = True
            if self.peek() == "?":
                greedy = False
                self.i += 1
            if hi is not None and lo > hi:
                raise RegexError("min repeat greater than max repeat")
            return ("rep", atom, lo, hi, greedy)

    def brace(self):
        """At '{'. If it is a valid quantifier {m} {m,} {m,n} {,n}, consume it and return (lo, hi);
        otherwise leave position unchanged and return None (the '{' is then a literal)."""
        j = self.s.find("}", self.i)
        if j < 0:
            return None
        body = self.s[self.i + 1:j]
        if "," in body:
            a, b = body.split(",", 1)
        else:
            a, b = body, body
        if (a and not a.isdigit()) or (b and not b.isdigit()) or body in ("", ","):
            return None
        if "," not in body and not a:
            return None
        self.i = j + 1
        return (int(a) if a else 0, int(b) if b else None)

    def atom(self):
        c = self.s[self.i]
        if c in "*+?":
            raise RegexError("nothing to repeat")
        if c == "{" :
            self.i += 1
            return ("lit", "{")
        self.i += 1
        if c == "(":
            return self.group()
        if c == "[":
            return self.cls()
        if c == ".":
            return ("any",)
        if c == "^":
            return ("bol",)
        if c == "$":
            return ("eol",)
        if c == "\\":
            return self.escape()
        return ("lit", c)

    def group(self):
        if self.s.startswith("?:", self.i):
            self.i += 2
            node = self.alt()
            self.close()
            return ("ncgroup", node)
        if self.peek() == "?":
            raise RegexError("unsupported group syntax")
        self.ngroups += 1
        idx = self.ngroups
        self.open.append(idx)
        node = self.alt()
        self.close()
        self.open.pop()
        return ("group", idx, node)

    def close(self):
        if self.peek() != ")":
            raise RegexError("missing )")
        self.i += 1

    def escape(self):
        if self.i >= len(self.s):
            raise RegexError("trailing backslash")
        c = self.s[self.i]
        self.i += 1
        if c in CLASS_ESC:
            return ("set", False, list(CLASS_ESC[c]))
        if c == "b":
            return ("wordb", False)
        if c == "B":
            return ("wordb", True)
        if c in "123456789":
            n = int(c)
            if n > self.ngroups or n in self.open:
                raise RegexError("invalid group reference %d" % n)
            return ("backref", n)
        if c in SIMPLE_ESC:
            return ("lit", SIMPLE_ESC[c])
        if c.isalnum():
            raise RegexError("bad escape \\%s" % c)
        return ("lit", c)

    def cls(self):
        neg = False
        if self.peek() == "^":
            neg = True
            self.i += 1
        items, first = [], True
        while True:
            c = self.peek()
            if c is None:
                raise RegexError("unterminated character set")
            if c == "]" and not first:
                self.i += 1
                break
            first = False
            lo = self.cls_char()
            if isinstance(lo, list):
                items.extend(lo)
                continue
            if self.peek() == "-" and self.i + 1 < len(self.s) and self.s[self.i + 1] != "]":
                self.i += 1
                hi = self.cls_char()
                if isinstance(hi, list):
                    raise RegexError("bad character range")
                if ord(hi) < ord(lo):
                    raise RegexError("bad character range")
                items.append((ord(lo), ord(hi)))
            else:
                items.append((ord(lo), ord(lo)))
        return ("set", neg, items)

    def cls_char(self):
        c = self.s[self.i]
        self.i += 1
        if c != "\\":
            return c
        if self.i >= len(self.s):
            raise RegexError("trailing backslash")
        e = self.s[self.i]
        self.i += 1
        if e in CLASS_ESC:
            return list(CLASS_ESC[e])
        if e in SIMPLE_ESC:
            return SIMPLE_ESC[e]
        if e == "b":
            return "\b"
        if e.isalnum():
            raise RegexError("bad escape \\%s" % e)
        return e


def parse(pattern):
    p = _P(pattern)
    node = p.alt()
    if p.i < len(pattern):
        raise RegexError("unbalanced parenthesis")
    return node, p.ngroups
