#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec03_hp
export PLACER_ID=betplacer-q EXGAMES= MINTIP_PT=15:15 AVOID_PENDING=1 ONLY=nba,nhl,cbb BINDING_FRESH_PULL=1 MAXPG=99 TICKBUF=0 EVMIN=0 MINPOSTED_FRAC=0.8 NHLMAXASK=0.895 MINLEAD=12 REUSE=1
run(){ b=$1; export FLOOR=$2 TARGET=$3 POSTED=$4 SORT=$5 NMIN=8 NMAX=70 MODEL_FLOOR=$2 TARGET_MULT=$3
  echo "=== $b floor $2 target $3 posted $4 $(date +%T)"
  python3 build5.py ${b}a > build_${b}.log 2>&1; grep -E "^${b}a |RFQ|too few|below|GUARD|fail" build_${b}.log | cut -c1-400
  grep -q "^RFQ" build_${b}.log || return
  timeout 300 python3 place2.py --wait 100 ${b}a > place_${b}.log 2>&1; grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh" place_${b}.log | cut -c1-700; tail -1 place_${b}.log | cut -c1-300
  [ -f placed_${b}a.json ] || touch skip_${b}.flag
}
for spec in "IA 0.75 1000 1200" "IB 0.80 100 135" "IC 0.80 250 330" "ID 0.80 500 620" "IE 0.80 1000 1000" "IF 0.85 50 70" "IG 0.85 100 135" "IH 0.85 500 560" "II 0.85 1000 1000" "IJ 0.85 250 330"; do
  set -- $spec; python3 refresh_asks.py > /dev/null; run $1 $2 $3 $4 cheap
done
echo ALLDONE $(date +%T)
