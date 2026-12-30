#!/usr/bin/env bash
# One-command boot recovery for the whole research fleet. Idempotent: never double-starts.
# 1) runs one supervisor boot cycle, which starts only registered daemons that are NOT running
#    (low-RAM guard holds non-critical starts; backoff prevents crash-loop thrash)
# 2) starts the fleet supervisor shell loop if it is not already running
# Usage: bash /workspace/master-betting/research/ops/start_all.sh [--dry-run]
set -u
cd /workspace/master-betting || exit 1
D=research/ops/fleet_runtime
mkdir -p "$D"
if [ "${1:-}" = "--dry-run" ]; then
  python3 -S research/ops/fleet_supervisor.py --once --dry-run
  exit $?
fi
python3 -S research/ops/fleet_supervisor.py --boot
if pgrep -f 'research/ops/run_fleet_supervisor.sh' >/dev/null 2>&1; then
  echo "fleet supervisor already running (shell pid $(cat $D/shell_supervisor.pid 2>/dev/null))"
else
  setsid nohup bash research/ops/run_fleet_supervisor.sh >/dev/null 2>&1 &
  sleep 2
  echo "fleet supervisor started (shell pid $(cat $D/shell_supervisor.pid 2>/dev/null))"
fi
echo "health: research/ops/FLEET_HEALTH.md"

# Dec 28: pre-ladder forecast refresher (3:45 AM / 2:55 PM PT)
pgrep -f "ensure_forecasts.py --loop" >/dev/null || (cd /workspace/master-betting && nohup nice -n 10 python3 research/live_snipe/ensure_forecasts.py --loop >> logs/ensure_forecasts.log 2>&1 &)
