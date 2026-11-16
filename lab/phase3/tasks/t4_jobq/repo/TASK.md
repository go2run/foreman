# Task: fix the `jobq` scheduler simulation

`jobq` simulates a pool of workers running jobs with priorities, dependencies, retries with
exponential backoff, resource-group limits and cancellation, in virtual time
(`jobq/model.py`: data model, `jobq/graph.py`: graph validation, `jobq/scheduler.py`: the
event loop). Users report jobs running in the wrong order, wrong retry counts and delays,
dependents that run when they should be skipped, workers or group slots that never come
back, and a cycle that goes unnoticed. The docstrings at the top of `model.py` and
`scheduler.py` are the specification of the intended behaviour. The code has several bugs, in
more than one module; find and fix them all. Fix the library, not the tests, and keep the
public API unchanged.

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests than
the public ones will be used to check your work; they follow the docstrings.
