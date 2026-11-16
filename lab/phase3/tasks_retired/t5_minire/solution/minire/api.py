from .errors import RegexError
from .matcher import run
from .parser import parse


class Match:
    def __init__(self, pattern, string, start, end, caps):
        self.re, self.string = pattern, string
        self._spans = [(start, end)] + list(caps)

    def _span(self, n):
        if isinstance(n, str):
            if n not in self.re.groupindex:
                raise IndexError("no such group")
            n = self.re.groupindex[n]
        if not isinstance(n, int) or n < 0 or n >= len(self._spans):
            raise IndexError("no such group")
        return self._spans[n]

    def group(self, *ns):
        ns = ns or (0,)
        out = []
        for n in ns:
            sp = self._span(n)
            out.append(None if sp is None else self.string[sp[0]:sp[1]])
        return out[0] if len(out) == 1 else tuple(out)

    def groups(self, default=None):
        return tuple(default if sp is None else self.string[sp[0]:sp[1]] for sp in self._spans[1:])

    def groupdict(self, default=None):
        return {name: self.groups(default)[idx - 1] for name, idx in self.re.groupindex.items()}

    def span(self, n=0):
        sp = self._span(n)
        return (-1, -1) if sp is None else sp

    def start(self, n=0):
        return self.span(n)[0]

    def end(self, n=0):
        return self.span(n)[1]


class Pattern:
    def __init__(self, pattern):
        self.pattern = pattern
        self._node, self.groups, self.groupindex, self.flags = parse(pattern)

    def _at(self, s, pos, must=False, anchored=False):
        last = pos if anchored else len(s)
        for st in range(pos, last + 1):
            r = run(self._node, self.groups, s, st, must and st == pos, False, self.flags)
            if r is not None:
                return Match(self, s, st, r[0], r[1])
        return None

    def match(self, s):
        return self._at(s, 0, anchored=True)

    def search(self, s):
        return self._at(s, 0)

    def fullmatch(self, s):
        r = run(self._node, self.groups, s, 0, False, True, self.flags)
        return None if r is None else Match(self, s, 0, r[0], r[1])

    def finditer(self, s):
        pos, must = 0, False
        while pos <= len(s):
            m = self._at(s, pos, must)
            if m is None:
                return
            yield m
            pos, must = m.end(), m.end() == m.start()

    def findall(self, s):
        out = []
        for m in self.finditer(s):
            if self.groups == 0:
                out.append(m.group())
            elif self.groups == 1:
                out.append(m.group(1) or "")
            else:
                out.append(tuple("" if g is None else g for g in m.groups()))
        return out

    def sub(self, repl, s, count=0):
        tmpl = _template(repl, self.groups, self.groupindex)
        out, last, n = [], 0, 0
        for m in self.finditer(s):
            if count and n >= count:
                break
            out.append(s[last:m.start()])
            out.append("".join(p if isinstance(p, str) else (m.group(p) or "") for p in tmpl))
            last, n = m.end(), n + 1
        out.append(s[last:])
        return "".join(out)


def _template(repl, ngroups, names=None):
    names = names or {}
    parts, lit, i = [], [], 0

    def flush():
        if lit:
            parts.append("".join(lit))
            lit.clear()
    while i < len(repl):
        c = repl[i]
        if c != "\\":
            lit.append(c)
            i += 1
            continue
        if i + 1 >= len(repl):
            raise RegexError("bad escape (end of pattern)")
        d = repl[i + 1]
        if d.isdigit() and d != "0":
            n = int(d)
            if n > ngroups:
                raise RegexError("invalid group reference %d" % n)
            flush()
            parts.append(n)
            i += 2
        elif d == "g":
            j = repl.find(">", i)
            if not repl.startswith("<", i + 2) or j < 0:
                raise RegexError("bad group reference")
            ref = repl[i + 3:j]
            if ref.isdigit():
                n = int(ref)
            elif ref in names:
                n = names[ref]
            else:
                raise RegexError("unknown group name")
            if n > ngroups:
                raise RegexError("invalid group reference %d" % n)
            flush()
            parts.append(n)
            i = j + 1
        elif d == "\\":
            lit.append("\\")
            i += 2
        elif d == "n":
            lit.append("\n")
            i += 2
        elif d == "t":
            lit.append("\t")
            i += 2
        else:
            raise RegexError("bad escape \\%s" % d)
    flush()
    return parts


def compile(pattern):
    return Pattern(pattern)


def match(pattern, s):
    return compile(pattern).match(s)


def search(pattern, s):
    return compile(pattern).search(s)


def fullmatch(pattern, s):
    return compile(pattern).fullmatch(s)


def findall(pattern, s):
    return compile(pattern).findall(s)


def sub(pattern, repl, s, count=0):
    return compile(pattern).sub(repl, s, count)
