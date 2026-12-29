#!/bin/bash
# Live-Game capture control. Usage: run.sh start|stop|status|ensure|join
# start/ensure: idempotent; starts a supervisor (restarts the logger if it dies) unless one is already alive.
# Paper only; never touches the recorder, master.db writes, or Kalshi.
cd /workspace/master-betting || exit 1
D=research/live_game/capture
SUP_PID=$D/supervisor.pid
LOG=$D/logs/capture_$(date +%Y-%m-%d).log
alive() { [ -s "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
case "$1" in
  start|ensure)
    if alive $SUP_PID; then echo "supervisor already running pid $(cat $SUP_PID)"; exit 0; fi
    mkdir -p $D/logs
    setsid nohup bash -c '
      echo $$ > '"$SUP_PID"'
      while true; do
        nice -n 10 python3 -u '"$D"'/capture_ingame.py >> '"$D"'/logs/capture_$(date +%Y-%m-%d).log 2>&1
        rc=$?
        [ -f '"$D"'/STOP ] && break
        sleep 20
      done
      rm -f '"$SUP_PID"'
    ' >/dev/null 2>&1 &
    sleep 2; echo "started supervisor pid $(cat $SUP_PID 2>/dev/null)";;
  stop)
    touch $D/STOP
    for f in $SUP_PID $D/capture.pid; do alive $f && kill "$(cat $f)" 2>/dev/null; done
    sleep 3; rm -f $D/STOP; echo stopped;;
  status)
    alive $SUP_PID && echo "supervisor pid $(cat $SUP_PID) alive" || echo "supervisor not running"
    alive $D/capture.pid && echo "logger pid $(cat $D/capture.pid) alive" || echo "logger not running"
    ls -la $D/*.jsonl 2>/dev/null | tail -3; tail -3 $D/logs/capture_$(date +%Y-%m-%d).log 2>/dev/null;;
  join)
    # source 1: master.db quotes (join_v1, unchanged). source 2 (added 2026-12-10): snapshots.db in-game SPREAD/TOTAL ladders
    # (join_ladder.py, read-only, bounded, idempotent, writes only joined_ladder/). A ladder-join failure never fails the cron run.
    nice -n 10 python3 $D/join_quotes.py "${@:2}"; rc=$?
    nice -n 10 python3 $D/join_ladder.py "${@:2}" || echo "join_ladder.py failed rc=$?"
    exit $rc;;
  *) echo "usage: $0 start|stop|status|ensure|join"; exit 2;;
esac
