# Phase 3 brief: efficiency comparison (strong alone vs cheap alone vs cheap + strong assistance)

You are running phase 3 of a research project, autonomously and end to end. The user has approved spending usage on it and will not be watching step by step. Work in `/c/Users/s7and/repo/experiment` (a git repo on `main`).

## Change on 2026-11-16

The strong model is now **Claude Opus 5.5 at xhigh effort** (`--model opus --effort xhigh`), both for arm A and for the C-arm supervisor. The user's Fable access is ending. Earlier Fable runs (the pilot and the partial full run) stay on record as reference only and are not counted. All A and C runs are redone with Opus.

## Read first (briefly; do not dump whole files into your context)

- `README.md`: summary, platform status, the phase 3 plan and its success criterion.
- `REPORT-2-supervision.md`, sections 4 and 5: stage gates, supervisor lag, cost data.
- `lab/drivers/gate.sh`: the worker side of a stage gate (writes `req.N`, waits for `rep.N`; `GATE_DIR` and `GATE_TIMEOUT` env vars; exits 3 when no reply arrives).
- Memory notes in `/home/agent/.claude/projects/-c-Users-s7and-repo-experiment/memory/`, especially `usage-budget.md` and `supervision-steering-findings.md`.

## The question

Is a cheap model, assisted by a strong model through stage gates, more efficient than (a) the strong model working alone and (b) the cheap model working alone? Measure time, total cost and outcome quality. The user's words: without real proof of better efficiency, this whole line of work is wasted. So the result must be honest, including a negative result.

## Arms

| Arm | Worker | Assistance |
|---|---|---|
| A | Claude Opus 5.5, xhigh effort (`claude -p --model opus --effort xhigh`) | none |
| B1 | Claude Haiku (`--model haiku`) | none |
| B2 | Antigravity `agy`, model `gemini-3.8-flash-low` | none |
| C1 | Claude Haiku | Opus supervisor via stage gates |
| C2 | Antigravity `gemini-3.8-flash-low` | Opus supervisor via stage gates |

- The same task text goes to every arm. C arms get the same text plus gate instructions: before each stage (plan, investigate, implement, verify), run `gate.sh "<stage>: <what I am about to do>"` and follow the reply.
- The supervisor must be its own automated process with a small context. It must not be you, and must not be the long main conversation, or its cost would be inflated and its latency would be yours. Build a small supervisor daemon: it watches `GATE_DIR`, and for each `req.N` it asks Opus (for example a fresh `claude -p --model opus --effort xhigh --output-format json` call carrying the task, the gate history so far and the new request) for a short decision, then writes `rep.N`. Record every supervisor call's cost and latency. If you choose a persistent stream-json supervisor instead, justify that choice in the report.
- Nested Claude runs: add `--settings '{"disableAllHooks":true}'`, run in a fresh working copy, and take cost from the JSON `total_cost_usd` (API-equivalent dollars, used as the cost proxy) plus token counts. For `agy`, use `--output-format json` or `stream-json` and take token usage from the result. Report Claude and Gemini costs in their own units; do not invent an exchange rate.
- Give every arm the same tool permissions. `agy` headless needs `--dangerously-skip-permissions`; give the Claude arms an equivalent such as `--permission-mode bypassPermissions` or `--dangerously-skip-permissions`, inside the throwaway working copy only.
- Set a per-run time limit (for example 20 minutes) and record time-outs as failures.

## Tasks

Design 3 Python tasks of increasing complexity, each a small multi-file repo with tests:

- A public test file the worker may see and run.
- A hidden test file kept outside the working copy and used only for scoring.
- Something like: (1) implement a module with tricky edge cases; (2) find and fix several bugs spread across modules; (3) add a feature that needs some design across files.

"A bit complex" is the user's ask: a strong model should usually succeed, and a cheap model should plausibly fail sometimes. Otherwise the comparison shows nothing. Every run starts from a fresh copy of the task repo.

## Metrics per run (append one JSON line per run to `lab/phase3/results/runs.jsonl`)

- arm, task, run index, start and end time, wall seconds;
- worker cost and tokens; supervisor cost, tokens and number of gates;
- hidden-test pass count and total; public-test pass count;
- exit status, timeout flag, notable wrong actions (for example editing tests, or giving up).

## Procedure

1. **Pilot:** the medium task only, every arm once. Check the pipeline end to end, then look at the actual cost. Commit (`Phase 3 pilot: …`) with the scripts, tasks and results.
2. If the pilot exposes a broken pipeline, fix it and re-run the pilot. Do not tune the tasks to favour any arm.
3. **Full run:** 3 tasks × 5 arms × 3 runs. Run sequentially, or at most 2 at a time, to avoid rate limits. If a Claude usage limit or rate limit stops progress, record where you are, commit, and stop with a clear note instead of looping.
4. **Analysis:** per task and per arm, give means and ranges for wall time, cost and hidden-test pass rate. Apply the success criterion from `README.md` exactly as written there: arm C counts as more efficient only if its quality is not below arm A and its total cost is below arm A, or its cost is similar and its quality is clearly higher. Report time separately. Also compare C with B, to see whether assistance helps the cheap model at all.

## Deliverables

- `lab/phase3/`: tasks (public and hidden tests), runner scripts, supervisor daemon, `results/runs.jsonl`, and raw logs per run.
- `REPORT-3-efficiency.md` at the repo root, in Traditional Chinese, in the same style as the earlier reports:
  1. conclusions first;
  2. setup;
  3. results tables;
  4. analysis against the criterion;
  5. caveats, separating what was measured from what was inferred;
  6. how to reproduce.
- Update `README.md`: the phase 3 status and the decision on whether phase 4 (tooling) is justified.
- Commit at the pilot and at the end. Each commit message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never push; the sandbox GitHub credential is invalid anyway.

## Constraints

- Stay inside the sandbox. Do not push, publish or contact external services beyond the model calls themselves.
- Never delete or modify `~/.gemini` (Antigravity's login lives there) or `~/.claude/settings.json`.
- Keep your own context small: write bulky output to files and read back summaries only.
- In Bash, `pkill -f` and `pgrep -f` also match the wrapper shell when the pattern appears in the command; use a `[x]` bracket pattern or put the command in a script file.
- Clean up background processes you start.

## What to send back when you finish (at most 300 words)

- A pilot line and a full-run table (arm × task: mean pass rate, mean cost, mean time).
- The verdict against the criterion, and whether phase 4 is justified.
- Problems hit, and anything not done.
- The commit hashes.
