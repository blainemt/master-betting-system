#!/bin/bash
# usage: go.sh TAG LO FLOOR QMIN AMIN BUILDER
TAG=$1;LO=$2;FL=$3;Q=$4;A=$5;B=$6;K=/workspace/master-betting/research/live_snipe/nov2/k3
for i in 1 2 3 4 5; do
  python3 -c "import json,sys;G=json.load(open('$K/placed.json'));sys.exit(0 if '$TAG' in G else 1)" && { echo PLACED; break; }
  timeout 120 python3 live_cands.py >/dev/null 2>&1; timeout 60 python3 gl_cands.py >/dev/null 2>&1
  python3 $B $LO chosen_$TAG.json $Q $A | head -1
  python3 -c "
import json;d=json.load(open('chosen_$TAG.json'))
for c in d['legs']: c['p']=max(c['p'],c['ask_now']+0.01) if c['player'].startswith('GAME') else c['p']
json.dump(d,open('chosen_$TAG.json','w'))"
  (cd $K && AB_CC=${CC:-13900} timeout 150 python3 place_live.py /workspace/master-betting/research/live_snipe/nov2/live/chosen_$TAG.json $TAG $FL $LO 2>&1 | tail -3)
done
