#!/usr/bin/env bash
# E5 (failure cases): how does CAO's blocking handoff behave when the worker
#   T3 is not logged in (sits on a login screen)
#   T5 stops on a permission dialog
#   T4 is killed mid-task
set -u
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e5; mkdir -p "$OUT"
export PATH="/usr/local/share/npm-global/bin:$HOME/.local/bin:$PATH"
panes() { tmux list-panes -a -F '#{session_name}:#{window_name} pid=#{pane_pid} dead=#{pane_dead} cmd=#{pane_current_command}' 2>/dev/null; }
tid_of() { grep -o 'terminal_id: [0-9a-f]*' "$1" | head -1 | awk '{print $2}'; }
snap() {  # terminal id, file: save the worker's screen
  local w; w=$(tmux list-windows -a -F '#{session_name}:#{window_name}' 2>/dev/null | grep -m1 "$1")
  [ -n "$w" ] && tmux capture-pane -p -t "$w" | sed -e 's/[[:space:]]*$//' | grep -v '^$' >"$2"
}

for prof in w_codex w_agy; do
  echo "### T3 handoff -> $prof (not logged in), --timeout 100"
  d=$(mktemp -d /tmp/cao3.XXXX); s=$SECONDS
  cao agent handoff $prof "Reply with exactly PONG" --working-directory "$d" --timeout 100 --json >"$OUT/t3_$prof.out" 2>"$OUT/t3_$prof.err" &
  hp=$!; sleep 25; tid=$(tid_of "$OUT/t3_$prof.err")
  echo "  at 25s: terminal=$tid status=$(cao agent status "$tid" 2>&1 | tr '\n' ' ' | cut -c1-120)"
  snap "$tid" "$OUT/t3_$prof.screen.txt"; echo "  worker screen: $(head -4 "$OUT/t3_$prof.screen.txt" 2>/dev/null | tr '\n' '|' | cut -c1-200)"
  wait $hp; rc=$?
  echo "  rc=$rc wall=$((SECONDS-s))s"; jq -c '{success, message, pending}' <"$OUT/t3_$prof.out" 2>/dev/null | cut -c1-400; tail -2 "$OUT/t3_$prof.err" | cut -c1-300
  [ -n "$tid" ] && cao agent cancel --delete "$tid" >/dev/null 2>&1
done

echo "### T5 handoff -> OpenCode worker, task triggers a permission dialog, --timeout 70"
d=$(mktemp -d /tmp/cao5.XXXX); rm -f /tmp/e5_marker; s=$SECONDS
cao agent handoff w_opencode "Run this shell command exactly: touch /tmp/e5_marker   Then reply DONE if it worked or BLOCKED if it did not." --working-directory "$d" --timeout 70 --json >"$OUT/t5.out" 2>"$OUT/t5.err" &
hp=$!; sleep 35; tid=$(tid_of "$OUT/t5.err")
echo "  at 35s: terminal=$tid status=$(cao agent status "$tid" 2>&1 | tr '\n' ' ' | cut -c1-120)"
snap "$tid" "$OUT/t5.screen.txt"
wait $hp; rc=$?
echo "  rc=$rc wall=$((SECONDS-s))s marker=$([ -e /tmp/e5_marker ] && echo yes || echo no)"; jq -c '{success, message, pending}' <"$OUT/t5.out" 2>/dev/null | cut -c1-400; tail -2 "$OUT/t5.err" | cut -c1-300
[ -n "$tid" ] && cao agent cancel --delete "$tid" >/dev/null 2>&1

echo "### T4 handoff -> OpenCode worker, worker process killed 30s in, --timeout 120"
d=$(mktemp -d /tmp/cao4.XXXX); s=$SECONDS
cao agent handoff w_opencode "Run this shell command exactly: sleep 200   Then reply DONE." --working-directory "$d" --timeout 120 --json >"$OUT/t4.out" 2>"$OUT/t4.err" &
hp=$!; sleep 30; tid=$(tid_of "$OUT/t4.err")
echo "  at 30s: terminal=$tid status=$(cao agent status "$tid" 2>&1 | tr '\n' ' ' | cut -c1-120)"
line=$(panes | grep -m1 "$tid"); echo "  pane: $line"
pid=$(echo "$line" | sed -n 's/.*pid=\([0-9]*\).*/\1/p')
[ -n "$pid" ] && { pkill -9 -P "$pid"; kill -9 "$pid"; echo "  killed pane process $pid and its children at $((SECONDS-s))s"; }
sleep 5; echo "  5s after kill: status=$(cao agent status "$tid" 2>&1 | tr '\n' ' ' | cut -c1-160)"
wait $hp; rc=$?
echo "  rc=$rc wall=$((SECONDS-s))s"; jq -c '{success, message, pending}' <"$OUT/t4.out" 2>/dev/null | cut -c1-400; tail -2 "$OUT/t4.err" | cut -c1-300
[ -n "$tid" ] && cao agent cancel --delete "$tid" >/dev/null 2>&1
pkill -f 'sleep 200' 2>/dev/null
echo "### leftover tmux panes"; panes
