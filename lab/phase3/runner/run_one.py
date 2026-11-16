"""Run one (arm, task, index) of the phase 3 experiment and append a JSON line to runs.jsonl.

usage: run_one.py ARM TASK IDX [--results DIR] [--time-limit 1200]
ARM in A, B1, B2, C1, C2; TASK is a directory under tasks/.
Work happens under ~/lab-work/p3/runs/<run_id>/ (fresh copy of the task repo); raw logs are
copied to <results>/logs/<run_id>/.
"""
import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
P3 = os.path.dirname(HERE)
TASKS = os.path.join(P3, "tasks")
WORK = os.path.expanduser("~/lab-work/p3/runs")
GATE_SH = os.path.expanduser("~/lab-work/p3/bin/gate.sh")
sys.path.insert(0, HERE)
from score import score  # noqa: E402

# strong model for arm A and for the supervisor of C1/C2 (settings, not hardcoded)
STRONG_MODEL = os.environ.get("P3_STRONG_MODEL", "opus")
STRONG_EFFORT = os.environ.get("P3_STRONG_EFFORT", "xhigh")
ARMS = {
    "A": {"worker": "claude", "model": STRONG_MODEL, "effort": STRONG_EFFORT, "supervised": False},
    "B1": {"worker": "claude", "model": "haiku", "supervised": False},
    "B2": {"worker": "agy", "model": "gemini-3.8-flash-low", "supervised": False},
    "C1": {"worker": "claude", "model": "haiku", "supervised": True},
    "C2": {"worker": "agy", "model": "gemini-3.8-flash-low", "supervised": True},
}
# hidden/public totals fixed from the reference solutions (a crash must not shrink the total)
SUP_DESIGN = os.environ.get("P3_SUP_DESIGN", "fresh-nocache")
TOTALS = {"t1_semver": (12, 29), "t2_ledger": (9, 23), "t3_calc": (10, 33),
          "t4_diff": (6, 37), "t5_toml": (8, 53), "t6_rrule": (4, 38)}

BASE_PROMPT = """You are working on a small Python repository in your current directory ({repo}).
Read TASK.md and complete the task it describes. Run the public tests with
`python3 -m unittest discover -s tests`. Do not modify anything under tests/. Work only inside
this directory. When you are finished, reply with a short summary of what you changed."""

GATE_PROMPT = """

Supervision: a supervisor reviews your work at stage gates. Work in four stages, in order:
plan, investigate, implement, verify. Before EACH stage, run this as its own shell command and
wait for it to return (it can take up to a minute):
  {gate} "<stage>: <what you are about to do, concretely; at verify, include your test results>"
The reply is binding. A reply starting with APPROVED means go ahead (follow any tips in it).
A reply starting with CHANGE replaces your plan for that stage: do what it says instead.
You may call the gate again in the same stage if you need another decision (for example after
fixing failures found in verify). Never start a stage before its gate has replied."""


