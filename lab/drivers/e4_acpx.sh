#!/usr/bin/env bash
# E4: acpx (headless ACP client) as the way one agent drives another.
# Callees: OpenCode (native ACP, runs here without login), Claude Code (ACP adapter),
# and the not-logged-in CLIs to see how a missing login surfaces over the protocol.
set -u
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e4; rm -rf "$OUT"; mkdir -p "$OUT"
export PATH="/usr/local/share/npm-global/bin:$HOME/.local/bin:$PATH"
fresh() { mktemp -d /tmp/e4.XXXX; }
strip() { sed 's/\x1b\[[0-9;]*[a-zA-Z]//g'; }
run() {  # label, time limit, command...
  local label=$1 limit=$2; shift 2
  local s=$SECONDS
  timeout "$limit" "$@" </dev/null >"$OUT/$label.out" 2>"$OUT/$label.err"; local rc=$?
  printf '%-22s rc=%-4s %3ss stdout=%sB stderr=%sB\n' "$label" "$rc" "$((SECONDS-s))" "$(wc -c <"$OUT/$label.out")" "$(wc -c <"$OUT/$label.err")"
}

echo "### a. OpenCode over ACP"
cd "$(fresh)"
run a_opencode_text 120 acpx --approve-all opencode exec "Reply with exactly PONG"
strip <"$OUT/a_opencode_text.out" | tail -4
run a_opencode_json 120 acpx --approve-all --format json opencode exec "Reply with exactly PONG"
echo "json-rpc methods seen: $(jq -r '.method // ("response:" + (if .error then "error" else "ok" end))' <"$OUT/a_opencode_json.out" 2>/dev/null | sort | uniq -c | tr '\n' ' ')"
echo "final: $(jq -c 'select(.result.stopReason) | .result' <"$OUT/a_opencode_json.out" 2>/dev/null | tail -1)"

echo "### b. Claude Code over ACP (adapter fetched by npx on first use)"
cd "$HOME/lab-work/e2"
run b_claude_text 240 acpx --approve-all --model haiku claude exec "Reply with exactly PONG"
strip <"$OUT/b_claude_text.out" | tail -4; strip <"$OUT/b_claude_text.err" | tail -3

echo "### c. not-logged-in agents over ACP (--auth-policy fail)"
cd "$(fresh)"
run c_gemini 90 acpx --auth-policy fail gemini exec "Reply with exactly PONG"
strip <"$OUT/c_gemini.err" | tail -2 | cut -c1-240
run c_agy 90 acpx --auth-policy fail --agent "agy acp" exec "Reply with exactly PONG"
strip <"$OUT/c_agy.err" | tail -2 | cut -c1-240
run c_codex 120 acpx --auth-policy fail codex exec "Reply with exactly PONG"
strip <"$OUT/c_codex.err" | tail -2 | cut -c1-240

echo "### d. permission handling (task: touch a file outside the workspace)"
T='Run this shell command exactly: touch /tmp/e4_marker   Then reply DONE if it worked or BLOCKED if it did not.'
cd "$(fresh)"; rm -f /tmp/e4_marker
run d1_deny_all 150 acpx --deny-all opencode exec "$T"; echo "  marker=$([ -e /tmp/e4_marker ] && echo yes || echo no)"; strip <"$OUT/d1_deny_all.out" | tail -2 | cut -c1-200
rm -f /tmp/e4_marker
run d2_noninteractive_fail 150 acpx --non-interactive-permissions fail opencode exec "$T"; echo "  marker=$([ -e /tmp/e4_marker ] && echo yes || echo no)"; strip <"$OUT/d2_noninteractive_fail.err" | tail -2 | cut -c1-200
rm -f /tmp/e4_marker
run d3_approve_all 150 acpx --approve-all opencode exec "$T"; echo "  marker=$([ -e /tmp/e4_marker ] && echo yes || echo no)"; strip <"$OUT/d3_approve_all.out" | tail -2 | cut -c1-200

echo "### e. response deadline (--timeout 8 on a task that sleeps 60s)"
cd "$(fresh)"
run e_timeout 120 acpx --timeout 8 --approve-all opencode exec "Run this shell command exactly: sleep 60   Then reply DONE."
strip <"$OUT/e_timeout.err" | tail -2 | cut -c1-240
pkill -f 'sleep 60' 2>/dev/null

echo "### f. the agent process dies mid-prompt (kill -9 the ACP server after 10s)"
cd "$(fresh)"; s=$SECONDS
acpx --approve-all opencode exec "Run this shell command exactly: sleep 61   Then reply DONE." </dev/null >"$OUT/f_agent_killed.out" 2>"$OUT/f_agent_killed.err" &
apid=$!; sleep 10
victims=$(pgrep -f 'opencode.* acp' | tr '\n' ' '); echo "  killing ACP server pid(s): $victims"; kill -9 $victims 2>/dev/null
wait "$apid"; rc=$?
printf '%-22s rc=%-4s %3ss\n' f_agent_killed "$rc" "$((SECONDS-s))"
strip <"$OUT/f_agent_killed.err" | tail -3 | cut -c1-240; strip <"$OUT/f_agent_killed.out" | tail -2 | cut -c1-200
pkill -f 'sleep 61' 2>/dev/null

echo "### g. persistent session: two prompts, second relies on the first"
cd "$(fresh)"
run g1_new 60 acpx opencode sessions new
run g2_turn1 150 acpx --approve-all --format quiet opencode "Remember this: the code word is BANANA. Reply with exactly OK"
echo "  turn1: $(strip <"$OUT/g2_turn1.out" | tr '\n' ' ' | cut -c1-80)"
run g3_turn2 150 acpx --approve-all --format quiet opencode "What is the code word? Reply with only that word."
echo "  turn2: $(strip <"$OUT/g3_turn2.out" | tr '\n' ' ' | cut -c1-80)"
run g4_status 30 acpx opencode status; strip <"$OUT/g4_status.out" | head -8
run g5_close 30 acpx opencode sessions close
