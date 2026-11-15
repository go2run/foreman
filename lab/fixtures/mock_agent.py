#!/usr/bin/env python3
"""Mock of an interactive-only agent CLI: no headless flag, no protocol mode.

It reproduces the behaviours that make agent-drives-agent hard:
  - refuses to run without a real terminal
  - a trust dialog on start-up (MOCK_TRUST=0 turns it off)
  - a repainting spinner while "working"
  - a permission dialog in the middle of a task
  - crash, kill, silent hang and endless-busy failure modes

A task is one line. Words in it steer the behaviour:
  work:<sec>         how long the task takes (default 2)
  needs-permission   ask "Allow? (y/n)" half-way
  crash              exit 3 half-way
  sigkill            kill itself with SIGKILL half-way
  hang               stop producing output half-way, process stays alive
  busyloop           keep spinning forever
The final line is "● Task N complete. RESULT=OK:<FIRST WORD UPPERCASED>".
"""
import os
import signal
import sys
import time


def out(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


def box(*rows: str) -> str:
    width = max(len(r) for r in rows) + 2
    body = "".join(f"│ {r.ljust(width - 1)}│\n" for r in rows)
    return f"\n┌{'─' * width}┐\n{body}└{'─' * width}┘\n"


def spin(seconds: float, label: str = "Working") -> None:
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    start = time.time()
    i = 0
    while time.time() - start < seconds:
        out(f"\r\x1b[36m{frames[i % len(frames)]}\x1b[0m {label}… ({int(time.time() - start)}s · esc to interrupt)")
        i += 1
        time.sleep(0.1)
    out("\r\x1b[2K")


def main() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.stderr.write("mock-agent: error: an interactive terminal is required (stdin/stdout is not a TTY)\n")
        return 2

    out("\x1b[1m◆ MockAgent v0.1\x1b[0m  (interactive only)\n")
    if os.environ.get("MOCK_TRUST", "1") == "1":
        out(box("Do you trust the files in this folder?", "  1. Yes, proceed    2. No, exit") + "Enter 1 or 2: ")
        if sys.stdin.readline().strip() != "1":
            out("Exiting.\n")
            return 1

    count = 0
    while True:
        out("\n\x1b[2m" + "─" * 44 + "\x1b[0m\n❯ ")
        line = sys.stdin.readline()
        if not line:
            return 0
        task = line.strip()
        if not task:
            continue
        if task in ("/exit", "/quit"):
            return 0
        count += 1
        words = task.split()
        work = next((float(w.split(":", 1)[1]) for w in words if w.startswith("work:")), 2.0)

        spin(work / 2)
        if "crash" in words:
            out("\npanic: unexpected state\n")
            return 3
        if "sigkill" in words:
            os.kill(os.getpid(), signal.SIGKILL)
        if "hang" in words:
            out("\r⠿ Working… ")
            time.sleep(10 ** 6)
        if "busyloop" in words:
            spin(10 ** 6)
        if "needs-permission" in words:
            out(box("Allow command: rm -rf build/ ?", "  y = allow once     n = deny") + "Allow? (y/n): ")
            if sys.stdin.readline().strip().lower() != "y":
                out(f"\n● Task {count}: command denied by user. RESULT=DENIED\n")
                continue
        spin(work / 2)
        out(f"\n● Task {count} complete. RESULT=OK:{words[0].upper()}\n")


if __name__ == "__main__":
    sys.exit(main())
