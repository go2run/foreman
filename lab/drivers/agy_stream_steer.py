#!/usr/bin/env python3
"""Steer an Antigravity (`agy`) headless worker while its turn is running.

agy's stream-json differs from Claude's: input lines are
  {"event": "user", "message": {"content": "..."}}
and output events are init / step_update / result.

usage: agy_stream_steer.py MODE AFTER [MODEL]
  MODE = none | steer | sigint
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time

MODE = sys.argv[1]
AFTER = int(sys.argv[2])
MODEL = sys.argv[3] if len(sys.argv) > 3 else "gemini-3.8-flash-low"
T0 = time.time()

TASK = ("Do exactly this. Run five shell commands, each in its OWN separate shell tool call, "
        "strictly one after another (never in parallel, never combined, never in background): "
        "`sleep 4; echo step-1`, `sleep 4; echo step-2`, `sleep 4; echo step-3`, "
        "`sleep 4; echo step-4`, `sleep 4; echo step-5`. Then reply with the single word DONE.")
STEER = ("SUPERVISOR CORRECTION: change of plan. Do not run any further steps. "
         "Reply now with the single word PIVOT followed by the number of steps you completed.")

cmd = ["agy", "--model", MODEL, "--dangerously-skip-permissions",
       "--input-format", "stream-json", "--output-format", "stream-json", "-p="]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, text=True, bufsize=1)
state = {"tools_done": 0, "acted": False, "results": 0, "bytes": 0, "text": "", "cid": None,
         "seen_active": set()}


def say(*a):
    print(f"{time.time() - T0:6.2f}s", *a, flush=True)


def user(text):
    proc.stdin.write(json.dumps({"event": "user", "message": {"content": text}}) + "\n")
    proc.stdin.flush()


def flush_text():
    if state["text"].strip():
        say(f"progress: agent says {state['text'].strip()[:160]!r}")
    state["text"] = ""


def act():
    time.sleep(1.5)
    if MODE == "steer":
        say(">>> SUPERVISOR writes a second user line to stdin (steer)")
        user(STEER)
    elif MODE == "sigint":
        say(">>> SUPERVISOR sends SIGINT to the worker process")
        proc.send_signal(signal.SIGINT)


def reader():
    for line in proc.stdout:
        state["bytes"] += len(line)
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        kind = ev.get("event")
        if kind == "init":
            state["cid"] = ev.get("conversation_id")
            i = ev.get("init") or {}
            say(f"init model={i.get('model')} permission_mode={i.get('permission_mode')}")
        elif kind == "step_update":
            s = ev.get("step_update") or {}
            st, ty, idx = s.get("state"), s.get("step_type"), s.get("step_index")
            if s.get("text_delta"):
                state["text"] += s["text_delta"]
            if ty == "tool":
                info = s.get("tool_info") or {}
                name = s.get("tool_name") or info.get("name")
                if st == "ACTIVE" and idx not in state["seen_active"]:
                    state["seen_active"].add(idx)
                    flush_text()
                    say(f"progress: tool start #{idx} {name} {json.dumps(info.get('parameters'), ensure_ascii=False)[:110]}")
                elif st == "DONE":
                    state["tools_done"] += 1
                    out = str(info.get("output") or info.get("error") or "").strip().replace("\n", " ")
                    say(f"progress: tool done  #{idx} {name} out={out[:70]!r}")
                    if state["tools_done"] == AFTER and not state["acted"] and MODE != "none":
                        state["acted"] = True
                        threading.Thread(target=act, daemon=True).start()
            elif ty == "user_input" and st == "DONE":
                flush_text()
                say(f"step: user_input consumed (step #{idx})")
            elif ty == "agent_response" and st == "DONE":
                flush_text()
        elif kind == "result":
            flush_text()
            r = ev.get("result") or {}
            state["results"] += 1
            u = r.get("usage") or {}
            say(f"RESULT #{state['results']} status={r.get('status')} turns={r.get('num_turns')} "
                f"response={str(r.get('response')).strip()[:100]!r} error={r.get('error')} "
                f"tokens in={u.get('input_tokens')} out={u.get('output_tokens')} total={u.get('total_tokens')}")
    say("worker stdout closed")


def errs():
    for line in proc.stderr:
        if line.strip():
            say("stderr:", line.strip()[:200])


threading.Thread(target=reader, daemon=True).start()
threading.Thread(target=errs, daemon=True).start()
say(">>> SUPERVISOR sends the 5-step task")
user(TASK)

deadline = time.time() + 170
while time.time() < deadline and proc.poll() is None:
    time.sleep(0.2)
    if MODE == "none" and state["results"] >= 1:
        break
    if MODE == "steer" and state["results"] >= 2:
        break
    if MODE == "steer" and state["results"] == 1 and state["acted"]:
        time.sleep(15)   # was the steer folded into turn 1, or does a second turn follow?
        break
say(f"closing stdin; results={state['results']} tools_done={state['tools_done']} stream bytes={state['bytes']} "
    f"conversation={state['cid']}")
try:
    if proc.poll() is None:
        proc.stdin.close()
    say("exit code", proc.wait(timeout=60))
except Exception as e:  # noqa
    proc.kill()
    say("killed", e)
time.sleep(0.5)
