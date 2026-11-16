"""Discrete-event simulation of N workers running jobs.

Time starts at 0. At each time t that has events, in this order:
  1. cancellations scheduled for t (Scheduler.cancel(name, at=t)),
  2. attempt completions at t,
  3. retry-ready events at t (a job whose backoff delay ends at t becomes ready),
  4. dispatch: while a worker is free, start the best ready job whose group has room.
"Best" = highest priority, ties by submission order (first submitted first); a retried job
keeps its original submission order. Jobs whose dependencies are all "ok" are ready.
A job blocked only by its group limit is passed over, and the next best job is tried.
Cancelling: a job that has not finished at the time of the cancel gets status "cancelled"
immediately (a running attempt stops and frees its worker and group slot right then; a job
waiting for a retry or for its dependencies is dropped); cancelling a finished job or an
unknown name is ignored. Dependents of a cancelled job are skipped.
"skipped" jobs get that status at the moment their blocking dependency reaches its final non-ok
status (and so, transitively, at the same time).
"""
import heapq

from .graph import dependents, validate
from .model import Report

CANCEL, DONE, RETRY = 0, 1, 2


class Scheduler:
    def __init__(self, workers=1, group_limits=None):
        self.workers = workers
        self.group_limits = dict(group_limits or {})
        self.jobs = {}
        self.order = {}
        self.cancels = []

    def submit(self, job):
        if job.name in self.jobs:
            raise ValueError("duplicate job %r" % job.name)
        self.order[job.name] = len(self.order)
        self.jobs[job.name] = job

    def cancel(self, name, at):
        self.cancels.append((at, name))

    def run(self):
        validate(self.jobs)
        jobs, deps_of = self.jobs, dependents(self.jobs)
        rep = Report()
        events, seq = [], 0

        def push(t, kind, name, attempt=0):
            nonlocal seq
            seq += 1
            heapq.heappush(events, (t, kind, seq, name, attempt))

        for at, name in self.cancels:
            push(at, CANCEL, name)
        waiting = {n: len([d for d in j.deps]) for n, j in jobs.items()}  # unmet dependency count
        ready, running, attempt_no = [], {}, {n: 0 for n in jobs}
        group_use = {}
        final = rep.status
        now = 0

        def log(ev, name):
            rep.log.append((now, ev, name))
            rep.makespan = now

        def finish(name, status):
            final[name] = status
            rep.finished[name] = now
            log(status if status != "ok" else "ok", name)

        def key(name):
            return (-jobs[name].priority, name)

        def release(name):
            g = jobs[name].group
            if g is not None:
                group_use[g] -= 1

        def skip_dependents(name):
            stack = [name]
            while stack:
                cur = stack.pop()
                for d in deps_of[cur]:
                    if d not in final:
                        if d in ready:
                            ready.remove(d)
                        finish(d, "skipped")

        for n in jobs:
            if waiting[n] == 0:
                ready.append(n)

        first = True
        while True:
            if not first and not events:
                break
            if events and not first:
                now = events[0][0]
            first = False
            while events and events[0][0] == now:
                t, kind, _, name, att = heapq.heappop(events)
                if kind == CANCEL:
                    if name not in jobs or name in final:
                        continue
                    if name in running:
                        pass  # worker is released when the attempt ends
                    if name in ready:
                        ready.remove(name)
                    finish(name, "cancelled")
                    skip_dependents(name)
                elif kind == DONE:
                    if running.get(name) != att:
                        continue
                    if name in final:
                        del running[name]
                        release(name)
                        continue
                    del running[name]
                    release(name)
                    job = jobs[name]
                    if att <= job.fail_times:
                        log("fail", name)
                        if att < job.retries:
                            delay = job.backoff * 2 ** att
                            if job.max_backoff is not None:
                                delay = min(delay, job.max_backoff)
                            log("retry", name)
                            push(now + delay, RETRY, name)
                        else:
                            finish(name, "failed")
                            skip_dependents(name)
                    else:
                        finish(name, "ok")
                        for d in deps_of[name]:
                            if d not in final:
                                waiting[d] -= 1
                                if waiting[d] == 0:
                                    ready.append(d)
                else:  # RETRY
                    if name not in final:
                        ready.append(name)
            # dispatch
            while len(running) < self.workers:
                cands = sorted(ready, key=key)
                pick = None
                for c in cands[:1]:
                    g = jobs[c].group
                    lim = self.group_limits.get(g) if g is not None else None
                    if lim is None or group_use.get(g, 0) < lim:
                        pick = c
                        break
                if pick is None:
                    break
                ready.remove(pick)
                g = jobs[pick].group
                if g is not None:
                    group_use[g] = group_use.get(g, 0) + 1
                attempt_no[pick] += 1
                running[pick] = attempt_no[pick]
                rep.attempts[pick] = attempt_no[pick]
                log("start", pick)
                push(now + jobs[pick].duration, DONE, pick, attempt_no[pick])
        return rep
