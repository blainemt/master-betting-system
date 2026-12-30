"""Quote-only top-up RFQ for a placed combo. usage: topup_generic.py RESULT_JSON STAKE OUT"""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe import fast_parlay_placer as fp
prev = json.load(open(sys.argv[1]))
STAKE = float(sys.argv[2])
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 120)
out = fp._open_rfq_round(t, prev['legs'], stake=STAKE, quote_wait_s=15.0)
qs = []
for q in out.get('quotes') or []:
    nb = float(q.get('no_bid_dollars') or 0); n = float(q.get('no_contracts_fp') or 0)
    yes = round(1 - nb, 4)
    qs.append(dict(id=q.get('id'), yes_price=yes, contracts=n, cost=round(yes * n, 4), mult=round(1 / yes, 1) if yes else None))
qs.sort(key=lambda x: (-x['mult'], -x['contracts']))
json.dump(dict(out=out, summary=qs, stake=STAKE), open(sys.argv[3], 'w'), indent=1, default=str)
print(json.dumps({k: out.get(k) for k in ('rfq_id', 'market_ticker', 'collection_status', 'rfq_status', 'error', 'rfq_error')}))
for q in qs: print(q)
