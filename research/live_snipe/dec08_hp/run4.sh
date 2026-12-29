#!/bin/bash
# usage: run4.sh BASE FLOOR TARGET "POSTED1 POSTED2 ..."   (one ticket per base; variants a,b,c.. requote with different posted sizes)
cd /workspace/master-betting/research/live_snipe/dec08_hp
export PLACER_ID=betplacer-dec08 ONLY=${ONLY:-nhl,cbb} EXGAMES=${EXGAMES:-} MINTIP_PT=${MINTIP_PT:-00:00} AVOID_PENDING=1 BINDING_FRESH_PULL=1 MAXPG=999 TICKBUF=0 EVMIN=0 MINPOSTED_FRAC=${MINPOSTED_FRAC:-0.8} NHLMAXASK=0.895 MINLEAD=12 REUSE=${REUSE:-1} UNDER_TARGET_OK=${UNDER_TARGET_OK:-0} UNBET_FLOOR=${UNBET_FLOOR:-1.0} SORT=${SORT:-cheap} NMIN=${NMIN:-4} NMAX=${NMAX:-40} MAXSHARE=${MAXSHARE:-4}
b=$1; export FLOOR=$2 TARGET=$3 MODEL_FLOOR=$2 TARGET_MULT=$3
i=0
for P in $4; do
  v=$(echo abcdefghijklmnop | cut -c$((i+1))); i=$((i+1)); t=${b}$v
  ls placed_${b}*.json >/dev/null 2>&1 && { echo "$b already filled"; exit 0; }
  echo "=== $t floor $2 target $3 posted $P $(date +%T)"
  python3 refresh_asks.py > /dev/null
  POSTED=$P python3 build5.py $t > build_$t.log 2>&1; grep -E "^${t} |RFQ|too few|below|GUARD|fail|Assertion|Error" build_$t.log | cut -c1-330
  grep -q "^RFQ" build_$t.log || continue
  timeout 130 python3 place2.py --wait 90 $t > place_$t.log 2>&1
  grep -E "FILLED|GUARD|RECHECK|NO FILL|no fresh|Traceback|effective_n_bets" place_$t.log | cut -c1-900
  grep -E "cands" place_$t.log | tail -1 | cut -c1-500
  [ -f placed_$t.json ] && { echo "FILLED $t"; exit 0; }
  python3 del_rfq.py $t
done
touch skip_${b}.flag; echo "NOFILL $b $(date +%T)"
