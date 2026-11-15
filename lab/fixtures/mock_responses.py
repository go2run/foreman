#!/usr/bin/env python3
"""Mock OpenAI Responses API, used to run Codex without an account.

Behaviour of the fake "model":
  - Each request is logged (time, user messages seen, number of tool outputs).
  - If the newest user message contains "STEER:", answer at once with
    "ACK-STEER <text>" (proves the steering text reached the model).
  - Otherwise ask for a shell command `sleep S; echo step-K` until STEPS tool
    outputs exist, then answer "DONE after K steps".

Usage: mock_responses.py PORT LOGFILE [STEPS] [SLEEP_SECONDS]
"""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1])
LOG = sys.argv[2]
STEPS = int(sys.argv[3]) if len(sys.argv) > 3 else 5
SLEEP = sys.argv[4] if len(sys.argv) > 4 else "4"
T0 = time.time()
lock = threading.Lock()
counter = {"n": 0}


def log(obj):
    obj["t"] = round(time.time() - T0, 2)
    with lock, open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def text_of(item):
    c = item.get("content")
    if isinstance(c, str):
        return c
    out = []
    for part in c or []:
        if isinstance(part, dict) and "text" in part:
            out.append(part["text"])
    return "\n".join(out)


def sse(event):
    return f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        log({"ev": "GET", "path": self.path})
        if self.path.rstrip("/").endswith("/models"):
            return self._json(200, {"object": "list", "data": [{"id": "mock-model", "object": "model"}]})
        self._json(404, {"error": {"message": "not found"}})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        if "responses" not in self.path:
            log({"ev": "POST-other", "path": self.path})
            return self._json(404, {"error": {"message": "not found"}})
        try:
            req = json.loads(raw)
        except Exception:
            req = {}
        items = req.get("input") or []
        if isinstance(items, str):
            items = [{"type": "message", "role": "user", "content": items}]
        users = [text_of(i) for i in items if i.get("type") == "message" and i.get("role") == "user"]
        # keep only real prompts (drop the big environment/instruction blocks)
        prompts = [u for u in users if len(u) < 400 and not u.lstrip().startswith("<")]
        outputs = [i for i in items if str(i.get("type", "")).endswith("call_output")]
        tools = [t.get("name") or t.get("type") for t in (req.get("tools") or [])]
        with lock:
            counter["n"] += 1
            rid = counter["n"]
        steer = next((p for p in reversed(prompts) if "STEER:" in p), None)
        log({"ev": "request", "rid": rid, "prompts": prompts, "tool_outputs": len(outputs),
             "tools": tools[:12], "stream": req.get("stream")})

        out_items = []
        if steer:
            out_items.append({"type": "message", "role": "assistant", "id": f"msg_{rid}",
                              "content": [{"type": "output_text", "text": "ACK-STEER " + steer.strip()}]})
            decision = "ack-steer"
        elif len(outputs) < STEPS:
            k = len(outputs) + 1
            cmd = f"sleep {SLEEP}; echo step-{k}"
            if "exec_command" in tools:
                name, args = "exec_command", {"cmd": cmd}
            elif "shell_command" in tools:
                name, args = "shell_command", {"command": cmd}
            elif "shell" in tools:
                name, args = "shell", {"command": ["bash", "-lc", cmd]}
            elif "local_shell" in tools:
                name, args = None, None
            else:
                name, args = "shell", {"command": ["bash", "-lc", cmd]}
            if name:
                out_items.append({"type": "message", "role": "assistant", "id": f"msg_{rid}",
                                  "content": [{"type": "output_text", "text": f"Starting step {k} of {STEPS}."}]})
                out_items.append({"type": "function_call", "id": f"fc_{rid}", "call_id": f"call_{rid}",
                                  "name": name, "arguments": json.dumps(args)})
            else:
                out_items.append({"type": "local_shell_call", "id": f"ls_{rid}", "call_id": f"call_{rid}",
                                  "status": "completed",
                                  "action": {"type": "exec", "command": ["bash", "-lc", cmd]}})
            decision = f"tool step-{k} via {name or 'local_shell'}"
        else:
            out_items.append({"type": "message", "role": "assistant", "id": f"msg_{rid}",
                              "content": [{"type": "output_text", "text": f"DONE after {len(outputs)} steps"}]})
            decision = "done"
        log({"ev": "reply", "rid": rid, "decision": decision})

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        resp_id = f"resp_{rid}"
        self.wfile.write(sse({"type": "response.created", "response": {"id": resp_id}}))
        for idx, it in enumerate(out_items):
            self.wfile.write(sse({"type": "response.output_item.added", "output_index": idx, "item": it}))
            self.wfile.write(sse({"type": "response.output_item.done", "output_index": idx, "item": it}))
        self.wfile.write(sse({"type": "response.completed", "response": {
            "id": resp_id, "output": out_items,
            "usage": {"input_tokens": 10, "input_tokens_details": {"cached_tokens": 0},
                      "output_tokens": 5, "output_tokens_details": {"reasoning_tokens": 0},
                      "total_tokens": 15}}}))
        self.wfile.flush()
        self.close_connection = True


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    log({"ev": "listening", "port": PORT, "steps": STEPS, "sleep": SLEEP})
    srv.serve_forever()
