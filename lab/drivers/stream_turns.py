#!/usr/bin/env python3
"""Drive a stream-json agent process turn by turn.

Sends one user message, waits for that turn's `result` event, then sends the next.
usage: stream_turns.py <agent command...>
"""
import json
import queue
import subprocess
import sys
import threading
import time

cmd = sys.argv[1:]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, text=True, bufsize=1)
lines: "queue.Queue[str | None]" = queue.Queue()


def pump() -> None:
    for line in proc.stdout:
        lines.put(line)
    lines.put(None)


threading.Thread(target=pump, daemon=True).start()


def turn(text: str, timeout: float = 120) -> str:
    start = time.time()
    proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n")
    proc.stdin.flush()
    while time.time() - start < timeout:
        try:
            line = lines.get(timeout=1)
        except queue.Empty:
            continue
        if line is None:
            return f"<stream closed, rc={proc.poll()}>"
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            return f"{event.get('result')!r} after {time.time() - start:.1f}s"
    return "<timeout>"


print("turn 1:", turn("Remember the code word BANANA. Reply with exactly ONE"))
print("turn 2:", turn("Reply with only the code word."))
proc.stdin.close()
try:
    print("exit code after closing stdin:", proc.wait(timeout=30))
except subprocess.TimeoutExpired:
    proc.kill()
    print("did not exit within 30s of stdin closing; killed")
