#!/bin/bash
# Restart the read-only live tracker web app and/or its public quick tunnel.
# Usage: ./restart.sh [server|tunnel|all]   (default all). Prints the phone URL (also saved in tunnel_url.txt).
cd "$(dirname "$0")"; PORT=${TRACKER_PORT:-8815}; WHAT=${1:-all}
killpid() { [ -f "$1" ] && kill "$(cat "$1")" 2>/dev/null; rm -f "$1"; }
if [ "$WHAT" = server ] || [ "$WHAT" = all ]; then
  killpid server.pid; sleep 1
  TRACKER_PORT=$PORT nohup python3 server.py >> server.log 2>&1 < /dev/null &
  echo $! > server.pid; sleep 1; echo "server pid $(cat server.pid) on 127.0.0.1:$PORT"
fi
if [ "$WHAT" = tunnel ] || [ "$WHAT" = all ]; then
  killpid tunnel.pid; sleep 1
  for try in 1 2 3 4 5 6 7 8 9 10; do          # trycloudflare sometimes rate-limits (429); retry
    : > tunnel.log
    nohup /home/box/.local/bin/cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:$PORT >> tunnel.log 2>&1 < /dev/null &
    echo $! > tunnel.pid
    for i in $(seq 1 20); do U=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' tunnel.log | head -1); [ -n "$U" ] && break; sleep 1; done
    [ -n "$U" ] && grep -q "Registered tunnel connection" tunnel.log 2>/dev/null || sleep 6
    if [ -n "$U" ] && grep -q "Registered tunnel connection" tunnel.log; then break; fi
    killpid tunnel.pid; U=; sleep 180
  done
  [ -z "$U" ] && { echo "tunnel failed (see tunnel.log)"; rm -f tunnel_url.txt; exit 1; }
  echo "$U/t/$(cat .secret)/" > tunnel_url.txt
  echo "tunnel pid $(cat tunnel.pid)"; cat tunnel_url.txt
fi
