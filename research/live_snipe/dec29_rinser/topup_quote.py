"""Top-up quote only (no accept): first ticket filled $2.14 of the requested $3 because the best maker capped at 10,000 contracts."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp
D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
STAKE = float(sys.argv[1])
prev = json.load(open(D / 'result_D29_RINSER_CBB.json'))
legs = prev['legs']
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 120)
out = fp._open_rfq_round(t, legs, stake=STAKE, quote_wait_s=15.0)
qs = []
for q in out.get('quotes') or []:
    nb = float(q.get('no_bid_dollars') or 0); n = float(q.get('no_contracts_fp') or 0)
    yes = round(1 - nb, 4)
    qs.append(dict(id=q.get('id'), yes_price=yes, contracts=n, cost=round(yes * n, 4), mult=round(1 / yes, 1) if yes else None))
qs.sort(key=lambda x: -x['mult'])
json.dump(dict(out=out, summary=qs, stake=STAKE), open(D / ('topup_quote_%s.json' % str(STAKE).replace('.', 'p')), 'w'), indent=1, default=str)
print(json.dumps({k: out.get(k) for k in ('rfq_id', 'market_ticker', 'collection_status', 'rfq_status', 'error', 'rfq_error', 'collection_error')}))
for q in qs: print(q)
