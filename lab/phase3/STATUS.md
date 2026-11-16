# Phase 3 status (2026-11-16 08:05)

Run tag `full`: 9 of 45 runs recorded.

**Stopped on a Claude usage limit (2026-11-16 07:44 local, CST).** It is not the 5-hour
limit: both Fable callers got `You've hit your Fable limit · resets Nov 18, 4pm (UTC)`. That
is a Fable-only limit, so arm A and the supervisor of C1 and C2 cannot run before
**2026-11-18 16:00 UTC**. Haiku and agy are not affected.

What happened in the full run (tag `full`):

- B2 (agy, needs no Claude) finished all 9 runs: t1 29/29 ×3; t2 22/23, 23/23, 22/23;
  t3 33/33 ×3; 83–326 s per run.
- `t1_semver A 1` reached 29/29 hidden tests and cost $1.92 before the limit cut off its
  final turn. `t1_semver C2 1` reached 29/29, but the supervisor fell back to automatic
  "APPROVED" after the limit, with $0.84 of supervisor cost up to then. Both records are kept
  under tag `full_limit_hit` and are not counted. They will be re-run.
- No B1 or C1 run of the full matrix has started: the Claude lane stops on any Claude limit,
  and I followed the instruction to stop rather than run Haiku-only jobs.
- The pilot (tag `pilot`, all five arms on t2_ledger) is complete. It was committed in b550012.

Usage note: before this the pilot plus about 6 minutes of the full run used up the Fable
allowance. Measured Fable cost so far: pilot A $2.20, pilot supervisors $1.61 + $0.92,
full-run A $1.92 + supervisor $0.84, plus a few probe calls (one of $2.11, made before MCP
tool schemas were excluded). The remaining full run needs about 15 A runs (~$2 each) and
30 supervised runs (~$0.6–1 of Fable each), roughly 6× what the allowance took today.
Options for the user:
(1) wait for the reset and resume, which will probably take several limit windows;
(2) shrink the matrix, for example 1 run per task per arm first (`--runs 1`);
(3) replace Fable with Opus as the strong model (README allows "Fable 或 Opus"). That would
    change the design, so all A and C runs would have to be redone with Opus. Not done
    without the user's decision.

Resume after the limit resets (completed runs are skipped automatically):

Resume after the limit resets (completed runs are skipped automatically):

```bash
rm lab/phase3/results/STOP_CLAUDE
python3 lab/phase3/runner/matrix.py --tag full
```

Remaining runs (task, arm, index):

- t1_semver A 1
- t1_semver B1 1
- t1_semver C1 1
- t1_semver C2 1
- t2_ledger A 1
- t2_ledger B1 1
- t2_ledger C1 1
- t2_ledger C2 1
- t3_calc A 1
- t3_calc B1 1
- t3_calc C1 1
- t3_calc C2 1
- t1_semver A 2
- t1_semver B1 2
- t1_semver C1 2
- t1_semver C2 2
- t2_ledger A 2
- t2_ledger B1 2
- t2_ledger C1 2
- t2_ledger C2 2
- t3_calc A 2
- t3_calc B1 2
- t3_calc C1 2
- t3_calc C2 2
- t1_semver A 3
- t1_semver B1 3
- t1_semver C1 3
- t1_semver C2 3
- t2_ledger A 3
- t2_ledger B1 3
- t2_ledger C1 3
- t2_ledger C2 3
- t3_calc A 3
- t3_calc B1 3
- t3_calc C1 3
- t3_calc C2 3
