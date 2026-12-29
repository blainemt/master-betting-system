#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec03_hp
export PLACER_ID=betplacer-q EXGAMES=UTAPOR AVOID_PENDING=1 ONLY=nhl,cbb MAXPG=99 TICKBUF=0 EVMIN=0 MINPOSTED_FRAC=0.8 NHLMAXASK=0.895
run(){ b=$1; export FLOOR=$2 TARGET=$3 POSTED=$4 SORT=$5 NMIN=8 NMAX=70 MODEL_FLOOR=$2 TARGET_MULT=$3
  echo "=== $b floor $2 target $3 posted $4 $(date +%T)"
  python3 build5.py ${b}a > build_${b}.log 2>&1; grep -E "^${b}a |RFQ|too few|below|GUARD|fail" build_${b}.log | cut -c1-400
  grep -q "^RFQ" build_${b}.log || return
  timeout 300 python3 place2.py --wait 100 ${b}a > place_${b}.log 2>&1; grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh" place_${b}.log | cut -c1-700; tail -1 place_${b}.log | cut -c1-300
  [ -f placed_${b}a.json ] || touch skip_${b}.flag
}
run QY 0.80 50 100 gate
run QZ 0.80 100 250 gate
run QG 0.80 250 600 gate
run QH 0.75 250 500 gate
run QJ 0.75 750 1500 gate
run QK 0.70 1000 2000 gate
echo ALLDONE $(date +%T)
