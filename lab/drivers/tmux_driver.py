#!/usr/bin/env python3
"""Drive an interactive-only agent through tmux: send keys, read the screen, classify its state.

This is the technique tmux-based orchestrators use. The classifier below is specific to the
mock agent's screen; a real orchestrator needs one of these per agent CLI.

usage: tmux_driver.py <scenario-name> <task text> [--answer y|n|none] [--deadline 20] [--stall 4]
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

MOCK = str(Path(__file__).resolve().parent.parent / "fixtures" / "mock_agent.py")


def tmux(*args: str) -> str:
    return subprocess.run(["tmux", "-L", "mock", "-f", "/dev/null", *args],
                          capture_output=True, text=True).stdout


def classify(screen: str) -> str:
    rows = [r for r in screen.splitlines() if r.strip()]
    tail = "\n".join(rows[-7:])
    last = rows[-1] if rows else ""
    if "Enter 1 or 2:" in last:
        return "TRUST_DIALOG"
    if "Allow? (y/n):" in last:
        return "PERMISSION_DIALOG"
    if re.search(r"Working… \(\d+s", last):
        return "WORKING"
    if last.strip() == "❯":
        return "READY"
    return "UNKNOWN" if tail else "EMPTY"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("task")
    ap.add_argument("--answer", default="y")
    ap.add_argument("--deadline", type=float, default=20)
    ap.add_argument("--stall", type=float, default=4)
    a = ap.parse_args()

    session = f"s_{a.scenario}"
    tmux("kill-session", "-t", session)
    tmux("new-session", "-d", "-s", session, "-x", "100", "-y", "30", f"exec python3 {MOCK}")
    tmux("set-option", "-t", session, "remain-on-exit", "on")

    start = time.time()
    sent = False
    seen = []
    last_screen, last_change = None, time.time()
    outcome, detail = "TIMEOUT", {}
    while time.time() - start < a.deadline:
        time.sleep(0.25)
        info = tmux("display-message", "-p", "-t", session,
                    "#{pane_dead}|#{pane_dead_status}|#{pane_dead_signal}").strip().split("|")
        screen = tmux("capture-pane", "-p", "-t", session)
        if screen != last_screen:
            last_screen, last_change = screen, time.time()
        if info and info[0] == "1":
            outcome = "DEAD"
            detail = {"exit_status": info[1] or None, "signal": info[2] or None}
            break
        state = classify(screen)
        if not seen or seen[-1] != state:
            seen.append(state)
        if state == "TRUST_DIALOG":
            tmux("send-keys", "-t", session, "1", "Enter")
        elif state == "PERMISSION_DIALOG":
            if a.answer == "none":
                pass  # nobody answers: this is the stuck-on-a-dialog case
            else:
                tmux("send-keys", "-t", session, a.answer, "Enter")
        elif state == "READY" and not sent:
            tmux("send-keys", "-t", session, "-l", a.task)
            tmux("send-keys", "-t", session, "Enter")
            sent = True
        elif state == "READY" and sent:
            m = re.findall(r"RESULT=(\S+)", screen)
            outcome = "COMPLETED" if m and m[-1].startswith("OK") else "DENIED" if m else "COMPLETED_NO_RESULT"
            detail = {"result": m[-1] if m else None}
            break
        if sent and time.time() - last_change > a.stall:
            outcome = "STUCK_ON_DIALOG" if state == "PERMISSION_DIALOG" else "HUNG"
            detail = {"screen_unchanged_for_s": round(time.time() - last_change, 1), "state": state}
            break

    print(json.dumps({"driver": "tmux", "scenario": a.scenario, "outcome": outcome, **detail,
                      "seconds": round(time.time() - start, 1), "states": seen}, ensure_ascii=False))
    tmux("kill-session", "-t", session)


if __name__ == "__main__":
    sys.exit(main())
