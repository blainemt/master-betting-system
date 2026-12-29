#!/bin/bash
# Bet Placer Dec 3 ladder run (Q tags). one RFQ per ticket, one accept, guards in build5/place2.
cd /workspace/master-betting/research/live_snipe/dec03_hp
export PLACER_ID=betplacer-q EXGAMES=UTAPOR AVOID_PENDING=1 ONLY=nhl,cbb MAXPG=99 TICKBUF=0 EVMIN=0
run(){ # base floor target posted sort nmin nmax
  b=$1; export FLOOR=$2 TARGET=$3 POSTED=$4 SORT=$5 NMIN=${6:-2} NMAX=${7:-70} MODEL_FLOOR=$2 TARGET_MULT=$3
  echo "=== $b floor $2 target $3 posted $4 sort $5 $(date +%T)"
  python3 build5.py ${b}a 2>&1 | grep -E "^${b}a |RFQ|too few|GUARD|fail" | cut -c1-400 || return
  grep -q "\"${b}a\"" rfqs.json || return
  timeout 300 python3 place2.py --wait 90 ${b}a 2>&1 | grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh|cands" | tail -3 | cut -c1-900
}


run QC 0.80 500 1000 cheap
run QD 0.80 250 500 cheap
run QE 0.80 100 200 cheap
run QF 0.80 50 100 cheap
run QG 0.75 750 1500 cheap
run QH 0.75 250 500 cheap
run QI 0.75 100 200 cheap
run QJ 0.70 1000 2000 cheap
run QK 0.70 500 1000 cheap
run QL 0.70 50 100 cheap
echo ALLDONE $(date +%T)
