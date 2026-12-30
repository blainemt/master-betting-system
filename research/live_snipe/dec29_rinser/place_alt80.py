"""D29_RINSER_CBB_ALT80: $5, each Rinser card pick swapped to the Kalshi alt line nearest 80%. Blaine 9:22 AM PT."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp
D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
LABEL = 'D29_RINSER_CBB_ALT80'; STAKE = 5.0
src = json.load(open(D / 'alt80_legs.json'))
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 240)
legs = []; dropped = list(src['dropped'])
for o in src['legs']:
    p = o['pick']
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, p['ticker']))
    m = (b or {}).get('market') or {}
    if m.get('status') not in ('active', 'open'):
        dropped.append(dict(card=o['card'], reason='market status %s' % m.get('status'))); continue
    legs.append(dict(card=o['card'], ticker=p['ticker'], event_ticker=m['event_ticker'], side=p['side'], game=o['game'],
                     title=p['desc'], side_ask=float(m['yes_ask_dollars'] if p['side'] == 'yes' else m['no_ask_dollars']), alt80_kind=p['kind']))
games = [l['game'] for l in legs]
assert len(games) == len(set(games))
res = {'label': LABEL, 'legs': legs, 'stake': STAKE, 'target_multiple': 0.0, 'allow_under_target': True,
       'prebet_audit': {'verdict': 'skipped_user_directed_oneoff', 'receipt_path': None}}
fp.quote_rung_live(t, res, stake=STAKE, quote_wait_s=15.0, requote=True, requote_rounds=3, requote_time_cap_s=75.0, swap_candidates=None)
if res.get('_quoted'):
    fp.accept_quoted_rung(t, res, min_fill_ratio=0.0)
res['card_dropped'] = dropped
(D / ('result_%s.json' % LABEL)).write_text(json.dumps(res, indent=1, default=str))
print(json.dumps({k: res.get(k) for k in ('decision','placed','market_ticker','rfq_id','quote_multiple','balance_before','balance_after','api_check','collection_status','collection_error','rfq_error','collection_dropped','chosen_quote_summary','accept_status')}, default=str))
print('legs used', len(res['legs']), 'dropped', dropped, 'avg', round(sum(l['side_ask'] for l in res['legs'])/len(res['legs']), 4))
for f in res.get('fills') or []:
    print('FILL', f.get('order_id'), f.get('count_fp'), f.get('yes_price_dollars'), f.get('fee_cost'), f.get('created_time'))
for o in res.get('orders') or []:
    print('ORDER', o.get('order_id'), o.get('status'), o.get('fill_count_fp'), o.get('taker_fill_cost_dollars'), o.get('taker_fees_dollars'))
qs = []
for q in res.get('quotes') or []:
    nb = float(q.get('no_bid_dollars') or 0); n = float(q.get('no_contracts_fp') or 0)
    qs.append((round(1-nb, 4), n, round((1-nb)*n, 4)))
print('quotes', sorted(qs))
