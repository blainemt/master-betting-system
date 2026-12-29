#!/bin/bash
# Idempotent keep-alive for the live tracker web app. Safe to run any time (daily routine, after a box restart).
#  - starts server.py if :8815 isn't answering
#  - only with --tunnel or TRACKER_TUNNEL=1: (re)starts the cloudflared quick tunnel if it is dead or its URL no longer reaches the app (runs in background; trycloudflare may 429 for a while)
#  - makes sure the supervisor loop is running
# Prints the current phone URL. Never touches :8787, the recorder, stall_watchdog or forever2.sh.
cd "$(dirname "$0")"; PORT=${TRACKER_PORT:-8815}; S=$(cat .secret)
up() { curl -s -m 5 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/t/$S/status" | grep -q 200; }
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
up || ./restart.sh server
if [ "$TRACKER_TUNNEL" = 1 ] || [ "$1" = --tunnel ]; then
  ok=0
  if alive tunnel.pid && grep -q '^https' tunnel_url.txt 2>/dev/null; then
    code=$(curl -s -m 10 -o /dev/null -w '%{http_code}' "$(cat tunnel_url.txt)status"); [ "$code" = 200 ] && ok=1
  fi
  if [ $ok = 0 ] && ! pgrep -f "restart.sh tunnel" >/dev/null; then
    nohup ./restart.sh tunnel >> tunnel_restart.log 2>&1 < /dev/null &
  fi
fi
if ! alive supervisor.pid; then
  nohup ./supervise.sh >> supervisor.log 2>&1 < /dev/null & echo $! > supervisor.pid
fi
cat tunnel_url.txt 2>/dev/null
