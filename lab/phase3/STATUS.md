# Phase 3 status (strong model = Opus 5.5 at xhigh effort; no waiting for any reset)

## Where things stand

- Tasks t1_semver, t2_ledger, t3_calc (original, easy) and t4_diff, t5_toml, t6_rrule (new, hard,
  frozen in commit "Phase 3: freeze hard tasks t4-t6"). Retired candidates are in `tasks_retired/`.
- Run tag `full`, cheap arms only so far: B1 (Haiku) and B2 (agy gemini-3.8-flash-low), 3 runs
  per task on all six tasks. No A, C1 or C2 run of the new matrix has been done. The earlier Fable
  records (`full_limit_hit`, the pilot and the first partial full run) stay on record as
  reference only and are not counted.
- `results/STOP_CLAUDE` still exists. It was written by the old Fable limit and keeps the runner from
  starting A, C1 and C2. Remove it when you start the strong-model runs (see below).

## Why the tasks were made harder after the pilot (honest record)

The pilot tasks t1-t3 were too easy: B1 got 99-100% hidden-test pass rate and B2 98-100%. With no
headroom, assistance can only add cost, so the matrix could not answer whether strong-model
assistance makes a cheap model more efficient. The tasks were therefore redesigned after seeing
the pilot and the B1/B2 results. **Calibration used only the cheap arms (B1 Haiku, B2 agy), never
A, C1 or C2 results**, and every round is in `results/calibration.jsonl` (tags calib1..calib4;
calibration runs are not tagged `full`). Four rounds (initial + 3 adjustments), all saturated:

| round | tasks | B1 mean | B2 |
|---|---|---|---|
| 1 | jobq (7 bugs), minire (regex engine), recur (8 bugs) | 98-100% | 100% |
| 2 | same + 4/5/5 extra features | 99-100% | 95-100% |
| 3 | tinywrap (textwrap clone), tinytoml, tinyrrule (written semantics) | 99-100% | 100% (one timeout) |
| 4 | tinydiff (difflib clone), tinytoml + dumps, tinyrrule with only a dateutil oracle | 100% | 92-100% |

The target of 40-90% B1 mean was **not reached**: Haiku solves every task I could build in this
form. The three tasks were frozen anyway after the adjustment budget (3 rounds) was used.
Expect little headroom on quality; the comparison will mostly be about time and cost. The
tasks are differential tests against the standard library (`difflib`, `tomllib`) or `dateutil`
(expected outputs embedded in the hidden test file; the worker gets an opaque oracle for
t6_rrule). The hidden tests also reject library code that imports the oracle module.

## Cheap-arm results so far (tag `full`, 3 runs each, hidden-test pass rate)

| task | B1 Haiku | B2 agy flash-low |
|---|---|---|
| t1_semver | 100% (29/29 x3), ~99 s, $0.02 | 100%, ~134 s |
| t2_ledger | 99% (22/23, 23/23, 23/23), ~43 s, $0.013 | 97%, ~111 s |
| t3_calc | 100%, ~79 s, $0.021 | 100%, ~227 s |
| t4_diff | 100% (37/37 x3), ~43 s, $0.016 | 100%, ~128 s |
| t5_toml | 100% (53/53 x3), ~255 s, $0.072 | 99% (53, 53, 51 of 53), ~340 s |
| t6_rrule | 99% (37/38, 38/38, 38/38), all three ~1200 s (two hit the 20 min limit), $0.055-0.20 | **3% (1/38 x3), all three timed out at 1200 s** |

t6_rrule is the only task with a real quality gap: B2 spent the whole 20 minutes in each run,
ended with a non-working library (public tests 0 of 4 passing) and a result with `is_error`.
B1 passes but is slow and expensive there, because it uses the oracle heavily. A fourth B2 run in
calibration (tag calib4) got 35/38 in 1023 s, so B2's t6 result is high-variance.
Everything else is saturated, so on t1-t5 an assistant cannot raise quality for B1 or B2; the
comparison there is about cost and time only.

## Pre-registered plan for the strong-model runs (nothing waits for a reset)

Strong model: **Opus 5.5 at xhigh effort** (`claude -p --model opus --effort xhigh`), for arm A and
for the supervisor of C1 and C2. The runner and the supervisor daemon take it as settings (not
hardcoded): env `P3_STRONG_MODEL` (default `opus`) and `P3_STRONG_EFFORT` (default `xhigh`);
`supervisor.py` has `--model` and `--effort`; `run_one.py` records `effort` and `strong_model`
in every run record. (Changed in this round; earlier records say `fable` and are reference only.)

