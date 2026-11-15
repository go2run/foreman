"""Semantic Version 2.0.0 parsing and precedence. This module is complete."""
import re
from functools import total_ordering

_IDENT = r"[0-9A-Za-z-]+"
_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    rf"(?:-({_IDENT}(?:\.{_IDENT})*))?"
    rf"(?:\+({_IDENT}(?:\.{_IDENT})*))?$"
)


def _parse_pre(text):
    out = []
    for part in text.split("."):
        if part.isdigit():
            if len(part) > 1 and part[0] == "0":
                raise ValueError(f"numeric prerelease identifier with leading zero: {part!r}")
            out.append(int(part))
        else:
            out.append(part)
    return tuple(out)


@total_ordering
class Version:
    """An immutable semantic version. Build metadata is kept but ignored for precedence."""

    __slots__ = ("major", "minor", "patch", "prerelease", "build")

    def __init__(self, major, minor, patch, prerelease=(), build=()):
        self.major = int(major)
        self.minor = int(minor)
        self.patch = int(patch)
        self.prerelease = tuple(prerelease)
        self.build = tuple(build)

    @classmethod
    def parse(cls, text):
        """Parse 'MAJOR.MINOR.PATCH[-PRE][+BUILD]'. A leading 'v' or '=' is allowed."""
        if not isinstance(text, str):
            raise ValueError(f"not a version string: {text!r}")
        s = text.strip()
        if s.startswith("="):
            s = s[1:].lstrip()
        if s[:1] in ("v", "V"):
            s = s[1:]
        m = _RE.match(s)
        if not m:
            raise ValueError(f"invalid version: {text!r}")
        pre = _parse_pre(m.group(4)) if m.group(4) else ()
        build = tuple(m.group(5).split(".")) if m.group(5) else ()
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)), pre, build)

    @property
    def is_prerelease(self):
        return bool(self.prerelease)

    def release_tuple(self):
        return (self.major, self.minor, self.patch)

    def _key(self):
        return (self.major, self.minor, self.patch)

    def __eq__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return self._key() == other._key() and self.prerelease == other.prerelease

    def __hash__(self):
        return hash((self._key(), self.prerelease))

    def __lt__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        if self._key() != other._key():
            return self._key() < other._key()
        a, b = self.prerelease, other.prerelease
        if a == b:
            return False
        if not a:
            return False  # a release is greater than any of its prereleases
        if not b:
            return True
        for x, y in zip(a, b):
            if x == y:
                continue
            xi, yi = isinstance(x, int), isinstance(y, int)
            if xi and yi:
                return x < y
            if xi != yi:
                return xi  # numeric identifiers sort before alphanumeric ones
            return x < y
        return len(a) < len(b)

    def __str__(self):
        s = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            s += "-" + ".".join(str(p) for p in self.prerelease)
        if self.build:
            s += "+" + ".".join(self.build)
        return s

    def __repr__(self):
        return f"Version({str(self)!r})"
