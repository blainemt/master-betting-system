"""D29_RINSER_NBA: $5 9-leg NBA parlay from Rinser post. Blaine 9:23 AM PT."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp
D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
LABEL = 'D29_RINSER_NBA'; STAKE = 5.0
ML = [('Hornets ML','KXNBAGAME-26DEC29ORLCHA-CHA'), ('Pacers ML','KXNBAGAME-26DEC29LACIND-IND'),
      ('Heat ML','KXNBAGAME-26DEC29MIADAL-MIA'), ('Spurs ML','KXNBAGAME-26DEC29SASMEM-SAS'),
      ('Thunder ML','KXNBAGAME-26DEC29MILOKC-OKC'), ('Trail Blazers ML','KXNBAGAME-26DEC29BKNPOR-POR'),
      ('76ers ML','KXNBAGAME-26DEC29PHISAC-PHI'), ('Rockets ML','KXNBAGAME-26DEC29HOULAL-HOU')]
t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 240)
legs = []; dropped = []; notes = []
for card, tk in ML:
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, tk)); m = (b or {}).get('market') or {}
    if m.get('status') not in ('active', 'open'):
        dropped.append(dict(card=card, reason='status %s' % m.get('status'))); continue
    legs.append(dict(card=card, ticker=tk, event_ticker=m['event_ticker'], side='yes', title=m.get('yes_sub_title'), side_ask=float(m['yes_ask_dollars'])))
# Bulls +5.5 -> NO on Atlanta wins by over 5.5 (ATL6), else nearest higher (safer) rung
s, b = t('GET', '%s/markets?event_ticker=KXNBASPREAD-26DEC29CHIATL&limit=200' % fp.TRADE)
ms = [m for m in (b or {}).get('markets', []) if m['ticker'].split('-')[-1].startswith('ATL') and m.get('status') in ('active','open')]
ex = [m for m in ms if abs(float(m['floor_strike']) - 5.5) < 1e-9]
if ex: m = ex[0]
else:
    c = [m for m in ms if float(m['floor_strike']) > 5.5]
    m = min(c, key=lambda m: float(m['floor_strike'])) if c else None
if m is None: dropped.append(dict(card='Bulls +5.5', reason='no rung'))
else:
    if abs(float(m['floor_strike']) - 5.5) > 1e-9: notes.append('Bulls +5.5 -> NO %s (%s)' % (m['ticker'], m.get('yes_sub_title')))
    legs.append(dict(card='Bulls +5.5', ticker=m['ticker'], event_ticker=m['event_ticker'], side='no', title='NO: ' + str(m.get('yes_sub_title')), side_ask=float(m['no_ask_dollars'])))
res = {'label': LABEL, 'legs': legs, 'stake': STAKE, 'target_multiple': 0.0, 'allow_under_target': True,
       'prebet_audit': {'verdict': 'skipped_user_directed_oneoff', 'receipt_path': None}}
fp.quote_rung_live(t, res, stake=STAKE, quote_wait_s=15.0, requote=True, requote_rounds=3, requote_time_cap_s=75.0, swap_candidates=None)
if res.get('_quoted'):
    fp.accept_quoted_rung(t, res, min_fill_ratio=0.0)
res['card_dropped'] = dropped; res['adjustments'] = notes
(D / ('result_%s.json' % LABEL)).write_text(json.dumps(res, indent=1, default=str))
print(json.dumps({k: res.get(k) for k in ('decision','placed','market_ticker','rfq_id','quote_multiple','balance_before','balance_after','api_check','collection_status','collection_error','rfq_error','collection_dropped','chosen_quote_summary','accept_status')}, default=str))
print('legs', len(res['legs']), 'dropped', dropped, 'notes', notes)
for l in res['legs']: print(' ', l['card'], l['ticker'], l['side'], l['side_ask'], l['title'])
for f in res.get('fills') or []:
    print('FILL', f.get('order_id'), f.get('count_fp'), f.get('yes_price_dollars'), f.get('fee_cost'), f.get('created_time'))
for o in res.get('orders') or []:
    print('ORDER', o.get('order_id'), o.get('status'), o.get('fill_count_fp'), o.get('taker_fill_cost_dollars'), o.get('taker_fees_dollars'))
print('chosen', json.dumps(res.get('chosen_quote')))
