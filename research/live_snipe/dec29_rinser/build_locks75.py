import json, sys
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
import kq
D = '/workspace/master-betting/research/live_snipe/dec29_rinser/'
src = json.load(open(D + 'legs.json'))
LOCKS = ["Virginia ML","Oklahoma State ML","Houston -17.5","Cincinnati -10.5","Brown ML","South Carolina ML","Rutgers -10.5","Maryland ML","Georgia ML","Tennessee -10.5","Baylor -15.5","Villanova ML","Texas -15.5","Colorado ML","Iowa State -10.5","Kansas -17.5","Kansas State ML","Minnesota -10.5","TCU ML","Northwestern ML","Texas A&M -17.5","Michigan State ML","Vanderbilt -20.5","Murray State ML","Arkansas ML","Iowa ML","Auburn -13.5","Utah State ML","ASU ML","Boise State ML","UC Irvine ML","Alabama -10.5","Utah ML","Nevada ML","Saint Marys ML","UCLA ML"]
by = {l['card']: l for l in src['legs']}
missing = [c for c in LOCKS if c not in by]
assert not missing, missing

def get(t):
    s, b = kq.req('GET', '/trade-api/v2/markets/' + t)
    return (b or {}).get('market') if s == 200 else None

def markets(event):
    ms = []; cur = ''
    while True:
        s, b = kq.req('GET', '/trade-api/v2/markets?event_ticker=%s&limit=200' % event + (('&cursor=' + cur) if cur else ''))
        ms += (b or {}).get('markets', []); cur = (b or {}).get('cursor')
        if not cur: break
    return ms

out = []; dropped = []
for card in LOCKS:
    l = by[card]; game = l['game']
    if game == 'UVACLEM':
        dropped.append(dict(card=card, reason='game already started/finished')); continue
    if l['ticker'].startswith('KXNCAAMBGAME-'):
        m = get(l['ticker'])
        if not m or m.get('status') not in ('active', 'open'):
            dropped.append(dict(card=card, reason='market status %s' % (m or {}).get('status'))); continue
        out.append(dict(card=card, team=m.get('yes_sub_title'), line='ML', ticker=l['ticker'], event_ticker=m['event_ticker'], side='yes',
                        price=float(m['yes_ask_dollars']), desc=m.get('yes_sub_title') + ' wins', game=game, kind='ML'))
        continue
    # spread: favorite spread, YES on the picked team
    assert l['side'] == 'yes', card
    team = l['ticker'].split('-')[-1].rstrip('0123456789')
    cands = []
    for m in markets('KXNCAAMBSPREAD-26DEC29' + game):
        if m.get('status') not in ('active', 'open'): continue
        code = m['ticker'].split('-')[-1].rstrip('0123456789')
        if code == team:
            cands.append(dict(ticker=m['ticker'], side='yes', price=float(m['yes_ask_dollars']), desc=m.get('yes_sub_title'), strike=float(m['floor_strike'])))
    ok = [c for c in cands if c['price'] >= 0.75 - 1e-9]
    if ok:
        # least safe rung that still clears 75%: highest strike (hardest) among those >= 75
        pick = max(ok, key=lambda c: (c['strike'], -c['price']))
        if pick['price'] < 0.75: raise SystemExit('floor violated')
        m = get(pick['ticker'])
        out.append(dict(card=card, team=pick['desc'].split(' wins')[0], line='-%s' % pick['strike'], ticker=pick['ticker'], event_ticker=m['event_ticker'], side='yes',
                        price=pick['price'], desc=pick['desc'], game=game, kind='spread',
                        cands=sorted([(c['strike'], c['price']) for c in cands])))
        continue
    # fallback ML
    ml = get('KXNCAAMBGAME-26DEC29%s-%s' % (game, team))
    if ml and ml.get('status') in ('active', 'open') and float(ml['yes_ask_dollars']) >= 0.75:
        out.append(dict(card=card, team=ml.get('yes_sub_title'), line='ML', ticker=ml['ticker'], event_ticker=ml['event_ticker'], side='yes',
                        price=float(ml['yes_ask_dollars']), desc=ml.get('yes_sub_title') + ' wins', game=game, kind='ML_fallback'))
    else:
        dropped.append(dict(card=card, reason='no spread rung >=75% and ML <75%'))
games = [o['game'] for o in out]
assert len(games) == len(set(games))
json.dump(dict(legs=out, dropped=dropped), open(D + 'locks75_legs.json', 'w'), indent=1)
for o in out:
    print('%-20s -> %-34s %-4s %.2f | %s' % (o['card'], o['ticker'], o['side'], o['price'], o['desc']))
    if 'cands' in o: print('      rungs', o['cands'])
print('legs', len(out), 'dropped', dropped)
