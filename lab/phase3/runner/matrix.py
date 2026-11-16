"""Run a list of jobs in two lanes: Claude-worker arms (A, B1, C1) and agy-worker arms (B2, C2).

usage: matrix.py --tag TAG --tasks t1_semver,t2_ledger,t3_calc --arms A,B1,B2,C1,C2 --runs 3
Order inside each lane: run index, then task, then arm. At most 2 workers run at once.

Claude usage limit handling: if a run shows a Claude limit message (worker or supervisor),
its record is re-tagged '<tag>_limit_hit' (so a resume redoes it), results/STOP_CLAUDE is
written, the Claude lane stops, the agy lane keeps running B2 only (it needs no Claude), and
when both lanes end lab/phase3/STATUS.md is written and lab/phase3 is committed.
Already-recorded (tag, task, arm, idx) combinations are skipped, so re-running resumes.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
P3 = os.path.dirname(HERE)
RES = os.path.join(P3, "results")
RUNS = os.path.join(RES, "runs.jsonl")
LIMIT_WORDS = ("hit your", "usage limit", "5-hour limit", "weekly limit", "rate limit", "rate_limit",
               "limit reached", "limit · resets", "overloaded_error", "resource_exhausted")
LOCK = threading.Lock()
CLAUDE_ARMS = ("A", "B1", "C1", "C2")  # C2's supervisor is Claude


def records():
    if not os.path.exists(RUNS):
        return []
    return [json.loads(l) for l in open(RUNS) if l.strip()]


def done_set(tag):
    return {(d["task"], d["arm"], d["idx"]) for d in records() if d.get("tag") == tag}


def limit_hit(rec, run_dir_logs):
    texts = [rec.get("final_text") or ""]
    for fn in ("supervisor.jsonl", "worker_stderr.txt"):
        p = os.path.join(run_dir_logs, fn)
        if os.path.exists(p):
            texts.append(open(p, errors="replace").read()[-20000:])
    blob = "\n".join(texts).lower()
    suspicious = ("worker result is_error" in rec.get("wrong_actions", []) or rec.get("supervisor_fallbacks")
                  or rec.get("worker_cost_usd") is None and rec.get("worker") == "claude")
    return bool(suspicious) and any(w in blob for w in LIMIT_WORDS)


def retag(run_id, new_tag):
    with LOCK:
        rows = records()
        with open(RUNS + ".tmp", "w") as f:
            for d in rows:
                if d["run_id"] == run_id:
                    d["tag"] = new_tag
                f.write(json.dumps(d) + "\n")
        os.replace(RUNS + ".tmp", RUNS)


def lane(name, jobs, tag, log, allow=()):
    for task, arm, idx in jobs:
        stop_claude = os.path.exists(os.path.join(RES, "STOP_CLAUDE"))
        if stop_claude and arm in CLAUDE_ARMS and arm not in allow:
            continue  # safeguard stays for every arm not explicitly allowed (Haiku-only runs use --allow-stop B1)
        if arm in allow and os.path.exists(os.path.join(RES, "STOP_HAIKU")):
            continue
        if (task, arm, idx) in done_set(tag):
            continue
        p = subprocess.run([sys.executable, os.path.join(HERE, "run_one.py"), arm, task, str(idx),
                            "--tag", tag], capture_output=True, text=True)
        with open(log, "a") as f:
            f.write(f"[{name}] {time.strftime('%H:%M:%S')} {task} {arm} {idx} rc={p.returncode} "
                    f"{p.stdout.strip()[-600:]} {p.stderr.strip()[-600:]}\n")
        last = None
        for d in records():
            if d.get("tag") == tag and (d["task"], d["arm"], d["idx"]) == (task, arm, idx):
                last = d
        if last is None:
            continue
        if arm in CLAUDE_ARMS and limit_hit(last, os.path.join(RES, "logs", last["run_id"])):
            retag(last["run_id"], tag + "_limit_hit")
            with open(os.path.join(RES, "STOP_HAIKU" if arm in allow else "STOP_CLAUDE"), "w") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Claude usage limit seen in {last['run_id']}\n")
            with open(log, "a") as f:
                f.write(f"[{name}] CLAUDE LIMIT HIT in {last['run_id']}; record re-tagged, Claude jobs stopped\n")


def write_status(tag, all_jobs):
    done = done_set(tag) & set(all_jobs)
    todo = [j for j in all_jobs if j not in done]
    stopped = os.path.exists(os.path.join(RES, "STOP_CLAUDE"))
    lines = [f"# Phase 3 status ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Run tag `{tag}`: {len(done)} of {len(all_jobs)} runs recorded.", ""]
    if stopped:
        lines += ["**Stopped on a Claude usage limit:** " + open(os.path.join(RES, "STOP_CLAUDE")).read().strip(), "",
                  "Resume after the limit resets (completed runs are skipped automatically):", "",
                  "```bash", "rm lab/phase3/results/STOP_CLAUDE",
                  f"python3 lab/phase3/runner/matrix.py --tag {tag}", "```", ""]
    if todo:
        lines += ["Remaining runs (task, arm, index):", ""] + [f"- {t} {a} {i}" for t, a, i in todo]
    else:
        lines += ["All runs recorded."]
    with open(os.path.join(P3, "STATUS.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    return stopped, len(done), len(all_jobs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--tasks", default="t1_semver,t2_ledger,t3_calc,t4_diff,t5_toml,t6_rrule")
    ap.add_argument("--arms", default="A,B1,B2,C1,C2")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--allow-stop", default="", help="arms allowed to run despite STOP_CLAUDE (e.g. B1)")
    ap.add_argument("--write-status", action="store_true")
    ap.add_argument("--commit", action="store_true", help="git-commit lab/phase3 when stopping on a limit")
    a = ap.parse_args()
    allow = tuple(x for x in a.allow_stop.split(",") if x)
    tasks, arms = a.tasks.split(","), a.arms.split(",")
    jobs = [(t, ar, i) for i in range(1, a.runs + 1) for t in tasks for ar in arms]
    log = os.path.join(RES, f"matrix_{a.tag}.log")
    th = [threading.Thread(target=lane, args=("claude", [j for j in jobs if j[1] in ("A", "B1", "C1")], a.tag, log, allow)),
          threading.Thread(target=lane, args=("agy", [j for j in jobs if j[1] in ("B2", "C2")], a.tag, log, allow))]
    for t in th:
        t.start()
    for t in th:
        t.join()
    stopped, n, total = write_status(a.tag, jobs) if a.write_status else (False, len(done_set(a.tag) & set(jobs)), len(jobs))
    with open(log, "a") as f:
        f.write(f"MATRIX DONE {n}/{total} stopped_on_limit={stopped}\n")
    if stopped and a.commit:
        repo = os.path.dirname(os.path.dirname(P3))
        subprocess.run(["git", "add", "lab/phase3"], cwd=repo)
        subprocess.run(["git", "commit", "-q", "-m",
                        f"Phase 3: partial full run ({n}/{total}), stopped on Claude usage limit\n\n"
                        "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"], cwd=repo)


if __name__ == "__main__":
    main()
