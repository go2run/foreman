#!/usr/bin/env bash
# Worker side of a stage gate: gate.sh "<stage>: <what I am about to do>"
# Blocks until the supervisor answers (file reply), prints the answer. Works from any agent CLI.
D="${GATE_DIR:-$HOME/lab-work/e16/q}"; mkdir -p "$D"
n=$(( $(ls "$D" | grep -c '^req\.') + 1 ))
printf '%s\n' "$*" > "$D/req.$n.tmp" && mv "$D/req.$n.tmp" "$D/req.$n"
echo "$(date +%T) GATE $n ASK: $*" >> "$D/timeline.log"
for _ in $(seq 1 "${GATE_TIMEOUT:-240}"); do
  if [ -f "$D/rep.$n" ]; then echo "$(date +%T) GATE $n ANSWERED" >> "$D/timeline.log"; cat "$D/rep.$n"; exit 0; fi
  sleep 0.5
done
echo "NO SUPERVISOR REPLY. Stop here and report that you are blocked."; exit 3
