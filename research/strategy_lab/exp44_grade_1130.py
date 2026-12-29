#!/usr/bin/env python3
"""Exp 44 step A: grade tonight's (2026-11-30) real combos A14/BIG44 legs and the Exp 39 EXP21 SHADOW capture
(54 pregame NBA 3PT rung>=5 legs). Read-only public Kalshi GET /markets/{ticker}. No auth, no orders. PAPER ONLY."""
import json, time, requests, os, datetime
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '../../data/real_bets')
API = 'https://api.elections.kalshi.com/trade-api/v2/markets/'
def get(t):
    for k in range(8):
        r = requests.get(API + t, timeout=30)
        if r.status_code != 429: break
        time.sleep(2 * (k + 1))
    r.raise_for_status(); m = r.json()['market']
    return dict(ticker=t, status=m.get('status'), result=m.get('result'), yes_bid=m.get('yes_bid_dollars'), yes_ask=m.get('yes_ask_dollars'),
                close_time=m.get('close_time'), title=m.get('title'), yes_sub=m.get('yes_sub_title'))
out = dict(run_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), combos={}, shadow={})
for tag, f in [('A14', 'kalshi_nov30_safe90stack_14leg_2AGXALVUO.json'), ('BIG44', 'kalshi_nov30_big44_44leg_5BYATTPC2.json')]:
    d = json.load(open(os.path.join(R, f))); legs = []
    for L in d['legs']:
        t = L.get('ticker') or L.get('market_ticker'); side = (L.get('side') or 'yes').lower()
        g = get(t); g['side'] = side; g['model_p'] = L.get('model_p') or L.get('p_model'); g['ask'] = L.get('live_ask'); g['game'] = L.get('game')
        g['won'] = None if g['result'] not in ('yes', 'no') else (g['result'] == side); legs.append(g); time.sleep(0.25)
    out['combos'][tag] = dict(file=f, n=len(legs), won=sum(1 for g in legs if g['won'] is True), lost=sum(1 for g in legs if g['won'] is False),
                              pending=sum(1 for g in legs if g['won'] is None), legs=legs)
    print(tag, out['combos'][tag]['n'], 'W', out['combos'][tag]['won'], 'L', out['combos'][tag]['lost'], 'pend', out['combos'][tag]['pending'])
sh = json.load(open(os.path.join(H, 'exp39_cache/shadow_nba3pt_2026-11-30.json')))
excl = ('WSHCHA', 'CHAWSH', 'DENDET', 'DETDEN')
rows = [r for r in sh['rows'] if (r['rung'] or 0) >= 5 and not any(e in r['ticker'] for e in excl)]
res = []
for r in rows:
    g = get(r['ticker']); g.update(no_ask_at_capture=r['no_ask'], yes_ask_at_capture=r['yes_ask']); res.append(g); time.sleep(0.25)
out['shadow'] = dict(n=len(res), rows=res)
print('shadow n', len(res), 'final', sum(1 for g in res if g['result'] in ('yes', 'no')))
json.dump(out, open(os.path.join(H, 'exp44_cache/grades_2026-11-30.json'), 'w'), indent=1)
