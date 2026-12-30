"""D29_RINSER_CBB_ML: $3 on all ML legs of the Rinser card PLUS the three plus-spread legs (Bryant +2.5, Long Island +41.5, Evansville +7.5). Blaine 9:14/9:20 AM PT."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp

D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
LABEL = 'D29_RINSER_CBB_ML'
STAKE = 3.0
DROP_GAMES = {'UVACLEM'}
PLUS = {'Bryant +2.5', 'Long Island +41.5', 'Evansville +7.5'}

src = json.load(open(D / 'legs.json'))
sel = [l for l in src['legs'] if l['ticker'].startswith('KXNCAAMBGAME-') or l['card'] in PLUS]
legs = [l for l in sel if l['game'] not in DROP_GAMES]
dropped = [dict(card=l['card'], reason='game already started') for l in sel if l['game'] in DROP_GAMES]

t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 240)
fresh = []
for l in legs:
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, l['ticker']))
    m = (b or {}).get('market') or {}
    if m.get('status') not in ('active', 'open'):
        dropped.append(dict(card=l['card'], reason='market status %s' % m.get('status'))); continue
    l = dict(l); l['side_ask'] = float(m['yes_ask_dollars'] if l['side'] == 'yes' else m['no_ask_dollars']); fresh.append(l)
legs = fresh
games = [l['game'] for l in legs]
assert len(games) == len(set(games))

res = {'label': LABEL, 'legs': legs, 'stake': STAKE, 'target_multiple': 0.0, 'allow_under_target': True,
       'prebet_audit': {'verdict': 'skipped_user_directed_oneoff', 'receipt_path': None}}
fp.quote_rung_live(t, res, stake=STAKE, quote_wait_s=15.0, requote=True, requote_rounds=3,
                   requote_time_cap_s=75.0, swap_candidates=None)
if res.get('_quoted'):
    fp.accept_quoted_rung(t, res, min_fill_ratio=0.0)
res['card_dropped'] = dropped
out = D / ('result_%s.json' % LABEL)
out.write_text(json.dumps(res, indent=1, default=str))
print(json.dumps({k: res.get(k) for k in ('decision','placed','market_ticker','rfq_id','quote_multiple','balance_before','balance_after','api_check','collection_status','collection_error','rfq_error','collection_dropped','requote_attempts','chosen_quote_summary','accept_status')}, default=str, indent=1))
print('legs used', len(res['legs']), 'dropped', dropped)
for f in res.get('fills') or []:
    print('FILL', f.get('order_id'), f.get('count_fp'), f.get('yes_price_dollars'), f.get('fee_cost'), f.get('created_time'))
for o in res.get('orders') or []:
    print('ORDER', o.get('order_id'), o.get('status'), o.get('fill_count_fp'), o.get('taker_fill_cost_dollars'), o.get('taker_fees_dollars'))
qs = []
for q in res.get('quotes') or []:
    nb = float(q.get('no_bid_dollars') or 0); n = float(q.get('no_contracts_fp') or 0)
    qs.append((round(1-nb, 4), n, round((1-nb)*n, 4)))
print('quotes', sorted(qs))
for l in res['legs']: print(' ', l['card'], l['ticker'], l['side'], l['side_ask'])
