"""D29_RINSER_CBB_90FLOOR: $5.00, each Rinser card pick swapped to the alt line closest to 90% that is still >= 90%. Blaine 9:40 AM PT."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp
from scripts import requote_loop as rq
D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
LABEL = 'D29_RINSER_CBB_90FLOOR'; STAKE = 5.00
src = json.load(open(D / 'floor90_legs.json'))
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 200)
legs = []; dropped = list(src['dropped'])
for o in src['legs']:
    p = o['pick']
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, p['ticker']))
    m = (b or {}).get('market') or {}
    if m.get('status') not in ('active', 'open'):
        dropped.append(dict(card=o['card'], reason='market status %s' % m.get('status'))); continue
    ask = float(m['yes_ask_dollars'] if p['side'] == 'yes' else m['no_ask_dollars'])
    if ask < 0.90 - 1e-9:
        dropped.append(dict(card=o['card'], reason='side ask fell to %.2f < 0.90 at refresh' % ask)); continue
    legs.append(dict(card=o['card'], ticker=p['ticker'], event_ticker=m['event_ticker'], side=p['side'], game=o['game'],
                     title=p['desc'], side_ask=ask))
games = [l['game'] for l in legs]
assert len(games) == len(set(games))
assert all(l['side_ask'] >= 0.90 - 1e-9 for l in legs), 'leg under 90%'
print('PRECHECK legs', len(legs), 'min', min(l['side_ask'] for l in legs), 'dropped', dropped)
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

def build_log_receipt(result, chosen):
    from scripts.leg_tags import tag_logged_row, build_rinser_receipt
    return tag_logged_row(build_rinser_receipt(result, chosen))


def build_combo_row(receipt):
    from scripts.leg_tags import build_rinser_combo_row, tag_logged_row
    return tag_logged_row(build_rinser_combo_row(
        receipt, placer='research/live_snipe/dec29_rinser/place_90floor.py'))


from scripts.leg_tags import write_rinser_logs as _write_rinser_logs
try:
    _log_receipt = build_log_receipt(res, best)
    res = _log_receipt
    _log_row = build_combo_row(_log_receipt) if res.get('placed') else None
    _write_rinser_logs(res, _log_row, directory=D)
except Exception as _log_exc:
    print('logging failed: %s: %s' % (type(_log_exc).__name__, _log_exc))
    (D / ('result_%s.json' % LABEL)).write_text(json.dumps(res, indent=1, default=str))
