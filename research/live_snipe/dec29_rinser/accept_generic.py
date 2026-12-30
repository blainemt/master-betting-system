"""Accept a quoted top-up. usage: accept_generic.py MARKET RFQ QUOTE OUT"""
import sys, json, time
sys.path.insert(0, '/workspace/master-betting/research/live_snipe'); import kq
mt, rid, qid, outp = sys.argv[1:5]
s, b = kq.req('GET', '/trade-api/v2/communications/quotes?rfq_id=%s&limit=100' % rid)
print('quote', [(q.get('status'), q.get('no_bid_dollars'), q.get('no_contracts_fp')) for q in b.get('quotes') or [] if q.get('id') == qid])
s, b = kq.req('GET', '/trade-api/v2/portfolio/fills?ticker=%s&limit=50' % mt)
n_before = len(b.get('fills') or [])
s, b = kq.req('GET', '/trade-api/v2/portfolio/balance'); before = b.get('balance_dollars'); print('before', before)
import sys as _sys
_sys.path.insert(0, '/workspace/master-betting')
from research.live_snipe.mandatory_model_gate import require_all_legs as _gate
_gs, _gb = kq.req('GET', '/trade-api/v2/markets/%s' % mt)
_gate(((_gb or {}).get('market') or {}).get('mve_selected_legs') or [], floor=float(globals().get('MODEL_GATE_FLOOR', 0.90)), ticket=str(globals().get('LABEL', '')), path=__file__, allow_trade_refresh=True)
s, b = kq.req('PUT', '/trade-api/v2/communications/rfqs/%s/quotes/%s/accept' % (rid, qid), {'accepted_side': 'no'})
acc = s
print('accept', s, json.dumps(b)[:300])
fills = []
for i in range(8):
    time.sleep(1.5)
    s, b = kq.req('GET', '/trade-api/v2/portfolio/fills?ticker=%s&limit=50' % mt)
    fills = b.get('fills') or []
    if len(fills) > n_before: break
s, b = kq.req('GET', '/trade-api/v2/portfolio/orders?ticker=%s&limit=20' % mt); orders = b.get('orders') or []
s, b = kq.req('GET', '/trade-api/v2/portfolio/balance'); after = b.get('balance_dollars')
s, b = kq.req('GET', '/trade-api/v2/portfolio/positions?ticker=%s' % mt); pos = b
print('after', after, 'fills', len(fills), 'before_count', n_before)
for f in fills: print('FILL', f.get('order_id'), f.get('count_fp'), f.get('yes_price_dollars'), f.get('fee_cost'), f.get('created_time'))
for o in orders: print('ORDER', o.get('order_id'), o.get('status'), o.get('fill_count_fp'), o.get('taker_fill_cost_dollars'), o.get('taker_fees_dollars'))
print('POS', json.dumps(pos.get('market_positions')))
json.dump(dict(rfq_id=rid, quote_id=qid, accept_status=acc, balance_before=before, balance_after=after, fills=fills, orders=orders, positions=pos), open(outp, 'w'), indent=1, default=str)
