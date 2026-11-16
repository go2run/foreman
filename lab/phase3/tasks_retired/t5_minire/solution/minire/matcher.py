from .parser import parse


def _in_set(neg, items, ch):
    o = ord(ch)
    hit = any(lo <= o <= hi for lo, hi in items)
    return hit != neg


def _isword(s, i):
    return 0 <= i < len(s) and (s[i].isalnum() and s[i].isascii() or s[i] == "_")


def run(node, ngroups, s, st, must_advance, must_end=False, flags=frozenset()):
    """Try to match at position st. Return (end, caps) or None; caps is a tuple of (start, end) or None per group."""
    n = len(s)
    icase, dotall, multi = "i" in flags, "s" in flags, "m" in flags

    def m(node, i, caps, k):
        t = node[0]
        if t == "lit":
            if i < n and (s[i] == node[1] or (icase and s[i].lower() == node[1].lower())):
                return k(i + 1, caps)
            return None
        if t == "any":
            return k(i + 1, caps) if i < n and (dotall or s[i] != "\n") else None
        if t == "set":
            if i >= n:
                return None
            ch = s[i]
            if icase:
                hit = any(lo <= o <= hi for lo, hi in node[2] for o in {ord(ch), ord(ch.lower()), ord(ch.upper())})
                ok = hit != node[1]
            else:
                ok = _in_set(node[1], node[2], ch)
            return k(i + 1, caps) if ok else None
        if t == "cat":
            items = node[1]

            def step(idx, j, c):
                if idx == len(items):
                    return k(j, c)
                return m(items[idx], j, c, lambda j2, c2: step(idx + 1, j2, c2))
            return step(0, i, caps)
        if t == "alt":
            for b in node[1]:
                r = m(b, i, caps, k)
                if r is not None:
                    return r
            return None
        if t == "group":
            idx = node[1]

            def after(j, c):
                c = list(c)
                c[idx - 1] = (i, j)
                return k(j, tuple(c))
            return m(node[2], i, caps, after)
        if t == "ncgroup":
            return m(node[1], i, caps, k)
        if t == "rep":
            _, sub, lo, hi, greedy = node

            def attempt(count, pos, c):
                def iterate():
                    if hi is not None and count >= hi:
                        return None

                    def nxt(j, c2):
                        if j == pos and count + 1 >= lo:
                            return k(j, c2)
                        return attempt(count + 1, j, c2)
                    return m(sub, pos, c, nxt)
                if greedy:
                    r = iterate()
                    if r is not None:
                        return r
                    return k(pos, c) if count >= lo else None
                if count >= lo:
                    r = k(pos, c)
                    if r is not None:
                        return r
                return iterate()
            return attempt(0, i, caps)
        if t == "bol":
            return k(i, caps) if i == 0 or (multi and s[i - 1] == "\n") else None
        if t == "eol":
            if i == n or (multi and s[i] == "\n") or (i == n - 1 and s[i] == "\n"):
                return k(i, caps)
            return None
        if t == "bos":
            return k(i, caps) if i == 0 else None
        if t == "eos":
            return k(i, caps) if i == n else None
        if t == "look":
            _, ahead, neg, sub, w = node
            if ahead:
                r = m(sub, i, caps, lambda j, c: (j, c))
            elif i - w < 0:
                r = None
            else:
                r = m(sub, i - w, caps, lambda j, c: (j, c) if j == i else None)
            if neg:
                return k(i, caps) if r is None else None
            return None if r is None else k(i, r[1])
        if t == "atomic":
            r = m(node[1], i, caps, lambda j, c: (j, c))
            return None if r is None else k(r[0], r[1])
        if t == "wordb":
            b = _isword(s, i - 1) != _isword(s, i)
            return k(i, caps) if b != node[1] else None
        if t == "backref":
            g = caps[node[1] - 1]
            if g is None:
                return None
            sub = s[g[0]:g[1]]
            if s.startswith(sub, i) or (icase and s[i:i + len(sub)].lower() == sub.lower()):
                return k(i + len(sub), caps)
            return None
        raise AssertionError(t)

    def final(j, c):
        if (must_advance and j == st) or (must_end and j != n):
            return None
        return (j, c)

    return m(node, st, (None,) * ngroups, final)
