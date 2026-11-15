#!/usr/bin/env bash
# E2: Claude Code as the callee, driven through its headless interface (claude -p).
# Uses the cheapest model and trivial prompts. Hooks are disabled for these nested runs.
set -u
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e2; rm -rf "$OUT"; mkdir -p "$OUT"
W=$HOME/lab-work/e2; mkdir -p "$W"; cd "$W"
C=(claude --model haiku --settings '{"disableAllHooks":true}')
j() { jq -c "$@" 2>/dev/null; }

echo "### a. basic one-shot, JSON envelope"
s=$SECONDS
"${C[@]}" -p "Reply with exactly PONG" --output-format json </dev/null >"$OUT/a.json" 2>"$OUT/a.err"; rc=$?
echo "rc=$rc ${SECONDS-s}s"; echo "wall=$((SECONDS-s))s"
j '{result, is_error, subtype, num_turns, duration_ms, total_cost_usd, session_id}' <"$OUT/a.json"

echo "### b. tool needs approval, nobody there to approve (permission-mode default, no TTY)"
rm -f /tmp/e2b_marker; s=$SECONDS
timeout 120 "${C[@]}" -p "Use the Bash tool to run exactly: touch /tmp/e2b_marker   Then reply DONE if it worked or BLOCKED if it did not." \
  --permission-mode default --output-format json </dev/null >"$OUT/b.json" 2>"$OUT/b.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s marker_exists=$([ -e /tmp/e2b_marker ] && echo yes || echo no)"
j '{result, is_error, subtype, num_turns, permission_denials: (.permission_denials | map(.tool_name))}' <"$OUT/b.json"

echo "### c. callee is killed mid-task (SIGKILL after 15s), stream-json log kept"
s=$SECONDS
"${C[@]}" -p "Use the Bash tool to run exactly: sleep 90   Then reply DONE." --output-format stream-json --verbose </dev/null >"$OUT/c.ndjson" 2>"$OUT/c.err" &
pid=$!; sleep 15; kill -9 "$pid"; wait "$pid"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s events=$(wc -l <"$OUT/c.ndjson") has_result_event=$(grep -c '"type":"result"' "$OUT/c.ndjson")"
echo "event types seen: $(jq -r '.type + (if .subtype then ":"+.subtype else "" end)' <"$OUT/c.ndjson" 2>/dev/null | sort | uniq -c | tr '\n' ' ')"
pkill -f 'sleep 90' 2>/dev/null

echo "### d. turn limit hit (--max-turns 1 on a task that needs a tool call)"
s=$SECONDS
"${C[@]}" -p "Use the Bash tool to run exactly: echo hi   Then reply DONE." --max-turns 1 --output-format json </dev/null >"$OUT/d.json" 2>"$OUT/d.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s"; j '{result, is_error, subtype, num_turns}' <"$OUT/d.json"

echo "### e. interactive mode (no -p) with no TTY"
s=$SECONDS
timeout 30 "${C[@]}" "Reply with exactly PONG" </dev/null >"$OUT/e.out" 2>"$OUT/e.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s stdout=$(wc -c <"$OUT/e.out")B stderr=$(wc -c <"$OUT/e.err")B"; head -c 300 "$OUT/e.out"; head -c 300 "$OUT/e.err"; echo

echo "### f. two turns over one process (stream-json in and out)"
s=$SECONDS
printf '%s\n' \
  '{"type":"user","message":{"role":"user","content":"Remember the code word BANANA. Reply with exactly ONE"}}' \
  '{"type":"user","message":{"role":"user","content":"Reply with only the code word."}}' |
  timeout 180 "${C[@]}" -p --input-format stream-json --output-format stream-json --verbose >"$OUT/f.ndjson" 2>"$OUT/f.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s results: $(jq -r 'select(.type=="result") | .result' <"$OUT/f.ndjson" 2>/dev/null | tr '\n' '|')"

echo "### g. resume a finished session from a new process"
sid=$(jq -r .session_id <"$OUT/a.json")
s=$SECONDS
"${C[@]}" -p "What single word did you reply with in your previous message? Reply with only that word." --resume "$sid" --output-format json </dev/null >"$OUT/g.json" 2>"$OUT/g.err"; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s"; j '{result, session_id}' <"$OUT/g.json"
