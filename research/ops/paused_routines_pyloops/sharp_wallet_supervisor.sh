#!/usr/bin/env bash
# Zero-Grok supervisor for "Polymarket Sharp-Wallet Live Monitor" (paused Grok routine).
# Runs research/discovery/sharp_traders/monitor_sharp_trades.py --once every 10 min. Research only; no orders.
cd /workspace/master-betting/research/discovery/sharp_traders || exit 1
D=/workspace/master-betting/research/ops/paused_routines_pyloops
exec 7>"$D/sharp_wallet.lock"; flock -n 7 || exit 0
echo $$ > "$D/sharp_wallet_supervisor.pid"
while true; do
  if [ -f "$D/sharp_wallet.log" ] && [ "$(stat -c %s "$D/sharp_wallet.log")" -gt 1000000 ]; then mv -f "$D/sharp_wallet.log" "$D/sharp_wallet.log.1"; fi
  echo "$(date '+%F %T %Z') run" >> "$D/sharp_wallet.log"
  nice -n 15 timeout 600 python3 monitor_sharp_trades.py --once >> "$D/sharp_wallet.log" 2>&1 7>&-
  echo "$(date '+%F %T %Z') rc=$?" >> "$D/sharp_wallet.log"
  sleep 600
done