Runs, all under tag `full`, decided before seeing any A or C result:

- t4_diff, t5_toml, t6_rrule: arms A, C1, C2, **3 runs each** (27 runs).
- t1_semver, t2_ledger, t3_calc: arms A, C1, C2, **1 run each** (9 runs), enough to confirm the
  easy-task pattern.
- Total 36 strong-model runs: 12 arm A runs and 24 supervised runs.

Resume commands (from the repo root; completed runs are skipped, so these are safe to repeat;
do not pass `--write-status`, it would overwrite this file):

```bash
export PATH="/usr/local/share/npm-global/bin:$HOME/.local/bin:$PATH"
rm lab/phase3/results/STOP_CLAUDE      # old Fable limit marker; the safeguard guards A, C1, C2
python3 lab/phase3/runner/matrix.py --tag full --tasks t4_diff,t5_toml,t6_rrule --arms A,C1,C2 --runs 3
python3 lab/phase3/runner/matrix.py --tag full --tasks t1_semver,t2_ledger,t3_calc --arms A,C1,C2 --runs 1
# optional overrides: P3_STRONG_MODEL=opus P3_STRONG_EFFORT=xhigh
```

If a Claude usage limit is hit, the runner re-tags that record `full_limit_hit`, rewrites
`STOP_CLAUDE` and stops the Claude lane; rerun the same commands after removing the file again.

Estimated strong-model cost (an estimate, not measured: no Opus xhigh run has been done): the
Fable pilot cost about $2 per A run and $0.6-1.6 of supervisor per C run for a medium task. Take
$1-4 per A run, so $12-50 for 12 runs, and $0.5-2 per supervised run, so $12-48 for 24 runs;
about $25-100 API-equivalent in total. Xhigh effort and the longer t4-t6 tasks (up to 20 min)
push toward the upper end. Measure the first runs and adjust.

## Reading the result honestly

The original brief's success criterion (C more efficient than A only if quality is not below A and
cost is lower, and better than B) can only be satisfied on t6_rrule for quality, since the cheap
arms already match any strong arm on t1-t5. If B1 is as good as A everywhere except time, the
likely verdict is negative: assistance cannot beat the cheap model alone on quality, and adds
cost. Report that if it is what the data say.

---

## Paused by the user (2026-11-16 18:38 CST)

The user paused phase 3 to make room for higher-priority work. Every matrix, worker and
supervisor process was stopped and `results/STOP_CLAUDE` was restored. The in-flight C1 and C2 runs were interrupted and relabelled `full_halted`. Neither counts, and both will
be re-run. For information only: when the C1 run (Haiku with Opus gates) was killed at 564 s,
its repo already passed 38/38 hidden tests. Its 3 gates cost $0.24 of Opus, with replies taking
10–48 s. B1 alone needed 1170–1200 s for the same score.

Opus xhigh results so far (tag `full`, t6_rrule only):

| arm | hidden tests | time | cost |
|---|---|---|---|
| A (Opus alone) | 38/38 | 1042 s | $2.61 |
| C2 (agy + Opus gates) | 1/38 (timeout) | 1200 s | supervisor $0.11 |
| C2 (agy + Opus gates) | 34/38 (timeout) | 1202 s | supervisor $0.19 |

One more A run reached 38/38 in 817 s for $2.57 but was cut off by the 5-hour limit (tag
`full_limit_hit`, not counted). For comparison, B2 alone scored 1/38 three times, and B1
alone scored 37–38/38 at close to 20 minutes.

Runs remaining (21):
- t6_rrule: A ×2, C1 ×3, C2 ×1.
- t1–t5: A, C1 and C2, 1 run each (15 runs).

After that: REPORT-3-efficiency.md and the README verdict.

Resume (completed runs are skipped):

```bash
rm lab/phase3/results/STOP_CLAUDE
python3 lab/phase3/runner/matrix.py --tag full --tasks t6_rrule --arms A,C1,C2 --runs 3
python3 lab/phase3/runner/matrix.py --tag full --tasks t1_semver,t2_ledger,t3_calc,t4_diff,t5_toml --arms A,C1,C2 --runs 1
```
