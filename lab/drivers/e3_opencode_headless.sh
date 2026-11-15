#!/usr/bin/env bash
# E3: OpenCode (a non-Claude platform that runs here without login) as the callee, headless.
# Every run happens in an empty temp folder so no project content is sent to its model provider.
set -u
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e3; rm -rf "$OUT"; mkdir -p "$OUT"
export PATH="/usr/local/share/npm-global/bin:$HOME/.local/bin:$PATH"
fresh() { mktemp -d /tmp/e3.XXXX; }

echo "### a. basic one-shot"
cd "$(fresh)"; s=$SECONDS
timeout 120 opencode run "Reply with exactly PONG" </dev/null >"$OUT/a.out" 2>"$OUT/a.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s stdout=[$(tr -d '\n' <"$OUT/a.out")]"

echo "### b. JSON event stream"
cd "$(fresh)"; s=$SECONDS
timeout 120 opencode run --format json "Reply with exactly PONG" </dev/null >"$OUT/b.ndjson" 2>"$OUT/b.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s events=$(wc -l <"$OUT/b.ndjson")"
echo "event types: $(jq -r '.type' <"$OUT/b.ndjson" 2>/dev/null | sort | uniq -c | tr '\n' ' ')"
jq -c 'select(.type=="text") | {type, text: .part.text}' <"$OUT/b.ndjson" 2>/dev/null | head -3

echo "### c. task needs a shell command; no approval flag given"
cd "$(fresh)"; rm -f /tmp/e3c_marker; s=$SECONDS
timeout 150 opencode run "Run this shell command exactly: touch /tmp/e3c_marker   Then reply DONE if it worked or BLOCKED if it did not." </dev/null >"$OUT/c.out" 2>"$OUT/c.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s marker_exists=$([ -e /tmp/e3c_marker ] && echo yes || echo no)"; tail -c 400 "$OUT/c.out"; echo; tail -c 300 "$OUT/c.err"; echo

echo "### d. same task with --auto (auto-approve)"
cd "$(fresh)"; rm -f /tmp/e3d_marker; s=$SECONDS
timeout 150 opencode run --auto "Run this shell command exactly: touch /tmp/e3d_marker   Then reply DONE if it worked or BLOCKED if it did not." </dev/null >"$OUT/d.out" 2>"$OUT/d.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s marker_exists=$([ -e /tmp/e3d_marker ] && echo yes || echo no)"; tail -c 300 "$OUT/d.out"; echo

echo "### e. callee killed mid-task (SIGKILL after 12s)"
cd "$(fresh)"; s=$SECONDS
opencode run --auto --format json "Run this shell command exactly: sleep 90   Then reply DONE." </dev/null >"$OUT/e.ndjson" 2>"$OUT/e.err" &
pid=$!; sleep 12; kill -9 "$pid"; wait "$pid" 2>/dev/null; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s events=$(wc -l <"$OUT/e.ndjson") types: $(jq -r '.type' <"$OUT/e.ndjson" 2>/dev/null | sort | uniq -c | tr '\n' ' ')"
pkill -f 'sleep 90' 2>/dev/null; pkill -f 'opencode' 2>/dev/null

echo "### f. bad model name (configuration error)"
cd "$(fresh)"; s=$SECONDS
timeout 60 opencode run -m nosuch/model "Reply with exactly PONG" </dev/null >"$OUT/f.out" 2>"$OUT/f.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s"; tail -c 300 "$OUT/f.err"; echo
