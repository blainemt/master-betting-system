#!/bin/bash
# One-time manual tickets authorized by Blaine Nov 9 8:59 PM PT [pt915u] ($1 each, 50x/100x/150x), Nov 10 PT games only (t916u).
set -uo pipefail
N=/workspace/master-betting/research/live_snipe/nov10
K3=/workspace/master-betting/research/live_snipe/nov2/k3
REFRESH=/workspace/master-betting/research/live_snipe/nov4/refresh_keep.py
run_one(){
  local tag=$1 minm=$2
  local file="$N/chosen_${tag}.json"
  python3 "$REFRESH" "$file" > "$N/go_${tag}.log" 2>&1
  (cd "$K3" && AB_CC=9700 python3 place_ab.py "$file" "NOV10_${tag}" "$minm" x) >> "$N/go_${tag}.log" 2>&1
  echo DONE >> "$N/go_${tag}.log"
}
run_one A50 56
sleep 70
run_one B100 106.5
echo ALLDONE > "$N/go_place.done"
