#!/usr/bin/env python3
"""Minimal ACP client acting as supervisor: watch progress, steer mid-turn.

usage: acp_steer.py MODE AFTER -- <acp agent command...>
  MODE = init      only initialize, print capabilities
         none      run the 5-step task, no intervention
         steer     send `_session/steering` after AFTER finished tool calls
         cancel    send `session/cancel`, then a corrective `session/prompt`
         prompt2   send a second `session/prompt` while the first is running
Env: ACP_MODEL (optional) -> session/set_model after session/new
"""
import json
import os
import subprocess
import sys
import threading
import time

MODE = sys.argv[1]
AFTER = int(sys.argv[2])
cmd = sys.argv[sys.argv.index("--") + 1:]
T0 = time.time()
CWD = os.getcwd()

TASK = ("Do exactly this. Run five shell commands, each in its OWN separate shell tool call, "
        "strictly one after another (never in parallel, never combined, never in background): "
        "`sleep 4; echo step-1`, `sleep 4; echo step-2`, `sleep 4; echo step-3`, "
        "`sleep 4; echo step-4`, `sleep 4; echo step-5`. Then reply with the single word DONE.")
STEER = ("STEER: SUPERVISOR CORRECTION: change of plan. Do not run any further steps. "
         "Reply now with the single word PIVOT followed by the number of steps you completed.")

proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, text=True, bufsize=1, cwd=CWD)
lock = threading.Lock()
nid = [0]
waiters = {}
state = {"done_tools": 0, "acted": False, "sid": None, "bytes": 0, "text": ""}


def say(*a):
    print(f"{time.time() - T0:6.2f}s", *a, flush=True)


def short(o, n=200):
    s = o if isinstance(o, str) else json.dumps(o, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"


def request(method, params, wait=True, timeout=180):
    with lock:
        nid[0] += 1
        i = nid[0]
        ev = threading.Event()
        waiters[i] = {"ev": ev, "method": method, "resp": None}
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n")
        proc.stdin.flush()
    if not wait:
        return i
    ev.wait(timeout)
    return waiters[i]["resp"]


def notify(method, params):
    with lock:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, "params": params}) + "\n")
        proc.stdin.flush()


def reply(i, result):
    with lock:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "result": result}) + "\n")
        proc.stdin.flush()


def flush_text():
    if state["text"].strip():
        say(f"progress: agent says {state['text'].strip()[:160]!r}")
    state["text"] = ""


def act():
    time.sleep(1.5)
    sid = state["sid"]
    if MODE == "steer":
        say(">>> SUPERVISOR _session/steering")
        r = request("_session/steering", {"sessionId": sid, "prompt": [{"type": "text", "text": STEER}]}, timeout=60)
        say(f"<-- _session/steering -> {short(r)}")
    elif MODE == "cancel":
        say(">>> SUPERVISOR session/cancel")
        notify("session/cancel", {"sessionId": sid})
    elif MODE == "prompt2":
        say(">>> SUPERVISOR second session/prompt while the first is running")
        r = request("session/prompt", {"sessionId": sid, "prompt": [{"type": "text", "text": STEER}]}, timeout=120)
        say(f"<-- second session/prompt -> {short(r)}")


def reader():
    for line in proc.stdout:
        state["bytes"] += len(line)
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if "method" not in m and "id" in m:
            w = waiters.get(m["id"])
            if w:
                w["resp"] = m.get("result") if "result" in m else {"ERROR": m.get("error")}
                w["ev"].set()
            continue
        meth = m.get("method")
        p = m.get("params") or {}
        if meth == "session/update":
            u = p.get("update") or {}
            kind = u.get("sessionUpdate")
            if kind == "agent_message_chunk":
                state["text"] += (u.get("content") or {}).get("text", "")
                continue
            if kind in ("agent_thought_chunk", "available_commands_update", "usage_update",
                        "current_mode_update", "config_option_update", "session_info_update"):
                continue
            flush_text()
            if kind == "tool_call":
                say(f"progress: tool_call {u.get('title')!r} kind={u.get('kind')} status={u.get('status')}")
            elif kind == "tool_call_update":
                st = u.get("status")
                if st in ("completed", "failed"):
                    state["done_tools"] += 1
                    say(f"progress: tool finished #{state['done_tools']} status={st}")
                    if state["done_tools"] == AFTER and not state["acted"] and MODE in ("steer", "cancel", "prompt2"):
                        state["acted"] = True
                        state["act_thread"] = threading.Thread(target=act, daemon=True)
                        state["act_thread"].start()
            elif kind == "plan":
                say(f"progress: plan {short(u.get('entries'), 160)}")
            elif kind == "user_message_chunk":
                say(f"progress: user message echoed {short((u.get('content') or {}).get('text', ''), 80)!r}")
            else:
                say(f"update {kind} {short(u, 120)}")
        elif meth == "session/request_permission":
            opts = p.get("options") or []
            pick = next((o for o in opts if "allow" in (o.get("kind") or "")), opts[0] if opts else None)
            say(f"permission asked: {short((p.get('toolCall') or {}).get('title'), 80)} -> auto {pick and pick.get('kind')}")
            reply(m["id"], {"outcome": {"outcome": "selected", "optionId": pick["optionId"]}} if pick
                  else {"outcome": {"outcome": "cancelled"}})
        elif "id" in m:
            with lock:
                proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": m["id"],
                                             "error": {"code": -32601, "message": "not supported by lab client"}}) + "\n")
                proc.stdin.flush()
    say("agent stdout closed")


