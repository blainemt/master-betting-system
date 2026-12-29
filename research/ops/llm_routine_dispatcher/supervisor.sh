#!/usr/bin/env bash
# Supervisor for the GB-174 zero-Grok LLM-routine dispatcher. Restarts it if it dies. Single instance via flock.
# Start: cd /workspace/master-betting && setsid nohup bash research/ops/llm_routine_dispatcher/supervisor.sh >/dev/null 2>&1 &
cd /workspace/master-betting || exit 1
D=research/ops/llm_routine_dispatcher
mkdir -p "$D"
exec 7>"$D/supervisor.lock"
flock -n 7 || exit 0
echo $$ > "$D/supervisor.pid"
while true; do
  nice -n 15 python3 -u "$D/llm_routine_dispatcher.py" --loop >> "$D/loop.out" 2>&1 7>&-
  echo "$(date '+%F %T %Z') dispatcher exited rc=$?; restarting in 60s" >> "$D/dispatcher.log"
  sleep 60
done
