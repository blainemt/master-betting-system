#!/usr/bin/env bash
# One-shot watchdog for research/model_continuous/supervisor.sh.
# Run every 30 minutes. Idempotent: starts the supervisor only if its PID is
# dead (or missing) and no other copy holds the lock. Prints a status summary.
# Command: bash /workspace/master-betting/research/model_continuous/watchdog.sh
set -u

export PATH="/home/box/.local/bin:/usr/local/bin:${PATH:-/usr/bin}"
REPO=/workspace/master-betting
D=$REPO/research/model_continuous
cd "$REPO" || exit 1
mkdir -p "$D"
WLOG=$D/watchdog.log

pid_alive() {
  local p=$1
  [ -n "${p:-}" ] && kill -0 "$p" 2>/dev/null
}

recorded_pid() { cat "$D/supervisor.pid" 2>/dev/null | tr -dc '0-9'; }

supervisor_pids() {
  pgrep -f "bash $D/supervisor[.]sh" 2>/dev/null || \
  pgrep -f "bash research/model_continuous/supervisor[.]sh" 2>/dev/null || true
}

supervisor_alive() {
  local p
  p=$(recorded_pid)
  if pid_alive "$p"; then return 0; fi
  [ -n "$(supervisor_pids)" ]
}

start_supervisor() {
  nohup setsid bash "$D/supervisor.sh" >> "$D/supervisor.log" 2>&1 < /dev/null &
  # Do not overwrite supervisor.pid here; supervisor.sh writes it after taking the lock.
  local i p
  for i in 1 2 3 4 5 6 7 8 9 10 12 15; do
    sleep 1
    p=$(recorded_pid)
    if pid_alive "$p"; then
      echo "$p"
      return 0
    fi
  done
  echo ""
  return 1
}

action="ok"
if supervisor_alive; then
  action="already_running"
else
  if newpid=$(start_supervisor); then
    action="restarted pid=$newpid"
    echo "$(date '+%F %T %Z') supervisor was dead; started pid $newpid" >> "$WLOG"
  else
    action="restart_failed"
    echo "$(date '+%F %T %Z') supervisor was dead; start did not publish a live pid" >> "$WLOG"
  fi
fi

# Status summary
sp=$(recorded_pid)
if pid_alive "$sp"; then
  alive="yes (pid $sp)"
elif [ -n "$(supervisor_pids)" ]; then
  alive="yes (pid file stale; process $(supervisor_pids | tr '\n' ' '))"
else
  alive="no"
fi

last=$(ls -d "$D"/round_* 2>/dev/null | sed 's/.*round_//' | sort -n | tail -1)
current="none"
if [ -n "${last:-}" ]; then
  rpid=$(cat "$D/round_$last/pid" 2>/dev/null | tr -dc '0-9')
  if [ -s "$D/round_$last/REPORT.md" ]; then
    current="round $last complete; next start will be $((last + 1))"
  elif pid_alive "$rpid"; then
    current="round $last running (codex pid $rpid)"
  else
    current="round $last (no REPORT.md yet; child not running)"
  fi
fi

echo "=== model_continuous watchdog $(date '+%F %T %Z') ==="
echo "action: $action"
echo "supervisor alive: $alive"
echo "current round: $current"
echo "last verdicts:"
found=0
for n in $(ls -d "$D"/round_* 2>/dev/null | sed 's/.*round_//' | sort -n | tail -5); do
  if [ -s "$D/round_$n/REPORT.md" ]; then
    v=$(grep -E '^VERDICT_SUMMARY:' "$D/round_$n/REPORT.md" | tail -1 || true)
    echo "  round $n: ${v:-"(REPORT.md present, no VERDICT_SUMMARY line)"}"
    found=1
  fi
done
if [ "$found" -eq 0 ]; then
  echo "  (none yet)"
fi
echo "$(date '+%F %T %Z') alive=$alive current=$current action=$action" >> "$WLOG"
