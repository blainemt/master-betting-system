#!/bin/bash
# Paper-only forward logger loop (nohup). One pass at start, then every INTERVAL seconds (default 2h: catches rows before tip; >= daily).
# Never touches any live process. Stop it with: kill $(cat research/codex_manager/matchup_forward/forward_logger.pid)
cd "$(dirname "$0")" || exit 1
INTERVAL=${INTERVAL:-7200}
while true; do
  nice -n 15 ionice -c3 python3 forward_logger.py >> forward_logger.log 2>&1
  sleep "$INTERVAL"
done
