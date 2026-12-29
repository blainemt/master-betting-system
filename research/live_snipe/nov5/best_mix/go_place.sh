#!/bin/bash
# Three new best-mix tickets authorized Blaine [pt842u]. $1.50 each. Extra today only.
set -euo pipefail
N=/workspace/master-betting/research/live_snipe/nov5/best_mix
K3=/workspace/master-betting/research/live_snipe/nov2/k3
REFRESH=/workspace/master-betting/research/live_snipe/nov4/refresh_keep.py
run_one(){
  local tag=$1 minm=$2
  local file="$N/chosen_${tag}.json"
  [ -s "$file" ] || { echo MISSING "$file"; return 1; }
  python3 "$REFRESH" "$file" > "$N/go_${tag}.log" 2>&1 || true
  (cd "$K3" && AB_CC=13900 AB_RATIO=0.70 AB_MINS=30 python3 place_ab.py "$file" "NOV5_${tag}" "$minm" x) >> "$N/go_${tag}.log" 2>&1
  echo DONE >> "$N/go_${tag}.log"
  sleep 65
}
run_one B100 100
run_one B250 250
run_one B500 500
echo ALLDONE > "$N/go_place.done"
