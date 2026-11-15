#!/usr/bin/env bash
# E1: what does each CLI do when it is not logged in?
#   (a) headless, no TTY   (b) headless, inside a TTY   (c) plain interactive launch
# Question: does the caller get a clean failure, or does the CLI sit on a dialog?
set -u
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e1; rm -rf "$OUT"; mkdir -p "$OUT"
export PATH="/usr/local/share/npm-global/bin:$HOME/.local/bin:$PATH"
P='Reply with exactly PONG'
t() { tmux -L lab -f /dev/null "$@"; }

echo "### (a) headless, no TTY, stdin=/dev/null, 45s limit"
run_a() {
  local name=$1; shift
  local d; d=$(mktemp -d /tmp/e1a.XXXX)
  local s=$SECONDS
  ( cd "$d" && timeout 45 "$@" </dev/null >"$OUT/$name.a.out" 2>"$OUT/$name.a.err" )
  local rc=$?
  printf '%-9s rc=%-4s %3ss stdout=%sB stderr=%sB\n' "$name" "$rc" "$((SECONDS-s))" "$(wc -c <"$OUT/$name.a.out")" "$(wc -c <"$OUT/$name.a.err")"
}
run_a codex    codex exec --skip-git-repo-check "$P"
run_a gemini   gemini -p "$P"
run_a opencode opencode run "$P"
run_a agy      agy -p "$P"

t kill-server 2>/dev/null
t new-session -d -s keeper -x 120 -y 40 'exec sleep 900'
t set-option -g remain-on-exit on

echo "### (b) headless flag but attached to a TTY (tmux pane), look after 25s"
declare -A HB=(
  [codex]="codex exec --skip-git-repo-check '$P'"
  [gemini]="gemini -p '$P'"
  [opencode]="opencode run '$P'"
  [agy]="agy -p '$P'"
)
for n in codex gemini opencode agy; do
  d=$(mktemp -d /tmp/e1b.XXXX)
  t new-session -d -s "b_$n" -x 120 -y 40 -c "$d" "${HB[$n]}"
done
sleep 25
for n in codex gemini opencode agy; do
  t capture-pane -p -t "b_$n" | sed -e 's/[[:space:]]*$//' | grep -v '^$' > "$OUT/$n.b.screen.txt"
  printf '%-9s dead=%s status=%s lines=%s\n' "$n" "$(t display -p -t "b_$n" '#{pane_dead}')" "$(t display -p -t "b_$n" '#{pane_dead_status}')" "$(wc -l <"$OUT/$n.b.screen.txt")"
done

echo "### (c) interactive launch in a fresh folder, look after 15s"
for n in codex gemini opencode agy claude; do
  d=$(mktemp -d /tmp/e1c.XXXX)
  t new-session -d -s "c_$n" -x 120 -y 40 -c "$d" "$n"
done
sleep 15
for n in codex gemini opencode agy claude; do
  t capture-pane -p -t "c_$n" | sed -e 's/[[:space:]]*$//' | grep -v '^$' > "$OUT/$n.c.screen.txt"
  printf '%-9s dead=%s status=%s lines=%s\n' "$n" "$(t display -p -t "c_$n" '#{pane_dead}')" "$(t display -p -t "c_$n" '#{pane_dead_status}')" "$(wc -l <"$OUT/$n.c.screen.txt")"
done
t kill-server
