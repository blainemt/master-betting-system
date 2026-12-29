#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec03_hp
export PLACER_ID=betplacer-q EXGAMES=UTAPOR,CLECHI AVOID_PENDING=1 ONLY=nba,nhl,cbb BINDING_FRESH_PULL=1 MAXPG=99 TICKBUF=0 EVMIN=0 MINPOSTED_FRAC=0.8 NHLMAXASK=0.895 MINLEAD=12
run(){ b=$1; export FLOOR=$2 TARGET=$3 POSTED=$4 SORT=$5 NMIN=8 NMAX=70 MODEL_FLOOR=$2 TARGET_MULT=$3
  echo "=== $b floor $2 target $3 posted $4 $(date +%T)"
  python3 build5.py ${b}a > build_${b}.log 2>&1; grep -E "^${b}a |RFQ|too few|below|GUARD|fail" build_${b}.log | cut -c1-400
  grep -q "^RFQ" build_${b}.log || return
  timeout 300 python3 place2.py --wait 100 ${b}a > place_${b}.log 2>&1; grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh" place_${b}.log | cut -c1-700; tail -1 place_${b}.log | cut -c1-300
  [ -f placed_${b}a.json ] || touch skip_${b}.flag
}
python3 refresh_asks.py
run GC 0.80 50 100 cheap
python3 refresh_asks.py
run GD 0.75 250 500 cheap
python3 refresh_asks.py
run GE 0.75 1000 2000 cheap
python3 refresh_asks.py
run GF 0.70 100 200 cheap
python3 refresh_asks.py
run GG 0.70 1000 2000 cheap
echo ALLDONE $(date +%T)
