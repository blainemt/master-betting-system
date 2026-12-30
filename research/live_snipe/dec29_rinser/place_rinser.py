"""One-off: Blaine's explicit Dec 29 8:59 AM PT request to put $3 on TheRinser_ CBB parlay.
Reuses fast_parlay_placer RFQ internals (collection -> RFQ -> best quote -> accept -> verify -> log)."""
import json, sys, time
sys.path.insert(0, '/workspace/master-betting')
from pathlib import Path
from research.live_snipe import fast_parlay_placer as fp

D = Path('/workspace/master-betting/research/live_snipe/dec29_rinser')
LABEL = sys.argv[1] if len(sys.argv) > 1 else 'D29_RINSER_CBB'
STAKE = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
DROP_GAMES = {'UVACLEM'}  # Virginia ML: game in progress (ESPN 9:08 AM PT, Clemson 13-10)

src = json.load(open(D / 'legs.json'))
legs = [l for l in src['legs'] if l['game'] not in DROP_GAMES]
dropped = [dict(card=l['card'], reason='game already started (in progress at 9:08 AM PT)') for l in src['legs'] if l['game'] in DROP_GAMES]

t = fp.Transport(fp.default_req(), allow_writes=True, deadline=time.monotonic() + 240)
# fresh refresh of every leg
fresh = []
for l in legs:
    s, b = t('GET', '%s/markets/%s' % (fp.TRADE, l['ticker']))
    m = (b or {}).get('market') or {}
    if m.get('status') not in ('active', 'open'):
        dropped.append(dict(card=l['card'], reason='market status %s' % m.get('status'))); continue
    l = dict(l)
    l['side_ask'] = float(m['yes_ask_dollars'] if l['side'] == 'yes' else m['no_ask_dollars'])
    fresh.append(l)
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
res['card_adjustments'] = src['notes']
res['oneoff_note'] = 'Blaine explicit one-off request Dec 29 8:59 AM PT: $3 on TheRinser_ CBB parlay (exception to no-CBB rule)'
out = D / ('result_%s.json' % LABEL)
out.write_text(json.dumps(res, indent=1, default=str))
if res.get('placed'):
    lg = fp.log_fill(res, combos_path=None, real_bets_dir=None, slate_date='2026-12-29')
    res['log'] = lg
    out.write_text(json.dumps(res, indent=1, default=str))
print(json.dumps({k: res.get(k) for k in ('decision','placed','market_ticker','rfq_id','quote_multiple','balance_before','balance_after','api_check','collection_status','collection_error','rfq_error','collection_dropped','requote_attempts','chosen_quote_summary','n_legs','log')}, default=str, indent=1))
print('legs used', len(res['legs']), 'dropped', dropped)
