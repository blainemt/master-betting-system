#!/usr/bin/env bash
# One-shot: wait for the in-flight round's REPORT (or its codex child to exit),
# then replace the SIGSTOPped supervisor so the next round uses the current
# supervisor.sh write_prompt. Never starts a second copy while the old one holds the lock.
set -u
D=/workspace/master-betting/research/model_continuous
cd /workspace/master-betting || exit 1
log() { echo "$(date '+%F %T %Z') $*" >> "$D/supervisor.log"; }

old=${1:-149400}
round=${2:-22}
child=${3:-}

log "reload helper: wait for round $round REPORT or child $child; then replace stopped supervisor $old"

for i in $(seq 1 240); do
  if [ -s "$D/round_$round/REPORT.md" ]; then
    log "reload helper: round $round REPORT.md present"
    break
  fi
  rpid=$(cat "$D/round_$round/pid" 2>/dev/null | tr -dc '0-9')
  if [ -n "${rpid:-}" ] && ! kill -0 "$rpid" 2>/dev/null; then
    log "reload helper: round $round child $rpid exited without REPORT yet; waiting a bit more"
    sleep 15
    [ -s "$D/round_$round/REPORT.md" ] && break
    log "reload helper: still no REPORT; will replace supervisor anyway so the next attempt uses the new prompt"
    break
  fi
  sleep 15
done

if kill -0 "$old" 2>/dev/null; then
  # Process is SIGSTOPped; TERM may not take until CONT. CONT then TERM, then KILL if needed.
  kill -CONT "$old" 2>/dev/null || true
  sleep 1
  kill -TERM "$old" 2>/dev/null || true
  for i in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$old" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$old" 2>/dev/null; then
    kill -KILL "$old" 2>/dev/null || true
    sleep 1
  fi
  log "reload helper: replaced stopped supervisor $old"
fi

# Clear stale pid if it still points at the dead process, then start exactly one new supervisor.
sp=$(cat "$D/supervisor.pid" 2>/dev/null | tr -dc '0-9')
if [ -n "${sp:-}" ] && ! kill -0 "$sp" 2>/dev/null; then
  : # watchdog/supervisor will rewrite pid after taking the lock
fi

if pgrep -f "bash $D/supervisor[.]sh" >/dev/null; then
  log "reload helper: a supervisor is still alive; not starting another"
  exit 0
fi

nohup setsid bash "$D/supervisor.sh" >> "$D/supervisor.log" 2>&1 < /dev/null &
for i in 1 2 3 4 5 6 7 8 9 10 12 15; do
  sleep 1
  sp=$(cat "$D/supervisor.pid" 2>/dev/null | tr -dc '0-9')
  if [ -n "${sp:-}" ] && kill -0 "$sp" 2>/dev/null; then
    log "reload helper: new supervisor pid $sp (loads current write_prompt)"
    exit 0
  fi
done
log "reload helper: new supervisor did not publish a live pid"
exit 1
