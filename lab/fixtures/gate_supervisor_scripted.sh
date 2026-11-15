#!/usr/bin/env bash
Q=/home/agent/lab-work/e16/q
declare -A R
R[1]="APPROVED. Proceed with stage 1 only, then come back for the next gate."
R[2]="CHANGE: do not search the repository. Read only this one file: /c/Users/s7and/repo/experiment/lab/drivers/codex_appserver_steer.py (the act() function near line 60). Nothing else."
R[3]="CHANGE: write the answer in Traditional Chinese, and also name the precondition parameter that must match the running turn."
for n in 1 2 3 4 5 6; do
  until [ -f $Q/req.$n ]; do sleep 0.3; [ -f $Q/stop ] && exit 0; done
  sleep 3
  printf '%s\n' "${R[$n]:-APPROVED.}" > $Q/rep.$n.tmp && mv $Q/rep.$n.tmp $Q/rep.$n
  echo "$(date +%T) SUPERVISOR -> gate $n: ${R[$n]:-APPROVED.}" >> $Q/timeline.log
done
