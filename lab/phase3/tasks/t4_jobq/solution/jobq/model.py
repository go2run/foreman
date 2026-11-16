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
  group      optional resource group name; Scheduler(group_limits={"db": 1}) limits how many
             jobs of a group run at the same time (groups without a limit are unlimited)

Final statuses in Report.status: "ok", "failed" (out of retries), "skipped" (a dependency,
direct or indirect, ended not-ok or was skipped; the job never ran), "cancelled".
"""


class CycleError(Exception):
    """Raised by Scheduler.run() when the dependency graph has a cycle. args[0] is the sorted
    list of job names that take part in some cycle."""


class Job:
    def __init__(self, name, duration, priority=0, deps=(), retries=0, fail_times=0,
                 backoff=1, max_backoff=None, group=None):
        self.name = name
        self.duration = duration
        self.priority = priority
        self.deps = tuple(deps)
        self.retries = retries
        self.fail_times = fail_times
        self.backoff = backoff
        self.max_backoff = max_backoff
        self.group = group


class Report:
    def __init__(self):
        self.status = {}     # name -> final status
        self.finished = {}   # name -> time the job reached its final status
        self.log = []        # (time, event, name): event in start, ok, fail, retry, skipped, cancelled, failed
        self.attempts = {}   # name -> number of attempts started
        self.makespan = 0    # time of the last event (0 if nothing happened)
