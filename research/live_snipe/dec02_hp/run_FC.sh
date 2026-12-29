#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
G='["MEMDET","DENPHI","CHABOS","ORLDAL","NYKMIL","LALNOP","BKNOKC","INDATL","TORSAS"]'
run() { # base tags posted minq excl
 base=$1; shift; t1=${base}a; t2=${base}b; posted=$1; minq=$2; excl=$3
 for rnd in 1 2 3 4; do
  python3 - $t1 $t2 <<'E'
import json,sys
sys.path.insert(0,'/tmp'); import kq
R=json.load(open('rfqs.json'))
for t in sys.argv[1:]:
    if t in R: kq.req('DELETE',f"/trade-api/v2/communications/rfqs/{R[t]['rfq']}")
E
  python3 pool.py >/dev/null
  python3 rfq.py "{\"$base\":{\"games\":$G,\"posted\":$posted,\"excl\":$excl}}" | grep -E "^$base" | cut -c1-70
  TICKBUF=0 MINQ=$minq python3 place.py --wait 3 $t1 $t2 2>&1 | tail -4 | cut -c1-500
  date
  ls placed_$t1.json placed_$t2.json 2>/dev/null && return
 done
}
run F "[1300,1700]" 850 '["E"]'
run C "[270,320]" 0 '["E","F","A","B"]'
python3 - <<'E'
import json,sys
sys.path.insert(0,'/tmp'); import kq
R=json.load(open('rfqs.json'))
for t in ('Fa','Fb','Ca','Cb'):
    if t in R: print('del',t,kq.req('DELETE',f"/trade-api/v2/communications/rfqs/{R[t]['rfq']}")[0])
E
echo ALLDONE
