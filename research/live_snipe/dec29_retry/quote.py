"""Quote only. usage: quote.py TICKET_JSON LABEL STAKE"""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe import fast_parlay_placer as fp
D = '/workspace/master-betting/research/live_snipe/dec29_retry/'
legs = json.load(open(sys.argv[1]))
label = sys.argv[2]; stake = float(sys.argv[3])
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 150)
fresh = []; bad = []
for l in legs:
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, l['ticker']))
    m = (b or {}).get('market') or {}
    ask = float(m['yes_ask_dollars'] if l['side'] == 'yes' else m['no_ask_dollars']) if m else None
    if m.get('status') not in ('active', 'open') or ask is None or ask < 0.90 - 1e-9:
        bad.append((l['ticker'], l['side'], m.get('status'), ask)); continue
    l = dict(l); l['side_ask'] = ask; fresh.append(l)
print('refreshed', len(fresh), 'bad', bad)
out = fp._open_rfq_round(t, fresh, stake=stake, quote_wait_s=8.0)
print(json.dumps({k: out.get(k) for k in ('rfq_id', 'market_ticker', 'collection_status', 'rfq_status', 'error', 'rfq_error', 'collection_error', 'collection_dropped')}, default=str)[:1500])
qs = []
for q in out.get('quotes') or []:
    nb = float(q.get('no_bid_dollars') or 0); n = float(q.get('no_contracts_fp') or 0)
    yes = round(1 - nb, 4)
    qs.append(dict(id=q.get('id'), yes_price=yes, contracts=n, cost=round(yes * n, 4), mult=round(1 / yes, 2) if yes else None))
qs.sort(key=lambda x: (-(x['mult'] or 0), -x['contracts']))
for q in qs: print(q)
json.dump(dict(label=label, stake=stake, legs=fresh, bad=bad, rfq=out, summary=qs), open(D + 'quote_%s.json' % label, 'w'), indent=1, default=str)
