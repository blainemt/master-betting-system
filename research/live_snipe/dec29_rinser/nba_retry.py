"""Retry D29_RINSER_NBA: open RFQ, poll briefly, accept best quote immediately (previous accept failed: quote expired)."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp
from scripts import requote_loop as rq
D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
prev = json.load(open(D / 'result_D29_RINSER_NBA.json'))
legs = prev['legs']
STAKE = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 120)
s, b = t('GET', '%s/portfolio/fills?limit=5' % fp.TRADE)
print('recent fills', [(f['ticker'], f['created_time']) for f in (b.get('fills') or [])][:3])
s, b = t('GET', '%s/portfolio/balance' % fp.TRADE); before = b.get('balance_dollars'); print('before', before)
# refresh legs
for l in legs:
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, l['ticker'])); m = b.get('market') or {}
    print(l['card'], m.get('status'), m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars'])
    assert m.get('status') in ('active', 'open')
out = fp._open_rfq_round(t, legs, stake=STAKE, quote_wait_s=6.0)
rid = out.get('rfq_id'); mt = out.get('market_ticker')
print('rfq', rid, mt, out.get('error'), out.get('rfq_error'))
qs = out.get('quotes') or []
fair = rq.posted_multiplier(legs)
best = rq.best_quote(qs, fair)
if not best:
    print('no quotes'); sys.exit(1)
q = best['quote']; qid = q.get('id')
nb = float(q['no_bid_dollars'])
print('best', qid, 'yes', round(1-nb, 4), 'contracts', q.get('no_contracts_fp'), 'mult', round(best['fill_mult'], 3), 'nquotes', len(qs))
import sys as _sys
_sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe.mandatory_model_gate import require_all_legs as _gate
_gate(legs, floor=float(globals().get('MODEL_GATE_FLOOR', 0.90)), ticket=str(globals().get('LABEL', '')), path=__file__, allow_trade_refresh=True)
s, b = t('PUT', '%s/communications/rfqs/%s/quotes/%s/accept' % (fp.TRADE, rid, qid), {'accepted_side': 'no'})
print('accept', s, json.dumps(b)[:300])
fills = []
for i in range(8):
    time.sleep(1.5)
    s, b = t('GET', '%s/portfolio/fills?ticker=%s&limit=50' % (fp.TRADE, mt))
    fills = b.get('fills') or []
    if fills: break
s, b = t('GET', '%s/portfolio/orders?ticker=%s&limit=20' % (fp.TRADE, mt)); orders = b.get('orders') or []
s, b = t('GET', '%s/portfolio/balance' % fp.TRADE); after = b.get('balance_dollars')
s, b = t('GET', '%s/markets/%s' % (fp.TRADE, mt)); sel = ((b or {}).get('market') or {}).get('mve_selected_legs') or []
print('after', after, 'fills', len(fills), 'combo legs', len(sel))
for f in fills: print('FILL', f.get('order_id'), f.get('count_fp'), f.get('yes_price_dollars'), f.get('fee_cost'), f.get('created_time'))
for o in orders: print('ORDER', o.get('order_id'), o.get('status'), o.get('fill_count_fp'), o.get('taker_fill_cost_dollars'), o.get('taker_fees_dollars'))
json.dump(dict(rfq_id=rid, market_ticker=mt, quote_id=qid, chosen_quote=q, quotes=qs, accept_status=s, balance_before=before, balance_after=after,
               fills=fills, orders=orders, legs=legs, combo_legs=sel, stake=STAKE), open(D / ('nba_retry_%s.json' % str(STAKE).replace('.','p')), 'w'), indent=1, default=str)
