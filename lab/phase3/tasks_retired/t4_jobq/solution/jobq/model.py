"""Data model.

Job fields
  name       unique string
  duration   time units one attempt runs for (int >= 1)
  priority   higher runs first (default 0)
  deps       names of jobs that must finish with status "ok" first
  retries    number of retries after a failed attempt (attempts allowed = retries + 1)
  fail_times how many leading attempts fail (simulation input): attempt k fails iff k <= fail_times
  backoff    delay before retry number r (r = 1 for the first retry) is
             min(backoff * 2 ** (r - 1), max_backoff); the delay counts from the moment the failed attempt ended
  max_backoff cap for the delay (default: no cap)
  timeout    optional; an attempt that would run longer than `timeout` (duration > timeout) is killed
             `timeout` time units after it started; that attempt counts as failed (event "timeout" in
             the log instead of "fail"), and the usual retry rules apply
  deadline   optional absolute time; if the job has not started its first attempt by then it gets
             status "expired" at that moment (a job that has started is never expired)
  soft_deps  names that must reach a final status (any status) before the job can start, but whose
             failure does not skip the job; they take part in cycle detection and must exist (KeyError)
  preemptive if true and no worker is free, the job may preempt a running job (see scheduler.py)
  group      optional resource group name; Scheduler(group_limits={"db": 1}) limits how many
             jobs of a group run at the same time (groups without a limit are unlimited)

Final statuses in Report.status: "ok", "failed" (out of retries), "expired", "skipped" (a hard dependency,
direct or indirect, ended not-ok (failed, cancelled, expired) or was skipped; the job never ran), "cancelled".
"""


class CycleError(Exception):
    """Raised by Scheduler.run() when the dependency graph has a cycle. args[0] is the sorted
    list of job names that take part in some cycle."""


class Job:
    def __init__(self, name, duration, priority=0, deps=(), retries=0, fail_times=0,
                 backoff=1, max_backoff=None, group=None, timeout=None, deadline=None, soft_deps=(),
                 preemptive=False):
        self.name = name
        self.duration = duration
        self.priority = priority
        self.deps = tuple(deps)
        self.retries = retries
        self.fail_times = fail_times
        self.backoff = backoff
        self.max_backoff = max_backoff
        self.group = group
        self.timeout = timeout
        self.deadline = deadline
        self.soft_deps = tuple(soft_deps)
        self.preemptive = preemptive


class Report:
    def __init__(self):
        self.status = {}     # name -> final status
        self.finished = {}   # name -> time the job reached its final status
        self.log = []        # (time, event, name): event in start, ok, fail, retry, skipped, cancelled, failed
        self.attempts = {}   # name -> number of attempts started
        self.makespan = 0    # time of the last event (0 if nothing happened)
