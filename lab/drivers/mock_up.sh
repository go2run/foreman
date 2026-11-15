#!/usr/bin/env bash
# start (or restart) the mock model server: mock_up.sh LOGFILE [STEPS] [SLEEP]
L=/c/Users/s7and/repo/experiment/lab
if [ -f /tmp/mock_responses.pid ]; then kill "$(cat /tmp/mock_responses.pid)" 2>/dev/null; sleep 0.3; fi
: > "$1"
nohup python3 -I "$L/fixtures/mock_responses.py" 18080 "$1" "${2:-5}" "${3:-4}" >/tmp/mock_responses.out 2>&1 &
echo $! > /tmp/mock_responses.pid
sleep 0.7
curl -s --noproxy '*' http://127.0.0.1:18080/v1/models
echo