threading.Thread(target=reader, daemon=True).start()
init = request("initialize", {"protocolVersion": 1, "clientInfo": {"name": "lab-supervisor", "version": "0.1"},
                              "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False},
                                                     "terminal": False}}, timeout=60)
if not init or "ERROR" in init:
    say("initialize failed:", short(init, 400))
    proc.kill()
    sys.exit(1)
say("initialize ok: agent=", short(init.get("agentInfo")), "protocol=", init.get("protocolVersion"))
say("  _meta.steering =", short((init.get("_meta") or {}).get("steering")),
    "| other _meta keys:", [k for k in (init.get("_meta") or {}) if k != "steering"])
caps = init.get("agentCapabilities") or {}
say("  agentCapabilities keys:", sorted(caps.keys()), "| authMethods:", [a.get("id") for a in init.get("authMethods") or []])
if MODE == "init":
    proc.kill()
    sys.exit(0)

new = request("session/new", {"cwd": CWD, "mcpServers": []}, timeout=90)
if not new or "ERROR" in new:
    say("session/new failed:", short(new, 400))
    proc.kill()
    sys.exit(1)
state["sid"] = new["sessionId"]
models = new.get("models") or {}
ids = [m.get("modelId") for m in (models.get("availableModels") or [])]
say("session/new ok", state["sid"][:13], "current model:", models.get("currentModelId"), "| available:", short(ids, 200))
want = os.environ.get("ACP_MODEL")
if want:
    match = next((i for i in ids if want in str(i).lower()), None)
    opt = next((o for o in (new.get("configOptions") or []) if o.get("id") == "model"), None)
    if match is None and opt is not None:
        r = request("session/set_config_option", {"sessionId": state["sid"], "configId": "model", "value": want}, timeout=30)
        now = None
        if r and "ERROR" not in r:
            now = next((o.get("currentValue") for o in (r.get("configOptions") or []) if o.get("id") == "model"), None)
        say(f"model was {opt.get('currentValue')!r}; session/set_config_option model={want} -> now {now!r}")
        if now != want:
            say("could not confirm the cheap model; refusing to run", short(r))
            proc.kill()
            sys.exit(1)
    elif match is None:
        say(f"no available model matches {want!r}; refusing to run on another model")
        proc.kill()
        sys.exit(1)
    if match != models.get("currentModelId"):
        r = request("session/set_model", {"sessionId": state["sid"], "modelId": match}, timeout=30)
        say(f"session/set_model {match} ->", short(r))
        if r is None or "ERROR" in r:
            proc.kill()
            sys.exit(1)

say(">>> SUPERVISOR session/prompt (5-step task)")
t1 = time.time()
r = request("session/prompt", {"sessionId": state["sid"], "prompt": [{"type": "text", "text": TASK}]}, timeout=170)
flush_text()
say(f"<-- session/prompt #1 returned after {time.time() - t1:.1f}s -> {short(r)}")
if MODE == "cancel":
    say(">>> SUPERVISOR corrective session/prompt in the same session")
    t2 = time.time()
    r = request("session/prompt", {"sessionId": state["sid"], "prompt": [{"type": "text", "text": STEER}]}, timeout=120)
    flush_text()
    say(f"<-- corrective prompt returned after {time.time() - t2:.1f}s -> {short(r)}")
if state.get("act_thread") is not None:
    state["act_thread"].join(timeout=90)   # wait for the steer / second prompt to be answered
time.sleep(6 if MODE in ("steer", "prompt2") else 1)
flush_text()
say(f"finished; tool calls completed={state['done_tools']}; stream bytes={state['bytes']}")
proc.kill()
