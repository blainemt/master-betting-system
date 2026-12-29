#!/bin/bash
# Place four speculative alt tickets authorized by Blaine [pt834u]+[pt835u].
# $2 each, MIN_MULT = target. One-time exception to 3/day cap.
set -euo pipefail
N=/workspace/master-betting/research/live_snipe/nov5/spec_alts
K3=/workspace/master-betting/research/live_snipe/nov2/k3
cd "$N"
run(){
  local tag=$1 file=$2 minm=$3
  if [ ! -s "$file" ]; then echo "MISSING $file"; return 1; fi
  if [ -f "$file.blocked.json" ] || [[ "$file" == *.blocked.json ]]; then echo "BLOCKED $file"; return 1; fi
  python3 "$N/../nov4/refresh_keep.py" "$file" > "go_${tag}.log" 2>&1 || true
  # refresh_keep path: nov4/refresh_keep.py - may need copy
  (
    cd "$K3"
    AB_CC=20000 AB_RATIO=0.70 python3 place_ab.py "$file" "NOV5_${tag}" "$minm" x
  ) >> "go_${tag}.log" 2>&1
  echo DONE >> "go_${tag}.log"
  sleep 65
}
# Prefer refresh from nov4
REFRESH=/workspace/master-betting/research/live_snipe/nov4/refresh_keep.py
run_one(){
  local tag=$1 minm=$2
  local file="$N/chosen_${tag}.json"
  if [ ! -s "$file" ]; then echo "MISSING $file"; return 1; fi
  python3 "$REFRESH" "$file" > "$N/go_${tag}.log" 2>&1 || true
  (cd "$K3" && AB_CC=20000 AB_RATIO=0.70 python3 place_ab.py "$file" "NOV5_${tag}" "$minm" x) >> "$N/go_${tag}.log" 2>&1
  echo DONE >> "$N/go_${tag}.log"
  sleep 65
}
run_one X100 100
run_one X250 250
run_one X500 500
run_one X1000 1000
echo ALLDONE > "$N/go_place.done"
