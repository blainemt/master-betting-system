import json, re, collections, unicodedata
D = '/workspace/master-betting/research/live_snipe/dec29_retry/'
pool = json.load(open(D + 'pool_markets.json'))

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', s)
    return re.sub(r'[^a-z]', '', s)

injured = {}
for sp in ['nba', 'nhl']:
    d = json.load(open(D + 'inj_%s.json' % sp))
    for t in d.get('injuries', []):
        for i in t.get('injuries', []):
            st = i.get('status') or ''
            if st in ('Out', 'Doubtful', 'Questionable', 'Day-To-Day', 'Injured Reserve', 'Game Time Decision') or 'day' in st.lower():
                nm = (i.get('athlete') or {}).get('displayName')
                if nm: injured[norm(nm)] = st

morning = set()
for lab in ['50X','100X','250X','500X','1000X']:
    r = json.load(open('/workspace/master-betting/data/real_bets/2026-12-29_D29_OPEN_%s.json' % lab))
    for l in r.get('legs') or []:
        morning.add((l.get('ticker') or l.get('market_ticker'), l.get('side')))

def game_of(ev):
    # event like KXNBAPTSPROT-26DEC29LACIND -> 26DEC29LACIND
    return ev.split('-')[1]

legs = []
skipped_inj = 0
for series, ms in pool.items():
    sport = 'NCAAB' if 'NCAAMB' in series else ('NBA' if 'NBA' in series else 'NHL')
    for m in ms:
        if m.get('status') not in ('active', 'open'): continue
        game = game_of(m['event_ticker'])
        if game == '26DEC29UVACLEM': continue  # started
        is_prop = 'PROT' in series
        player = None
        if is_prop:
            if 'designated as protected' not in (m.get('rules_secondary') or ''): continue
            title = m.get('title') or ''
            player = title.split(':')[0].strip()
            if norm(player) in injured:
                skipped_inj += 1; continue
        for side in ('yes', 'no'):
            try:
                ask = float(m['yes_ask_dollars'] if side == 'yes' else m['no_ask_dollars'])
                bid = float(m['yes_bid_dollars'] if side == 'yes' else m['no_bid_dollars'])
            except Exception:
                continue
            if ask < 0.90 - 1e-9 or ask > 0.99 + 1e-9: continue
            legs.append(dict(ticker=m['ticker'], event_ticker=m['event_ticker'], side=side, side_ask=ask, side_bid=bid,
                             title=m.get('yes_sub_title') if side == 'yes' else 'NO: ' + str(m.get('yes_sub_title')),
                             series=series, sport=sport, game=sport + ':' + game, player=player,
                             morning=(m['ticker'], side) in morning))
json.dump(dict(legs=legs, injured=injured), open(D + 'candidates.json', 'w'), indent=1)
print('candidates', len(legs), 'skipped injured prop markets', skipped_inj, 'injured names', len(injured))
c = collections.Counter((l['sport'], l['series'], l['side']) for l in legs)
for k, v in sorted(c.items()): print(k, v)
g = collections.defaultdict(list)
for l in legs: g[l['game']].append(l)
print('games with >=1 candidate', len(g), collections.Counter(k.split(':')[0] for k in g))
# best (closest to .90) per game
best = [min(v, key=lambda l: l['side_ask']) for v in g.values()]
import math
print('one-per-game closest-to-90: n', len(best), 'posted mult %.1f' % math.prod(1/l['side_ask'] for l in best), 'avg', sum(l['side_ask'] for l in best)/len(best))
