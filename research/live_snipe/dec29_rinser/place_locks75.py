"""D29_RINSER_LOCKS75: $5 on Rinser CBB lock (lock emoji) picks; spreads moved to least-safe alt rung still >= 75%. Blaine 10:04 AM PT."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp
from scripts import requote_loop as rq
D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
LABEL = 'D29_RINSER_LOCKS75'; STAKE = 5.00
src = json.load(open(D / 'locks75_legs.json'))
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 200)
legs = []; dropped = list(src['dropped']); problems = []
for o in src['legs']:
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, o['ticker']))
    m = (b or {}).get('market') or {}
    if m.get('status') not in ('active', 'open'):
        dropped.append(dict(card=o['card'], reason='market status %s' % m.get('status'))); continue
    ask = float(m['yes_ask_dollars'] if o['side'] == 'yes' else m['no_ask_dollars'])
    if o['kind'] != 'ML' and ask < 0.75 - 1e-9:
        problems.append((o['card'], o['ticker'], ask))
    legs.append(dict(card=o['card'], team=o['team'], line=o['line'], ticker=o['ticker'], event_ticker=m['event_ticker'], side=o['side'],
                     title=o['desc'], side_ask=ask, game=o['game'], kind=o['kind']))
if problems:
    print('SPREAD BELOW 75 AT REFRESH', problems); sys.exit(2)
games = [l['game'] for l in legs]
assert len(games) == len(set(games))
print('PRECHECK legs', len(legs), 'spread min', min(l['side_ask'] for l in legs if l['kind'] != 'ML'), 'dropped', dropped)
s, b = t('GET', '%s/portfolio/balance' % fp.TRADE); before = b.get('balance_dollars'); print('before', before)
out = fp._open_rfq_round(t, legs, stake=STAKE, quote_wait_s=7.0)
rid = out.get('rfq_id'); mt = out.get('market_ticker')
print('rfq', rid, mt, out.get('collection_status'), out.get('error'), out.get('rfq_error'), 'collection_dropped', out.get('collection_dropped'))
legs_used = out.get('legs') or legs
qs = out.get('quotes') or []
best = rq.best_quote(qs, rq.posted_multiplier(legs_used))
res = dict(label=LABEL, legs=legs_used, stake=STAKE, rfq_id=rid, market_ticker=mt, quotes=qs, balance_before=before, card_dropped=dropped)
if best:
    q = best['quote']; qid = q.get('id')
    print('best', qid, 'no_bid', q.get('no_bid_dollars'), 'contracts', q.get('no_contracts_fp'), 'mult', round(best['fill_mult'], 3), 'nquotes', len(qs))
    import sys as _sys
    _sys.path.insert(0, '/workspace/master-betting')
    from research.live_snipe.mandatory_model_gate import require_all_legs as _gate
    _gate(legs_used, floor=float(globals().get('MODEL_GATE_FLOOR', 0.90)), ticket=str(globals().get('LABEL', '')), path=__file__, allow_trade_refresh=True)
    s, b = t('PUT', '%s/communications/rfqs/%s/quotes/%s/accept' % (fp.TRADE, rid, qid), {'accepted_side': 'no'})
    print('accept', s, json.dumps(b)[:300])
    res.update(chosen_quote=q, accept_status=s, accept_body=b)
    fills = []
    for i in range(8):
        time.sleep(1.5)
        s, b = t('GET', '%s/portfolio/fills?ticker=%s&limit=50' % (fp.TRADE, mt))
        fills = b.get('fills') or []
        if fills: break
    s, b = t('GET', '%s/portfolio/orders?ticker=%s&limit=20' % (fp.TRADE, mt)); orders = b.get('orders') or []
    s, b = t('GET', '%s/portfolio/balance' % fp.TRADE); after = b.get('balance_dollars')
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, mt)); sel = ((b or {}).get('market') or {}).get('mve_selected_legs') or []
    res.update(fills=fills, orders=orders, balance_after=after, placed=len(fills) > 0, api_check={'fills': len(fills), 'combo_legs': len(sel)}, combo_selected=sel)
    print('after', after, 'fills', len(fills), 'combo legs', len(sel))
    for f in fills: print('FILL', f.get('order_id'), f.get('count_fp'), f.get('yes_price_dollars'), f.get('fee_cost'), f.get('created_time'))
    for o in orders: print('ORDER', o.get('order_id'), o.get('status'), o.get('fill_count_fp'), o.get('taker_fill_cost_dollars'), o.get('taker_fees_dollars'))
else:
    print('no quotes')
for q in qs:
    nb = float(q.get('no_bid_dollars') or 0); n = float(q.get('no_contracts_fp') or 0)
    print('Q', q.get('id'), round(1-nb, 4), n, round((1-nb)*n, 4))
(D / ('result_%s.json' % LABEL)).write_text(json.dumps(res, indent=1, default=str))
