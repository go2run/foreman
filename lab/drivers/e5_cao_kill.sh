#!/usr/bin/env bash
# E5 T4: CAO blocking handoff while the worker is killed mid-task.
# usage: e5_cao_kill.sh pane|agent     (kill the whole pane, or only the agent process inside it)
set -u
MODE=${1:-pane}
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e5; mkdir -p "$OUT"
export PATH="/usr/local/share/npm-global/bin:$HOME/.local/bin:$PATH"
d=$(mktemp -d /tmp/cao4.XXXX); s=$SECONDS
cao agent handoff w_opencode "Run this shell command exactly: sleep 20${#MODE}   Then reply DONE." \
  --working-directory "$d" --timeout 150 --json >"$OUT/t4_$MODE.out" 2>"$OUT/t4_$MODE.err" &
hp=$!; sleep 30
tid=$(grep -o 'terminal_id: [0-9a-f]*' "$OUT/t4_$MODE.err" | head -1 | awk '{print $2}')
stat=$(cao agent status "$tid" 2>&1 | tr '\n' ' '); echo "at 30s: $stat"
sess=$(echo "$stat" | sed -n 's/.*session_name: \([^ ]*\).*/\1/p')
pid=$(tmux list-panes -t "$sess" -F '#{pane_pid}' | head -1)
echo "session=$sess pane_pid=$pid ($(ps -o comm= -p "$pid")) children: $(pgrep -P "$pid" | tr '\n' ' ')"
if [ "$MODE" = pane ]; then pkill -9 -P "$pid"; kill -9 "$pid"; else kill -9 "$(pgrep -P "$pid" | head -1)"; fi
echo "killed ($MODE) at $((SECONDS-s))s"
for w in 3 12 25; do
  sleep "$w"
  echo "+${w}s: status=[$(cao agent status "$tid" 2>&1 | tr '\n' ' ' | cut -c1-110)] tmux_session=$(tmux has-session -t "$sess" 2>/dev/null && echo alive || echo gone) handoff=$(kill -0 $hp 2>/dev/null && echo waiting || echo returned)"
done
wait $hp; rc=$?
echo "rc=$rc wall=$((SECONDS-s))s"; jq -c '{success, message}' <"$OUT/t4_$MODE.out" 2>/dev/null | cut -c1-400; tail -2 "$OUT/t4_$MODE.err" | cut -c1-300
cao agent cancel --delete "$tid" >/dev/null 2>&1
pkill -f '[s]leep 20[45]' 2>/dev/null
exit 0
