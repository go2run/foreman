"""Stage-gate supervisor daemon.

Watches GATE_DIR for req.N files written by gate.sh. For each one it makes a fresh,
small-context `claude -p --model fable` call carrying: the task text, the gate history so
far (requests and replies) and the new request. It writes the short decision to rep.N and
appends one JSON line per call (latency, cost, tokens) to the log.

usage: supervisor.py --gate-dir D --task-file T --log L [--model MODEL] [--effort LEVEL]  (defaults: env P3_STRONG_MODEL=opus, P3_STRONG_EFFORT=xhigh) [--timeout 180]
Stops when D/stop exists (after answering any pending request).
"""
import argparse
import json
import os
import subprocess
import time

SYSTEM = """You supervise a cheaper AI coding agent (the worker) through stage gates.
The worker stops before each stage (plan, investigate, implement, verify) and tells you what
it is about to do. You cannot see the code or run anything: judge only from the task text and
what the worker reports. Your job is to stop wrong or wasteful actions early and make sure
nothing in the specification is missed.

Reply with ONE of:
  APPROVED. <optional: at most 3 short, concrete tips>
  CHANGE: <what to do instead, concrete>
Rules for yourself:
- Point at specific requirements from the task that the plan misses or gets wrong
  (edge cases, exact formats, error positions, rounding rules, ordering...).
- Never let the worker edit or delete tests, weaken tests, or touch files outside its repo.
- At the verify stage, require that all public tests pass, and that the worker has also
  checked the specification's examples and edge cases beyond the public tests (small ad-hoc
  scripts are fine). If it reports failures, tell it what to fix.
- If the worker wants to give up or stop early, tell it to continue unless it is truly done.
- Keep the reply under 120 words. No preamble."""


EFFORT = None


def call_supervisor(model, task, history, request, workdir, timeout, no_cache=True):
    hist = "\n".join(
        f"--- gate {i}\nWORKER: {q}\nYOU: {a}" for i, (q, a) in enumerate(history, 1)
    ) or "(none yet)"
    prompt = (
        f"TASK GIVEN TO THE WORKER:\n<<<\n{task}\n>>>\n\n"
        f"GATE HISTORY:\n{hist}\n\n"
        f"NEW GATE REQUEST {len(history) + 1}:\nWORKER: {request}\n\nYour decision:"
    )
    cmd = [
        "claude", "-p", prompt, "--model", model, "--output-format", "json",
        "--tools", "", "--strict-mcp-config", "--no-session-persistence",
        "--settings", '{"disableAllHooks":true}', "--system-prompt", SYSTEM,
    ] + (["--effort", EFFORT] if EFFORT else [])
    t0 = time.time()
    try:
        env = dict(os.environ)
        if no_cache:
            # Each gate is a fresh call whose prompt differs from the previous one, and a fresh
            # `claude -p` never reuses a cached prefix across different prompts (measured: 0
            # cache-read tokens). Caching then only adds the 2x cache-write price, so turn it off.
            env["DISABLE_PROMPT_CACHING"] = "1"
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=workdir,
                           stdin=subprocess.DEVNULL, env=env)
        out = p.stdout
    except subprocess.TimeoutExpired:
        return None, {"error": "supervisor timeout", "latency_s": round(time.time() - t0, 2)}
    lat = round(time.time() - t0, 2)
    try:
        d = json.loads(out)
    except ValueError:
        return None, {"error": "bad json", "raw": (out + p.stderr)[-400:], "latency_s": lat}
    u = d.get("usage") or {}
    rec = {
        "latency_s": lat,
        "cost_usd": d.get("total_cost_usd"),
        "is_error": d.get("is_error"),
        "input_tokens": u.get("input_tokens"),
        "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
        "cache_read_input_tokens": u.get("cache_read_input_tokens"),
        "output_tokens": u.get("output_tokens"),
        "models": list((d.get("modelUsage") or {}).keys()),
    }
    text = (d.get("result") or "").strip()
    if d.get("is_error") or not text:
        rec["error"] = text[:300] or "empty result"
        return None, rec
    return text, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate-dir", required=True)
    ap.add_argument("--task-file", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--model", default=os.environ.get("P3_STRONG_MODEL", "opus"))
    ap.add_argument("--effort", default=os.environ.get("P3_STRONG_EFFORT", "xhigh"))
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--design", choices=["fresh-cached", "fresh-nocache"], default="fresh-nocache")
    a = ap.parse_args()
    global EFFORT
    EFFORT = a.effort
    no_cache = a.design == "fresh-nocache"
    task = open(a.task_file).read()
    os.makedirs(a.gate_dir, exist_ok=True)
    workdir = os.path.join(a.gate_dir, ".supwd")
    os.makedirs(workdir, exist_ok=True)
    history = []
    n = 1
    while True:
        req = os.path.join(a.gate_dir, f"req.{n}")
        if not os.path.exists(req):
            if os.path.exists(os.path.join(a.gate_dir, "stop")):
                return
            time.sleep(0.2)
            continue
        t_seen = time.time()
        request = open(req).read().strip()
        reply, rec = call_supervisor(a.model, task, history, request, workdir, a.timeout, no_cache)
        if reply is None:  # one retry, then fall back so the worker is never stuck
            reply, rec2 = call_supervisor(a.model, task, history, request, workdir, a.timeout, no_cache)
            rec = {"first_attempt": rec, **rec2}
            if reply is None:
                reply = "APPROVED. (supervisor unavailable; use your own judgment)"
                rec["fallback"] = True
        tmp = os.path.join(a.gate_dir, f"rep.{n}.tmp")
        with open(tmp, "w") as f:
            f.write(reply + "\n")
        os.replace(tmp, os.path.join(a.gate_dir, f"rep.{n}"))
        rec.update({"design": a.design, "gate": n, "request": request, "reply": reply,
                    "wait_s": round(time.time() - t_seen, 2), "ts": time.strftime("%H:%M:%S")})
        with open(a.log, "a") as f:
            f.write(json.dumps(rec) + "\n")
        history.append((request, reply))
        n += 1


if __name__ == "__main__":
    main()