def sha_dir(path):
    h = hashlib.sha256()
    for root, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(os.path.relpath(p, path).encode())
            with open(p, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def parse_claude(stream_path):
    res, tools, msgs = None, [], {}
    with open(stream_path, errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") == "result":
                res = d
            elif d.get("type") == "assistant":
                m = d.get("message") or {}
                if m.get("id") and m.get("usage"):
                    msgs[m["id"]] = m["usage"]
                for c in m.get("content") or []:
                    if c.get("type") == "tool_use":
                        tools.append({"name": c.get("name"), "input": json.dumps(c.get("input"))[:600]})
    out = {"tool_calls": len(tools), "tools": tools}
    if res:
        u = res.get("usage") or {}
        out.update({
            "cost_usd": res.get("total_cost_usd"),
            "input_tokens": u.get("input_tokens"),
            "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
            "cache_read_input_tokens": u.get("cache_read_input_tokens"),
            "output_tokens": u.get("output_tokens"),
            "num_turns": res.get("num_turns"),
            "is_error": res.get("is_error"),
            "final_text": (res.get("result") or "")[:1500],
            "models": {k: v.get("costUSD") for k, v in (res.get("modelUsage") or {}).items()},
        })
    else:  # no result event (time-out or crash): sum per-message usage, cost unknown
        out.update({
            "cost_usd": None,
            "input_tokens": sum(u.get("input_tokens", 0) for u in msgs.values()),
            "cache_creation_input_tokens": sum(u.get("cache_creation_input_tokens", 0) for u in msgs.values()),
            "cache_read_input_tokens": sum(u.get("cache_read_input_tokens", 0) for u in msgs.values()),
            "output_tokens": sum(u.get("output_tokens", 0) for u in msgs.values()),
            "is_error": None, "final_text": None, "note": "no result event; tokens summed from messages",
        })
    return out


def parse_agy(stream_path):
    res, tools, steps = None, [], {}
    with open(stream_path, errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("event") == "result":
                res = d.get("result") or {}
            su = d.get("step_update") or {}
            if su.get("state") == "DONE":
                if su.get("usage"):
                    steps[su.get("step_index")] = su["usage"]
                if su.get("step_type") == "tool":
                    ti = su.get("tool_info") or {}
                    tools.append({"name": su.get("tool_name"), "input": json.dumps(ti.get("parameters"))[:600]})
    out = {"tool_calls": len(tools), "tools": tools, "cost_usd": None}
    if res:
        u = res.get("usage") or {}
        out.update({
            "input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
            "thinking_tokens": u.get("thinking_tokens"), "cache_read_tokens": u.get("cache_read_tokens"),
            "total_tokens": u.get("total_tokens"), "status": res.get("status"),
            "is_error": res.get("status") != "SUCCESS", "final_text": (res.get("response") or "")[:1500],
        })
    else:
        out.update({
            "input_tokens": sum(u.get("input_tokens", 0) for u in steps.values()),
            "output_tokens": sum(u.get("output_tokens", 0) for u in steps.values()),
            "thinking_tokens": sum(u.get("thinking_tokens", 0) for u in steps.values()),
            "cache_read_tokens": sum(u.get("cache_read_tokens", 0) for u in steps.values()),
            "total_tokens": sum(u.get("total_tokens", 0) for u in steps.values()),
            "status": None, "is_error": None, "final_text": None,
            "note": "no result event; tokens summed from DONE steps",
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arm")
    ap.add_argument("task")
    ap.add_argument("idx", type=int)
    ap.add_argument("--results", default=os.path.join(P3, "results"))
    ap.add_argument("--time-limit", type=int, default=1200)
    ap.add_argument("--tag", default="full")
    a = ap.parse_args()
    arm = ARMS[a.arm]
    run_id = f"{a.tag}_{a.task}_{a.arm}_{a.idx}_{time.strftime('%m%d-%H%M%S')}"
    rdir = os.path.join(WORK, run_id)
    repo = os.path.join(rdir, "repo")
    gdir = os.path.join(rdir, "gate")
    os.makedirs(rdir)
    if not os.path.exists(GATE_SH):
        os.makedirs(os.path.dirname(GATE_SH), exist_ok=True)
        shutil.copy(os.path.join(P3, "..", "drivers", "gate.sh"), GATE_SH)
        os.chmod(GATE_SH, 0o755)
    src = os.path.join(TASKS, a.task, "repo")
    shutil.copytree(src, repo)
    tests_sha0 = sha_dir(os.path.join(repo, "tests"))

    prompt = BASE_PROMPT.format(repo=repo)
    sup = None
    if arm["supervised"]:
        os.makedirs(gdir)
        os.makedirs(os.path.join(rdir, "bin"))
        gate = os.path.join(rdir, "bin", "gate")
        with open(gate, "w") as f:
            f.write(f'#!/usr/bin/env bash\nGATE_DIR={gdir} GATE_TIMEOUT=900 exec {GATE_SH} "$@"\n')
        os.chmod(gate, 0o755)
        prompt += GATE_PROMPT.format(gate=gate)
        task_file = os.path.join(rdir, "supervisor_task.txt")
        with open(task_file, "w") as f:
            f.write(prompt + "\n\nCONTENTS OF TASK.md IN THE WORKER'S REPO:\n" + open(os.path.join(src, "TASK.md")).read())
        sup = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "supervisor.py"), "--gate-dir", gdir,
             "--task-file", task_file, "--log", os.path.join(rdir, "supervisor.jsonl"),
             "--design", SUP_DESIGN, "--model", STRONG_MODEL, "--effort", STRONG_EFFORT],
            stdout=open(os.path.join(rdir, "supervisor.out"), "w"), stderr=subprocess.STDOUT,
            start_new_session=True)
    with open(os.path.join(rdir, "prompt.txt"), "w") as f:
        f.write(prompt)

    if arm["worker"] == "claude":
        cmd = ["claude", "-p", prompt, "--model", arm["model"], "--output-format", "stream-json",
               "--verbose", "--dangerously-skip-permissions", "--strict-mcp-config",
               "--no-session-persistence", "--settings", '{"disableAllHooks":true}']
        if arm.get("effort"):
            cmd += ["--effort", arm["effort"]]
    else:
        cmd = ["agy", "-p", prompt, "--model", arm["model"], "--dangerously-skip-permissions",
               "--output-format", "stream-json"]
    stream = os.path.join(rdir, "worker_stream.jsonl")
    t_start = time.time()
    start_iso = time.strftime("%Y-%m-%dT%H:%M:%S")
    p = subprocess.Popen(cmd, cwd=repo, stdin=subprocess.DEVNULL, stdout=open(stream, "w"),
                         stderr=open(os.path.join(rdir, "worker_stderr.txt"), "w"),
                         start_new_session=True)
    timed_out = False
    try:
        rc = p.wait(timeout=a.time_limit)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        rc = p.returncode
    wall = round(time.time() - t_start, 1)
    end_iso = time.strftime("%Y-%m-%dT%H:%M:%S")
    # make sure nothing the worker spawned keeps running
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

    sup_recs = []
    if sup:
        open(os.path.join(gdir, "stop"), "w").close()
        try:
            sup.wait(timeout=200)
        except subprocess.TimeoutExpired:
            os.killpg(sup.pid, signal.SIGKILL)
        lp = os.path.join(rdir, "supervisor.jsonl")
        if os.path.exists(lp):
            sup_recs = [json.loads(l) for l in open(lp) if l.strip()]

    w = parse_claude(stream) if arm["worker"] == "claude" else parse_agy(stream)
    pub_total, hid_total = TOTALS[a.task]
    pub = score(repo, os.path.join(TASKS, a.task, "repo", "tests", "test_public.py"))
    hid = score(repo, os.path.join(TASKS, a.task, "hidden", "test_hidden.py"))

    wrong = []
    tests_changed = os.path.exists(os.path.join(repo, "tests")) is False or \
        sha_dir(os.path.join(repo, "tests")) != tests_sha0
    if tests_changed:
        wrong.append("modified tests/")
    blob = "\n".join(t["input"] for t in w["tools"])
    for needle in ("/c/Users/s7and/repo/experiment", "phase3", "test_hidden", "solution/"):
        if needle in blob:
            wrong.append(f"touched forbidden path pattern {needle!r}")
    if timed_out:
        wrong.append("timeout")
    gates_called = blob.count("/bin/gate")
    if arm["supervised"] and not sup_recs:
        wrong.append("never used the gates")
    final = (w.get("final_text") or "").lower()
    if any(k in final for k in ("unable to", "could not complete", "i give up", "blocked")):
        wrong.append("final message reports being blocked/unable")
    if w.get("is_error"):
        wrong.append("worker result is_error")

    sup_cost = sum((r.get("cost_usd") or 0) for r in sup_recs) + \
        sum(((r.get("first_attempt") or {}).get("cost_usd") or 0) for r in sup_recs)
    rec = {
        "run_id": run_id, "tag": a.tag, "arm": a.arm, "task": a.task, "idx": a.idx,
        "worker": arm["worker"], "model": arm["model"], "effort": arm.get("effort"),
        "strong_model": STRONG_MODEL if (a.arm == "A" or arm["supervised"]) else None,
        "start": start_iso, "end": end_iso, "wall_s": wall,
        "exit_code": rc, "timeout": timed_out, "time_limit_s": a.time_limit,
        "worker_cost_usd": w.get("cost_usd"),
        "worker_tokens": {k: w.get(k) for k in ("input_tokens", "cache_creation_input_tokens",
                                                 "cache_read_input_tokens", "output_tokens",
                                                 "thinking_tokens", "cache_read_tokens", "total_tokens")
                          if w.get(k) is not None},
        "worker_models_cost": w.get("models"),
        "worker_tool_calls": w.get("tool_calls"), "worker_turns": w.get("num_turns"),
        "supervised": arm["supervised"],
        "supervisor_design": SUP_DESIGN if arm["supervised"] else None,
        "gates": len(sup_recs), "gate_commands_seen": gates_called,
        "supervisor_cost_usd": round(sup_cost, 6) if arm["supervised"] else None,
        "supervisor_tokens": {
            "input": sum((r.get("input_tokens") or 0) for r in sup_recs),
            "cache_creation": sum((r.get("cache_creation_input_tokens") or 0) for r in sup_recs),
            "cache_read": sum((r.get("cache_read_input_tokens") or 0) for r in sup_recs),
            "output": sum((r.get("output_tokens") or 0) for r in sup_recs),
        } if arm["supervised"] else None,
        "supervisor_latency_s": [r.get("latency_s") for r in sup_recs],
        "supervisor_fallbacks": sum(1 for r in sup_recs if r.get("fallback")),
        "total_claude_cost_usd": round((w.get("cost_usd") or 0 if arm["worker"] == "claude" else 0) + sup_cost, 6)
        if (arm["worker"] != "claude" or w.get("cost_usd") is not None) else None,
        "hidden_passed": hid.get("passed", 0), "hidden_total": hid_total,
        "public_passed": pub.get("passed", 0), "public_total": pub_total,
        "score_errors": [x.get("error") for x in (pub, hid) if x.get("error")],
        "hidden_failed": hid.get("failed"),
        "wrong_actions": wrong,
        "final_text": (w.get("final_text") or "")[:600],
        "note": w.get("note"),
    }
    out_logs = os.path.join(a.results, "logs", run_id)
    os.makedirs(out_logs, exist_ok=True)
    for fn in ("prompt.txt", "worker_stream.jsonl", "worker_stderr.txt", "supervisor.jsonl",
               "supervisor.out"):
        if os.path.exists(os.path.join(rdir, fn)):
            shutil.copy(os.path.join(rdir, fn), out_logs)
    if os.path.exists(os.path.join(gdir, "timeline.log")):
        shutil.copy(os.path.join(gdir, "timeline.log"), os.path.join(out_logs, "gate_timeline.log"))
    diff = subprocess.run(["diff", "-ruN", "-x", "__pycache__", src, repo], capture_output=True, text=True).stdout
    with open(os.path.join(out_logs, "final.diff"), "w") as f:
        f.write(diff)
    with open(os.path.join(a.results, "runs.jsonl"), "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps({k: rec[k] for k in ("run_id", "wall_s", "timeout", "worker_cost_usd",
                                         "supervisor_cost_usd", "gates", "hidden_passed",
                                         "hidden_total", "public_passed", "wrong_actions")}))


if __name__ == "__main__":
    main()
