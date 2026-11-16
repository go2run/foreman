"""Discrete-event simulation of N workers running jobs.

Time starts at 0. At each time t that has events, in this order:
  1. cancellations scheduled for t (Scheduler.cancel(name, at=t)),
  2. attempt completions and attempt timeouts at t,
  3. retry-ready events at t (a job whose backoff delay ends at t becomes ready),
  4. deadline expiry at t,
  5. dispatch: while a worker is free, start the best ready job whose group has room
     (preemption: see below).
"Best" = highest priority, ties by submission order (first submitted first); a retried or
preempted job keeps its original submission order. A job is ready when all its deps are "ok"
and all its soft_deps have a final status. A job blocked only by its group limit is passed
over, and the next best job is tried.
Cancelling: a job that has not finished at the time of the cancel gets status "cancelled"
immediately (a running attempt stops and frees its worker and group slot right then; a job
waiting for a retry or for its dependencies is dropped); cancelling a finished job or an
unknown name is ignored. Dependents (hard) of a cancelled job are skipped.
"skipped" jobs get that status at the moment their blocking hard dependency reaches its final
non-ok status (and so, transitively, at the same time). When a job reaches any final status,
jobs that list it in soft_deps stop waiting for it (they may become ready at that moment).
Expiry: a job with a deadline that has not started its first attempt when time reaches the
deadline (checked in step 4, before dispatch, so a job that only becomes ready at its deadline
still expires) gets status "expired" (log event "expired"); its hard dependents are skipped.
Timeouts: an attempt with timeout < duration ends at start + timeout as a failed attempt; the
log event is "timeout" instead of "fail" (a job with fail_times also fails attempts normally).
Preemption: in dispatch, if the best ready candidate (group has room) is preemptive and no
worker is free, and some running job has strictly lower priority, the lowest-priority running
job is preempted (ties: the one that started most recently, then the one whose name sorts
first): its attempt is aborted (log event "preempt"), it does NOT count as an attempt (the
attempt number is reused), its worker and group slot are freed, and it becomes ready again
immediately with its original submission order. Then the candidate starts on the free worker.
A non-preemptive candidate never preempts. If the candidate's group has no room it is passed
over as usual (no preemption on its behalf).
"""
import heapq

from .graph import dependents, soft_dependents, validate
from .model import Report

CANCEL, DONE, RETRY, EXPIRE = 0, 1, 2, 3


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
        jobs, deps_of, soft_of = self.jobs, dependents(self.jobs), soft_dependents(self.jobs)
        rep = Report()
        events, seq = [], 0

        def push(t, kind, name, attempt=0, why=None):
            nonlocal seq
            seq += 1
            heapq.heappush(events, (t, kind, seq, name, attempt, why))

        for at, name in self.cancels:
            push(at, CANCEL, name)
        for n, j in jobs.items():
            if j.deadline is not None:
                push(j.deadline, EXPIRE, n)
        waiting = {n: len(j.deps) for n, j in jobs.items()}
        soft_waiting = {n: len(j.soft_deps) for n, j in jobs.items()}
        ready, running, attempt_no, started_seq = [], {}, {n: 0 for n in jobs}, {}
        group_use, final, ever_started = {}, rep.status, set()
        now = 0
        nstart = 0

        def log(ev, name):
            rep.log.append((now, ev, name))
            rep.makespan = now

        def maybe_ready(n):
            if n not in final and n not in ready and n not in running and waiting[n] == 0 and soft_waiting[n] == 0:
                ready.append(n)

        def finish(name, status):
            final[name] = status
            rep.finished[name] = now
            log(status, name)
            for d in soft_of[name]:
                if d not in final:
                    soft_waiting[d] -= 1
                    maybe_ready(d)

        def key(name):
            return (-jobs[name].priority, self.order[name])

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
                        stack.append(d)

        def attempt_failed(name, att, how):
            job = jobs[name]
            log(how, name)
            if att <= job.retries:
                delay = job.backoff * 2 ** (att - 1)
                if job.max_backoff is not None:
                    delay = min(delay, job.max_backoff)
                log("retry", name)
                push(now + delay, RETRY, name)
            else:
                finish(name, "failed")
                skip_dependents(name)

        for n in jobs:
            maybe_ready(n)

        first = True
        while True:
            if not first and not events:
                break
            if not first:
                now = events[0][0]
            first = False
            while events and events[0][0] == now:
                t, kind, _, name, att, why = heapq.heappop(events)
                if kind == CANCEL:
                    if name not in jobs or name in final:
                        continue
                    if name in running:
                        del running[name]
                        release(name)
                    if name in ready:
                        ready.remove(name)
                    finish(name, "cancelled")
                    skip_dependents(name)
                elif kind == DONE:
                    if running.get(name) != att:
                        continue  # stale (cancelled or preempted)
                    del running[name]
                    release(name)
                    job = jobs[name]
                    att = attempt_no[name]
                    if why == "timeout":
                        attempt_failed(name, att, "timeout")
                    elif att <= job.fail_times:
                        attempt_failed(name, att, "fail")
                    else:
                        finish(name, "ok")
                        for d in deps_of[name]:
                            if d not in final:
                                waiting[d] -= 1
                                maybe_ready(d)
                elif kind == RETRY:
                    if name not in final:
                        ready.append(name)
                else:  # EXPIRE
                    if name not in final and name not in ever_started:
                        if name in ready:
                            ready.remove(name)
                        finish(name, "expired")
                        skip_dependents(name)
            while True:
                cands = sorted(ready, key=key)
                pick = None
                for c in cands:
                    g = jobs[c].group
                    lim = self.group_limits.get(g) if g is not None else None
                    if lim is None or group_use.get(g, 0) < lim:
                        pick = c
                        break
                if pick is None:
                    break
                if len(running) >= self.workers:
                    if not jobs[pick].preemptive:
                        break
                    lower = [r for r in running if jobs[r].priority < jobs[pick].priority]
                    if not lower:
                        break
                    victim = min(lower, key=lambda r: (jobs[r].priority, -started_seq[r], r))
                    del running[victim]
                    release(victim)
                    attempt_no[victim] -= 1
                    rep.attempts[victim] = attempt_no[victim]
                    if attempt_no[victim] == 0:
                        del rep.attempts[victim]
                        ever_started.discard(victim)
                    log("preempt", victim)
                    ready.append(victim)
                    continue
                ready.remove(pick)
                g = jobs[pick].group
                if g is not None:
                    group_use[g] = group_use.get(g, 0) + 1
                attempt_no[pick] += 1
                nstart += 1
                started_seq[pick] = nstart
                running[pick] = nstart  # unique token (attempt numbers are reused after a preemption)
                ever_started.add(pick)
                rep.attempts[pick] = attempt_no[pick]
                log("start", pick)
                job = jobs[pick]
                if job.timeout is not None and job.timeout < job.duration:
                    push(now + job.timeout, DONE, pick, nstart, "timeout")
                else:
                    push(now + job.duration, DONE, pick, nstart)
        return rep
