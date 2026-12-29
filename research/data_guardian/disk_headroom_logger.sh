#!/bin/bash
# Read-only: logs free space of / and presence of data/*.box-store-snap-* every minute for 24h.
OUT=/workspace/master-betting/research/data_guardian/disk_headroom_2026-12-01.csv
[ -f "$OUT" ] || echo "ts_pt,avail_bytes,used_pct,snap_present,snap_names,snap_bytes" > "$OUT"
END=$(( $(date +%s) + 86400 ))
while [ $(date +%s) -lt $END ]; do
  read -r avail pct <<<"$(df -B1 --output=avail,pcent / | tail -1)"
  snaps=$(ls -d /workspace/master-betting/data/*.box-store-snap-* 2>/dev/null)
  if [ -n "$snaps" ]; then n=$(echo "$snaps" | xargs -n1 basename | paste -sd'|'); sz=$(du -sb $snaps 2>/dev/null | awk '{s+=$1}END{print s}'); p=1; else n=""; sz=0; p=0; fi
  echo "$(date '+%F %T'),$avail,${pct//%/},$p,$n,$sz" >> "$OUT"
  sleep 60
done
