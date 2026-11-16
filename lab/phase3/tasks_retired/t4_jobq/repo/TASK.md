# Task: fix the `jobq` scheduler simulation and add four features

`jobq` simulates a pool of workers running jobs with priorities, dependencies, retries with
exponential backoff, resource-group limits and cancellation, in virtual time
(`jobq/model.py`: data model, `jobq/graph.py`: graph validation, `jobq/scheduler.py`: the
event loop). Users report jobs running in the wrong order, wrong retry counts and delays,
dependents that run when they should be skipped, workers or group slots that never come
back, and a cycle that goes unnoticed. The docstrings at the top of `model.py` and
`scheduler.py` are the specification of the existing behaviour. The code has several bugs, in
more than one module; find and fix them all. Then add the four features below. Fix the
library, not the tests, and keep the existing public API unchanged (new `Job` keyword
arguments are added at the end, all optional).

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work; they follow the docstrings and this text.
Update the docstrings if you change documented behaviour.

## New features

Event order at one time t becomes: (1) cancellations, (2) attempt completions and timeouts,
(3) retry-ready events, (4) deadline expiry, (5) dispatch.

1. **`timeout`** (`Job(..., timeout=None)`): an attempt whose `duration` is greater than
   `timeout` is killed `timeout` time units after it started. That attempt counts as failed
   (log event `"timeout"` instead of `"fail"`) and the usual retry/backoff rules apply, and the
   worker and group slot are freed at that moment. `duration == timeout` is fine (no timeout).
   A timed-out attempt fails whatever `fail_times` says.
2. **`deadline`** (`Job(..., deadline=None)`, an absolute time): if the job has not started its
   first attempt when time reaches the deadline, it gets status `"expired"` (log event
   `"expired"`, `Report.finished` set), and its hard dependents are skipped. This check happens
   in step (4), before dispatch, so a job that only becomes ready at its deadline still
   expires, and `deadline=0` expires before anything starts. A job that has started at least
   once is never expired, even if it is waiting for a retry or was preempted.
3. **`soft_deps`** (`Job(..., soft_deps=())`): names that must reach a final status (any: ok,
   failed, skipped, cancelled, expired) before the job can start. Unlike `deps`, a bad outcome
   does not skip the job. They must exist (`KeyError`) and take part in cycle detection
   (`CycleError` lists the job names on cycles as before).
4. **Preemption** (`Job(..., preemptive=False)`): during dispatch, if the best ready candidate
   (the best job whose group has room, as before) is `preemptive`, no worker is free, and some
   running job has strictly lower priority, the lowest-priority running job is preempted. Ties
   go to the job that started most recently, then to the name that sorts first. The victim's
   attempt is aborted (log event `"preempt"`), it does **not** count as an attempt
   (`Report.attempts` and the attempt number used for retries are as if it never started;
   if that was its only attempt it has no entry in `attempts` and counts as "not started" for
   `deadline` purposes), its worker and group slot are freed, and it becomes ready again
   immediately with its original submission order; when it runs again it starts from scratch.
   Then the candidate starts on the freed worker and dispatch continues. A non-preemptive
   candidate never preempts; if the candidate's group is full it is passed over as usual (no
   preemption on its behalf).
