#!/usr/bin/env python3
"""Steer a stream-json worker (claude -p / agy -p) while its turn is running.

The supervisor sends a 5-step task, watches tool calls as progress, and after
AFTER finished tool calls writes a second user message to the worker's stdin.
The timeline shows whether that message lands inside the running turn or only
after it.

usage: stream_steer.py AFTER MODE -- <worker command...>
  MODE = steer | none | interrupt
"""
import json
import subprocess
import sys
import threading
import time

AFTER = int(sys.argv[1])
MODE = sys.argv[2]
cmd = sys.argv[sys.argv.index("--") + 1:]
T0 = time.time()

TASK = ("Do exactly this. Run five shell commands, each in its OWN separate Bash tool call, "
        "strictly one after another (never in parallel, never combined, never in background): "
        "`sleep 4; echo step-1`, `sleep 4; echo step-2`, `sleep 4; echo step-3`, "
        "`sleep 4; echo step-4`, `sleep 4; echo step-5`. Then reply with the single word DONE.")
STEER = ("SUPERVISOR CORRECTION: change of plan. Do not run any further steps. "
         "Reply now with the single word PIVOT followed by the number of steps you completed.")

proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, text=True, bufsize=1)


def say(*a):
    print(f"{time.time() - T0:6.2f}s", *a, flush=True)


def send(obj):
    proc.stdin.write(json.dumps(obj) + "\n")
    proc.stdin.flush()


def user(text):
    send({"type": "user", "message": {"role": "user", "content": text}})


state = {"tool_results": 0, "acted": False, "results": 0, "raw_bytes": 0}


def act():
    time.sleep(1.5)  # land while the next command is running
    if MODE == "steer":
        say(">>> SUPERVISOR writes a second user message to stdin (steer)")
        user(STEER)
    elif MODE == "interrupt":
        say(">>> SUPERVISOR sends control_request interrupt")
        send({"type": "control_request", "request_id": "int-1", "request": {"subtype": "interrupt"}})
        time.sleep(0.5)
        say(">>> SUPERVISOR sends the correction as the next user message")
        user(STEER)


def reader():
    for line in proc.stdout:
        state["raw_bytes"] += len(line)
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        ty = ev.get("type")
        if ty == "assistant":
            for b in ev.get("message", {}).get("content", []):
                if b.get("type") == "tool_use":
                    say(f"progress: tool_use {b.get('name')} {json.dumps(b.get('input'), ensure_ascii=False)[:110]}")
                elif b.get("type") == "text" and b.get("text", "").strip():
                    say(f"progress: text {b['text'].strip()[:140]!r}")
        elif ty == "user":
            c = ev.get("message", {}).get("content")
            if isinstance(c, list):
                for b in c:
                    if b.get("type") == "tool_result":
                        state["tool_results"] += 1
                        out = b.get("content")
                        if isinstance(out, list):
                            out = " ".join(x.get("text", "") for x in out if isinstance(x, dict))
                        say(f"progress: tool_result #{state['tool_results']} {str(out).strip()[:90]!r}")
                        if state["tool_results"] == AFTER and not state["acted"] and MODE != "none":
                            state["acted"] = True
                            threading.Thread(target=act, daemon=True).start()
                    elif b.get("type") == "text":
                        say(f"echo of user message: {b.get('text', '')[:70]!r}")
            elif isinstance(c, str):
                say(f"echo of user message: {c[:70]!r}")
        elif ty == "control_response":
            say(f"control_response {json.dumps(ev)[:160]}")
        elif ty == "result":
            state["results"] += 1
            say(f"RESULT #{state['results']} subtype={ev.get('subtype')} turns={ev.get('num_turns')} "
                f"cost=${ev.get('total_cost_usd')} text={str(ev.get('result'))[:120]!r}")
            u = ev.get("usage") or {}
            say(f"   usage in={u.get('input_tokens')} cache_read={u.get('cache_read_input_tokens')} "
                f"cache_write={u.get('cache_creation_input_tokens')} out={u.get('output_tokens')}")
    say("worker stdout closed")


th = threading.Thread(target=reader, daemon=True)
th.start()
say(">>> SUPERVISOR sends the 5-step task")
user(TASK)

want = 1 if MODE == "none" else 2
deadline = time.time() + 150
while time.time() < deadline and state["results"] < want and proc.poll() is None:
    time.sleep(0.2)
    # if the steer was folded into turn 1 there will never be a second result
    if state["results"] == 1 and MODE != "none":
        time.sleep(12)
        break
say(f"closing stdin; results seen={state['results']}; tool_results={state['tool_results']}; "
    f"stream bytes={state['raw_bytes']}")
try:
    proc.stdin.close()
    say("exit code", proc.wait(timeout=30))
except Exception as e:  # noqa
    proc.kill()
    say("killed", e)
th.join(timeout=3)
