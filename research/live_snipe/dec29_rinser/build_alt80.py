import json, sys
sys.path.insert(0, '/workspace/master-betting/research/live_snipe')
import kq
src = json.load(open('/workspace/master-betting/research/live_snipe/dec29_rinser/legs.json'))
DROP = {'UVACLEM'}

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
for l in src['legs']:
    game = l['game']
    if game in DROP:
        dropped.append(dict(card=l['card'], reason='game already started')); continue
    # picked team code
    if l['ticker'].startswith('KXNCAAMBGAME-'):
        team = l['ticker'].split('-')[-1]
    else:
        # spread leg: favorite -> team is the spread team; dog -> team is the other team
        code = l['ticker'].split('-')[-1].rstrip('0123456789')
        if l['side'] == 'yes':
            team = code
        else:
            gm = [m['ticker'].split('-')[-1] for m in markets('KXNCAAMBGAME-26DEC29' + game)]
            team = [c for c in gm if c != code][0]
    ml = get('KXNCAAMBGAME-26DEC29%s-%s' % (game, team))
    cands = []
    if ml and ml.get('status') in ('active', 'open'):
        cands.append(dict(kind='ML', ticker=ml['ticker'], side='yes', price=float(ml['yes_ask_dollars']), desc=ml.get('yes_sub_title') + ' wins', team=team))
    for m in markets('KXNCAAMBSPREAD-26DEC29' + game):
        if m.get('status') not in ('active', 'open'): continue
        code = m['ticker'].split('-')[-1].rstrip('0123456789')
        if code == team:
            cands.append(dict(kind='fav_spread', ticker=m['ticker'], side='yes', price=float(m['yes_ask_dollars']), desc=m.get('yes_sub_title'), team=team, strike=m.get('floor_strike')))
        else:
            cands.append(dict(kind='dog_spread', ticker=m['ticker'], side='no', price=float(m['no_ask_dollars']), desc='NO: ' + str(m.get('yes_sub_title')), team=team, strike=m.get('floor_strike')))
    band = [c for c in cands if 0.78 <= c['price'] <= 0.85]
    if band:
        pick = min(band, key=lambda c: (abs(c['price'] - 0.80), -c['price'])); rule = 'band_78_85'
    else:
        pick = min(cands, key=lambda c: (abs(c['price'] - 0.80), -c['price'])); rule = 'closest_to_80'
    out.append(dict(card=l['card'], game=game, team=team, pick=pick, rule=rule, n_cands=len(cands),
                    cands=sorted([(c['kind'], c['ticker'].split('-')[-1], c['side'], c['price']) for c in cands], key=lambda x: x[3])))
json.dump(dict(legs=out, dropped=dropped), open('/workspace/master-betting/research/live_snipe/dec29_rinser/alt80_legs.json', 'w'), indent=1)
for o in out:
    p = o['pick']
    print('%-22s %-5s -> %-10s %-4s %.2f | %s | %s' % (o['card'], o['team'], p['ticker'].split('-')[-1], p['side'], p['price'], p['kind'], p['desc']))
print('legs', len(out), 'dropped', dropped)
print('avg', sum(o['pick']['price'] for o in out) / len(out))
