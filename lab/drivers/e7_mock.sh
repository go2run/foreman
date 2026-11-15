#!/usr/bin/env bash
# E7: an interactive-only agent (the mock) driven five different ways, across seven situations.
set -u
LAB=/c/Users/s7and/repo/experiment/lab
OUT=$LAB/logs/e7; rm -rf "$OUT"; mkdir -p "$OUT"
PY=$HOME/labenv/bin/python
MOCK=$LAB/fixtures/mock_agent.py
cd "$LAB/drivers"

echo "### 1. plain pipe (how a naive subprocess call would do it)"
echo "alpha work:2" | timeout 10 python3 "$MOCK" >"$OUT/pipe.out" 2>"$OUT/pipe.err"; echo "rc=$? stderr: $(cat "$OUT/pipe.err")"

echo "### 2. fake terminal, input pre-typed, no state awareness (script -qc)"
s=$SECONDS
printf '1\nalpha work:2\n/exit\n' | timeout 15 script -qec "python3 $MOCK" /dev/null >"$OUT/script_ok.out" 2>&1; rc=$?
echo "happy path:        rc=$rc $((SECONDS-s))s result=$(grep -ao 'RESULT=[A-Z:]*' "$OUT/script_ok.out" | tail -1)"
s=$SECONDS
printf '1\nbeta work:2 needs-permission\n/exit\n' | timeout 15 script -qec "python3 $MOCK" /dev/null >"$OUT/script_perm.out" 2>&1; rc=$?
echo "permission dialog: rc=$rc $((SECONDS-s))s result=$(grep -ao 'RESULT=[A-Z:]*' "$OUT/script_perm.out" | tail -1)   <- '/exit' was consumed as the dialog answer"
s=$SECONDS
printf '1\ndelta work:2 hang\n/exit\n' | timeout 15 script -qec "python3 $MOCK" /dev/null >"$OUT/script_hang.out" 2>&1; rc=$?
echo "hang:              rc=$rc $((SECONDS-s))s (124 = only the outer time limit ended it)"

run_matrix() {
  local drv=$1
  $PY "$drv" normal        "alpha work:3"
  $PY "$drv" perm_allow    "beta work:3 needs-permission"  --answer y
  $PY "$drv" perm_deny     "beta work:3 needs-permission"  --answer n
  $PY "$drv" perm_nobody   "beta work:3 needs-permission"  --answer none
  $PY "$drv" crash         "gamma work:4 crash"
  $PY "$drv" sigkill       "gamma work:4 sigkill"
  $PY "$drv" hang          "delta work:4 hang"
  $PY "$drv" busy_forever  "epsilon busyloop" --deadline 12
}
echo "### 3. tmux: send-keys + capture-pane + screen classifier"
run_matrix tmux_driver.py | tee "$OUT/tmux.jsonl"
echo "### 4. pseudo-terminal with pexpect"
run_matrix pty_driver.py | tee "$OUT/pty.jsonl"

echo "### 5. tmux hooks only (no screen reading): what can they tell apart?"
t() { tmux -L mock -f /dev/null "$@"; }
EV="$OUT/hooks.log"; : >"$EV"
t kill-server 2>/dev/null
t new-session -d -s keeper 'exec sleep 300'
t set-option -g remain-on-exit on; t set-option -g silence-action any
t set-hook -g pane-died "run-shell \"echo EXIT session=#{session_name} status=#{pane_dead_status} signal=#{pane_dead_signal} >> $EV\""
t set-hook -g alert-silence "run-shell \"echo SILENT session=#{session_name} >> $EV\""
for sc in "idle_ready:" "on_dialog:beta work:2 needs-permission" "hung:delta work:2 hang" "crashed:gamma work:2 crash"; do
  name=${sc%%:*}; task=${sc#*:}
  t new-session -d -s "$name" "MOCK_TRUST=0 exec python3 $MOCK"
  t set-option -w -t "$name" monitor-silence 3
  sleep 0.5; [ -n "$task" ] && { t send-keys -t "$name" -l "$task"; t send-keys -t "$name" Enter; }
done
sleep 9; sort "$EV" | uniq; t kill-server
