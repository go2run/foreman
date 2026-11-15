#!/usr/bin/env python3
"""Drive an interactive-only agent through a pseudo-terminal with pexpect.

Works on the byte stream instead of the rendered screen: wait for known markers, answer dialogs,
treat "no recognised output for N seconds" as a hang.

usage: pty_driver.py <scenario-name> <task text> [--answer y|n|none] [--deadline 20] [--stall 4]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import pexpect

MOCK = str(Path(__file__).resolve().parent.parent / "fixtures" / "mock_agent.py")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("task")
    ap.add_argument("--answer", default="y")
    ap.add_argument("--deadline", type=float, default=20)
    ap.add_argument("--stall", type=float, default=4)
    a = ap.parse_args()

    start = time.time()
    seen = []
    child = pexpect.spawn("python3", [MOCK], encoding="utf-8", dimensions=(30, 100), timeout=a.stall)
    outcome, detail = "TIMEOUT", {}
    sent = False
    patterns = [
        r"Enter 1 or 2: ",              # 0 trust dialog
        r"Allow\? \(y/n\): ",           # 1 permission dialog
        r"RESULT=(\S+)",                # 2 final answer
        r"Working… \(\d+s",             # 3 progress heartbeat
        r"❯ ",                          # 4 ready for input
        pexpect.EOF,                    # 5 process ended
        pexpect.TIMEOUT,                # 6 nothing recognised for `stall` seconds
    ]
    names = ["TRUST_DIALOG", "PERMISSION_DIALOG", "RESULT", "WORKING", "READY", "DEAD", "SILENT"]
    waiting_on_dialog = False
    while time.time() - start < a.deadline:
        i = child.expect(patterns)
        if not seen or seen[-1] != names[i]:
            seen.append(names[i])
        if i == 0:
            child.sendline("1")
        elif i == 1:
            if a.answer == "none":
                waiting_on_dialog = True
            else:
                child.sendline(a.answer)
        elif i == 2:
            result = child.match.group(1)
            outcome = "COMPLETED" if result.startswith("OK") else "DENIED"
            detail = {"result": result}
            break
        elif i == 4 and not sent:
            child.sendline(a.task)
            sent = True
        elif i == 5:
            child.close()
            outcome = "DEAD"
            detail = {"exit_status": child.exitstatus, "signal": child.signalstatus}
            break
        elif i == 6 and sent:
            outcome = "STUCK_ON_DIALOG" if waiting_on_dialog else "HUNG"
            detail = {"no_recognised_output_for_s": a.stall}
            break

    print(json.dumps({"driver": "pty", "scenario": a.scenario, "outcome": outcome, **detail,
                      "seconds": round(time.time() - start, 1), "states": seen}, ensure_ascii=False))
    if child.isalive():
        child.terminate(force=True)


if __name__ == "__main__":
    sys.exit(main())
