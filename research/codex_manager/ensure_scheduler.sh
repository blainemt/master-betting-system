#!/usr/bin/env bash
# Restartable launcher for grader_scheduler.py. Safe to re-run. Does not touch forever2 or other daemons.
set -euo pipefail
D=/workspace/master-betting/research/codex_manager
mkdir -p "$D/logs"
if [[ -f $D/logs/grader_scheduler.pid ]] && kill -0 "$(cat $D/logs/grader_scheduler.pid)" 2>/dev/null; then
  echo "grader_scheduler already running pid=$(cat $D/logs/grader_scheduler.pid)"
  exit 0
fi
nohup python3 -u "$D/grader_scheduler.py" >> "$D/logs/grader_scheduler.nohup" 2>&1 &
echo "started grader_scheduler pid=$!"
