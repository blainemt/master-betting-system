#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec03_hp
export PLACER_ID=betplacer-q EXGAMES= MINTIP_PT=15:15 AVOID_PENDING=1 ONLY=nba,nhl,cbb BINDING_FRESH_PULL=1 MAXPG=99 TICKBUF=0 EVMIN=0 MINPOSTED_FRAC=0.8 NHLMAXASK=0.895 MINLEAD=12 REUSE=1
# Stop starting new RFQs at 15:43 PT; no accepts after 15:45 PT (first pro tips 16:00).
run(){ b=$1; export FLOOR=$2 TARGET=$3 POSTED=$4 SORT=$5 NMIN=8 NMAX=70 MODEL_FLOOR=$2 TARGET_MULT=$3
  now=$(date +%H%M)
  echo "=== $b floor $2 target $3 posted $4 $(date +%T) clock=$now"
  if [ "$now" -ge 1543 ]; then echo "STOP $b: past 15:43 PT, not starting a new RFQ"; return; fi
  python3 refresh_asks.py > /dev/null
  python3 build5.py ${b}a > build_${b}.log 2>&1; grep -E "^${b}a |RFQ|too few|below|GUARD|fail|Assertion" build_${b}.log | cut -c1-420
  grep -q "^RFQ" build_${b}.log || return
  now=$(date +%H%M)
  if [ "$now" -ge 1545 ]; then echo "STOP $b: past 15:45 PT, deleting unaccepted RFQ"; python3 del_rfq.py ${b}a; touch skip_${b}.flag; return; fi
  timeout 110 python3 place2.py --wait 90 ${b}a > place_${b}.log 2>&1
  grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh|ACCEPT|cands" place_${b}.log | cut -c1-750
  tail -1 place_${b}.log | cut -c1-300
  if [ ! -f placed_${b}a.json ]; then
    python3 del_rfq.py ${b}a
    touch skip_${b}.flag
  fi
}
# Fillability order: closest historical quotes first, then remaining buildable cells; 250/85 last (posted now under 80% of target).
for spec in "KA 0.85 100 135" "KB 0.80 250 330" "KC 0.80 500 620" "KD 0.75 1000 1500" "KE 0.80 1000 1500" "KF 0.85 250 200"; do
  set -- $spec
  now=$(date +%H%M)
  [ "$now" -ge 1543 ] && echo "STOP loop at $now" && break
  run $1 $2 $3 $4 cheap
done
echo ALLDONE $(date +%T)
