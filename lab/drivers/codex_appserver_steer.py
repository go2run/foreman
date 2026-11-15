#!/usr/bin/env python3
"""Drive `codex app-server` over stdio and try to steer a running turn.

Usage: codex_appserver_steer.py MODE [STEER_AFTER_ITEMS]
  MODE = steer | interrupt | wrong_id | idle_steer | none
Prints a timeline (seconds since start) of what the supervisor saw and did.
"""
import json
import os
import subprocess
import sys
import threading
import time

MODE = sys.argv[1] if len(sys.argv) > 1 else "steer"
AFTER = int(sys.argv[2]) if len(sys.argv) > 2 else 2   # act after N finished commands
T0 = time.time()
CWD = os.path.expanduser("~/lab-work/e11")

proc = subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, text=True, bufsize=1, cwd=CWD)
_id = 0
pending = {}
lock = threading.Lock()


def t():
    return f"{time.time() - T0:6.2f}s"


def say(*a):
    print(t(), *a, flush=True)


def send(method, params=None, notify=False):
    global _id
    msg = {"method": method}
    if params is not None:
        msg["params"] = params
    if not notify:
        with lock:
            _id += 1
            msg["id"] = _id
            pending[_id] = method
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    return msg.get("id")


state = {"thread": None, "turn": None, "cmd_done": 0, "acted": False, "done": False,
         "init": False, "status": None}


def act():
    th, tu = state["thread"], state["turn"]
    if MODE == "steer":
        say(">>> SUPERVISOR turn/steer (expectedTurnId = active turn)")
        send("turn/steer", {"threadId": th, "expectedTurnId": tu,
                            "input": [{"type": "text", "text": "STEER: stop the steps and report now"}]})
    elif MODE == "wrong_id":
        say(">>> SUPERVISOR turn/steer with a WRONG expectedTurnId")
        send("turn/steer", {"threadId": th, "expectedTurnId": "not-the-turn",
                            "input": [{"type": "text", "text": "STEER: should be rejected"}]})
    elif MODE == "interrupt":
        say(">>> SUPERVISOR turn/interrupt")
        send("turn/interrupt", {"threadId": th, "turnId": tu})


def short(o, n=150):
    s = json.dumps(o, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"


def reader():
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            m = json.loads(line)
        except Exception:
            continue
        if "id" in m and ("result" in m or "error" in m) and "method" not in m:
            meth = pending.pop(m["id"], "?")
            if "error" in m:
                say(f"<-- {meth} ERROR {short(m['error'], 260)}")
            else:
                r = m["result"]
                if meth == "initialize":
                    state["init"] = True
                    say("<-- initialize ok")
                elif meth == "thread/start":
                    state["thread"] = r["thread"]["id"]
                    say("<-- thread/start ok thread", state["thread"][:8])
                elif meth == "turn/start":
                    state["turn"] = r["turn"]["id"]
                    say("<-- turn/start ok turn", state["turn"][:8])
                else:
                    say(f"<-- {meth} result {short(r)}")
            continue
        meth = m.get("method", "")
        p = m.get("params", {})
        if "id" in m:  # server -> client request (approval etc.)
            say(f"<-- SERVER REQUEST {meth} {short(p)}")
            continue
        if meth == "turn/started":
            state["turn"] = p["turn"]["id"]
            say("evt turn/started", state["turn"][:8])
        elif meth == "thread/status/changed":
            state["status"] = p.get("status")
            say("evt thread/status/changed", short(p.get("status")))
        elif meth in ("item/started", "item/completed"):
            it = p.get("item", {})
            ty = it.get("type")
            if ty == "commandExecution":
                extra = f"cmd={it.get('command')!r} status={it.get('status')} out={(it.get('aggregatedOutput') or '').strip()!r}"
            elif ty in ("agentMessage", "userMessage"):
                extra = short(it.get("text") or it.get("content"), 120)
            else:
                extra = ""
            say(f"evt {meth} {ty} {extra}")
            if meth == "item/completed" and ty == "commandExecution":
                state["cmd_done"] += 1
                if state["cmd_done"] == AFTER and not state["acted"]:
                    state["acted"] = True
                    time.sleep(1.0)   # act while the NEXT command is running
                    act()
        elif meth == "turn/completed":
            tu = p.get("turn", {})
            say("evt turn/completed status=", tu.get("status"), short(tu.get("error")) if tu.get("error") else "")
            state["done"] = True
        elif meth in ("turn/plan/updated", "thread/queue/changed", "error"):
            say(f"evt {meth} {short(p)}")
    state["done"] = True


threading.Thread(target=reader, daemon=True).start()
send("initialize", {"clientInfo": {"name": "lab-supervisor", "title": "lab", "version": "0.1"}})
while not state["init"]:
    time.sleep(0.05)
send("initialized", notify=True)
send("thread/start", {"cwd": CWD, "approvalPolicy": "never", "sandbox": "danger-full-access"})
while not state["thread"]:
    time.sleep(0.05)

if MODE == "idle_steer":
    say(">>> SUPERVISOR turn/steer while NO turn is running")
    send("turn/steer", {"threadId": state["thread"], "expectedTurnId": "none",
                        "input": [{"type": "text", "text": "STEER: nobody is working"}]})
    time.sleep(2)
else:
    say(">>> SUPERVISOR turn/start 'Run the steps.'")
    send("turn/start", {"threadId": state["thread"], "input": [{"type": "text", "text": "Run the steps."}]})
    deadline = time.time() + 70
    while not state["done"] and time.time() < deadline:
        time.sleep(0.1)
    if not state["done"]:
        say("!!! timeout waiting for turn/completed")
    time.sleep(0.5)

say("final thread status:", short(state["status"]))
proc.terminate()
