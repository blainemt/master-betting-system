#!/bin/bash
set -euo pipefail
N=/workspace/master-betting/research/live_snipe/nov5/today_only
K3=/workspace/master-betting/research/live_snipe/nov2/k3
REFRESH=/workspace/master-betting/research/live_snipe/nov4/refresh_keep.py
# AB_CC=13900 => MAX_STAKE $1.50 including fees path
run_one(){
  local tag=$1 minm=$2
  local file="$N/chosen_${tag}.json"
  [ -s "$file" ] || { echo MISSING_OR_BLOCKED "$tag"; return 1; }
  python3 "$REFRESH" "$file" > "$N/go_${tag}.log" 2>&1 || true
  (cd "$K3" && AB_CC=13900 AB_RATIO=0.70 AB_MINS=30 python3 place_ab.py "$file" "NOV5_${tag}" "$minm" x) >> "$N/go_${tag}.log" 2>&1
  echo DONE >> "$N/go_${tag}.log"
  sleep 65
}
run_one T100 100
run_one T250 250
run_one T500 500
echo ALLDONE > "$N/go_place.done"
