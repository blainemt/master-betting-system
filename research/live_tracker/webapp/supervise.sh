#!/bin/bash
# Background loop (started by ensure_up.sh): every 2 min re-run ensure_up.sh so a dead server/tunnel comes back by itself.
cd "$(dirname "$0")"
while true; do sleep 120; ./ensure_up.sh >> supervisor.log 2>&1 < /dev/null; done
