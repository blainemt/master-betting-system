#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec03_hp
export PLACER_ID=betplacer-q EXGAMES= MINTIP_PT=15:55 AVOID_PENDING=1 ONLY=nba,nhl,cbb BINDING_FRESH_PULL=1 MAXPG=999 TICKBUF=0 EVMIN=0 MINPOSTED_FRAC=0.8 NHLMAXASK=0.895 MINLEAD=12 REUSE=1
run(){ b=$1; export FLOOR=$2 TARGET=$3 POSTED=$4 SORT=cheap NMIN=8 NMAX=150 MODEL_FLOOR=$2 TARGET_MULT=$3
  now=$(date +%H%M); echo "=== $b floor $2 target $3 posted $4 $(date +%T)"
  if [ "$now" -ge 1555 ]; then echo "STOP $b past 15:55"; return; fi
  python3 refresh_asks.py > /dev/null
  python3 build5.py ${b}a > build_${b}.log 2>&1; grep -E "^${b}a |RFQ|too few|below|GUARD|fail|Assertion|Error" build_${b}.log | cut -c1-330
  grep -q "^RFQ" build_${b}.log || return
  timeout 75 python3 place2.py --wait 40 ${b}a > place_${b}.log 2>&1
  grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh" place_${b}.log | cut -c1-700
  grep -E "cands" place_${b}.log | tail -1 | cut -c1-420
  [ -f placed_${b}a.json ] || { python3 del_rfq.py ${b}a; touch skip_${b}.flag; }
}
for spec in "LA 0.75 1000 3000" "LB 0.80 1000 3000" "LC 0.80 500 1500" "LD 0.80 250 750" "LE 0.85 100 300" "LF 0.85 250 750" "LG 0.85 500 1500" "LH 0.85 1000 3000"; do
  set -- $spec; run $1 $2 $3 $4
done
echo ALLDONE $(date +%T)
