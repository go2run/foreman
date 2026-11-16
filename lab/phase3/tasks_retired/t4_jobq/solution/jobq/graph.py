"""Dependency graph helpers."""
from .model import CycleError


def validate(jobs):
    """jobs: dict name -> Job. Raise KeyError(name) for an unknown dependency and CycleError for cycles."""
    for j in jobs.values():
        for d in j.deps + j.soft_deps:
            if d not in jobs:
                raise KeyError(d)
    # iterative Tarjan SCC: nodes in an SCC of size > 1, or with a self-loop, are on a cycle
    index, low, onstack, stack, counter, bad = {}, {}, set(), [], [0], set()
    for root in sorted(jobs):
        if root in index:
            continue
        work = [(root, iter(jobs[root].deps + jobs[root].soft_deps))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        onstack.add(root)
        while work:
            node, it = work[-1]
            adv = False
            for d in it:
                if d not in index:
                    index[d] = low[d] = counter[0]
                    counter[0] += 1
                    stack.append(d)
                    onstack.add(d)
                    work.append((d, iter(jobs[d].deps + jobs[d].soft_deps)))
                    adv = True
                    break
                if d in onstack:
                    low[node] = min(low[node], index[d])
            if adv:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    x = stack.pop()
                    onstack.discard(x)
                    comp.append(x)
                    if x == node:
                        break
                if len(comp) > 1 or node in jobs[node].deps + jobs[node].soft_deps:
                    bad.update(comp)
    if bad:
        raise CycleError(sorted(bad))


def dependents(jobs):
    """name -> list of names that directly depend on it."""
    out = {n: [] for n in jobs}
    for j in jobs.values():
        for d in j.deps:
            out[d].append(j.name)
    return out


def soft_dependents(jobs):
    """name -> list of names that list it in soft_deps."""
    out = {n: [] for n in jobs}
    for j in jobs.values():
        for d in j.soft_deps:
            out[d].append(j.name)
    return out
