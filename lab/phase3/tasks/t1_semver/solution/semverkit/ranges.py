"""Reference solution for t1 (kept outside the worker's copy)."""
import re

from .version import Version

_NUM = r"0|[1-9]\d*"
_XR = rf"(?:{_NUM}|[xX*])"
_ID = r"[0-9A-Za-z-]+"
_PARTIAL = re.compile(
    rf"^[=]?\s*[vV]?({_XR})(?:\.({_XR})(?:\.({_XR})"
    rf"(?:-({_ID}(?:\.{_ID})*))?(?:\+({_ID}(?:\.{_ID})*))?)?)?$"
)
_OPS = (">=", "<=", ">", "<", "=", "^", "~")


class _Cmp:
    __slots__ = ("op", "ver")

    def __init__(self, op, ver):
        self.op, self.ver = op, ver

    def test(self, v):
        if self.op == ">=":
            return v >= self.ver
        if self.op == ">":
            return v > self.ver
        if self.op == "<=":
            return v <= self.ver
        if self.op == "<":
            return v < self.ver
        return v == self.ver

    def __str__(self):
        return f"{self.op}{self.ver}"


def _v(ma, mi, pa, pre=()):
    return Version(ma, mi, pa, pre)


def _parse_partial(text):
    m = _PARTIAL.match(text)
    if not m:
        raise ValueError(f"invalid version in range: {text!r}")
    parts = []
    for g in m.group(1, 2, 3):
        if g is None or g in ("x", "X", "*"):
            break
        parts.append(int(g))
    pre = m.group(4)
    if pre is not None:
        if len(parts) < 3:
            raise ValueError(f"prerelease on a partial version: {text!r}")
        pre = Version.parse(f"0.0.0-{pre}").prerelease
    else:
        pre = ()
    return parts, pre


def _primitive(op, text):
    parts, pre = _parse_partial(text)
    n = len(parts)
    if op == "^":
        if n == 0:
            return []
        if n == 3:
            ma, mi, pa = parts
            lo = _v(ma, mi, pa, pre)
            if ma > 0:
                hi = _v(ma + 1, 0, 0, (0,))
            elif mi > 0:
                hi = _v(0, mi + 1, 0, (0,))
            else:
                hi = _v(0, 0, pa + 1, (0,))
            return [_Cmp(">=", lo), _Cmp("<", hi)]
        if n == 2:
            ma, mi = parts
            lo = _v(ma, mi, 0)
            hi = _v(ma + 1, 0, 0, (0,)) if ma > 0 else _v(0, mi + 1, 0, (0,))
            return [_Cmp(">=", lo), _Cmp("<", hi)]
        ma = parts[0]
        return [_Cmp(">=", _v(ma, 0, 0)), _Cmp("<", _v(ma + 1, 0, 0, (0,)))]
    if op == "~":
        if n == 0:
            return []
        if n == 1:
            return [_Cmp(">=", _v(parts[0], 0, 0)), _Cmp("<", _v(parts[0] + 1, 0, 0, (0,)))]
        lo = _v(parts[0], parts[1], parts[2] if n == 3 else 0, pre)
        return [_Cmp(">=", lo), _Cmp("<", _v(parts[0], parts[1] + 1, 0, (0,)))]
    if n == 3:
        return [_Cmp(op or "=", _v(*parts, pre))]
    # partial / wildcard with a plain operator
    if n == 0:
        if op in ("", "=", ">=", "<="):
            return []
        raise ValueError(f"invalid comparator: {op}{text}")
    if n == 1:
        lo, nxt = _v(parts[0], 0, 0), _v(parts[0] + 1, 0, 0)
    else:
        lo, nxt = _v(parts[0], parts[1], 0), _v(parts[0], parts[1] + 1, 0)
    nxt0 = Version(nxt.major, nxt.minor, nxt.patch, (0,))
    if op in ("", "="):
        return [_Cmp(">=", lo), _Cmp("<", nxt0)]
    if op == ">":
        return [_Cmp(">=", nxt)]
    if op == ">=":
        return [_Cmp(">=", lo)]
    if op == "<":
        return [_Cmp("<", Version(lo.major, lo.minor, lo.patch, (0,)))]
    if op == "<=":
        return [_Cmp("<", nxt0)]
    raise ValueError(op)


def _hyphen_upper(text):
    parts, pre = _parse_partial(text)
    n = len(parts)
    if n == 3:
        return [_Cmp("<=", _v(*parts, pre))]
    if n == 0:
        return []
    if n == 1:
        return [_Cmp("<", _v(parts[0] + 1, 0, 0, (0,)))]
    return [_Cmp("<", _v(parts[0], parts[1] + 1, 0, (0,)))]


def _hyphen_lower(text):
    parts, pre = _parse_partial(text)
    if not parts:
        return []
    while len(parts) < 3:
        parts.append(0)
    return [_Cmp(">=", _v(*parts, pre))]


def _parse_set(text):
    s = text.strip()
    if s == "":
        return []
    m = re.match(r"^(\S+)\s+-\s+(\S+)$", s)
    if m:
        return _hyphen_lower(m.group(1)) + _hyphen_upper(m.group(2))
    # glue operators to their versions
    tokens = re.findall(r"(?:>=|<=|>|<|=|\^|~)?\s*[^\s<>=^~]+|\S+", s)
    out = []
    for tok in tokens:
        tok = tok.strip()
        op = ""
        for o in _OPS:
            if tok.startswith(o):
                op = o
                tok = tok[len(o):].strip()
                break
        if tok == "" or tok[0] in "<>=^~":
            raise ValueError(f"invalid range: {text!r}")
        out.extend(_primitive(op, tok))
    return out


class Range:
    def __init__(self, spec):
        if not isinstance(spec, str):
            raise ValueError(f"not a range: {spec!r}")
        self.spec = spec
        self.sets = [_parse_set(part) for part in spec.split("||")]

    @staticmethod
    def _coerce(version):
        if isinstance(version, Version):
            return version
        return Version.parse(version)

    def _test_set(self, cmps, v, include_prerelease):
        if not all(c.test(v) for c in cmps):
            return False
        if v.prerelease and not include_prerelease:
            return any(c.ver.prerelease and c.ver.release_tuple() == v.release_tuple() for c in cmps)
        return True

    def matches(self, version, include_prerelease=False):
        v = self._coerce(version)
        return any(self._test_set(s, v, include_prerelease) for s in self.sets)

    def __str__(self):
        return " || ".join(" ".join(str(c) for c in s) if s else "*" for s in self.sets)


def satisfies(version, spec, include_prerelease=False):
    return Range(spec).matches(version, include_prerelease)


def max_satisfying(versions, spec, include_prerelease=False):
    r = Range(spec)
    best, best_v = None, None
    for item in versions:
        try:
            v = Range._coerce(item)
        except ValueError:
            continue
        if r.matches(v, include_prerelease) and (best_v is None or v > best_v):
            best, best_v = item, v
    return best
