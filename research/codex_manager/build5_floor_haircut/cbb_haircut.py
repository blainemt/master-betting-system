"""Provisional offline CBB policy; classification uses only supplied pool quotes."""
import math
import re
from collections import defaultdict


def _team(ticker):
    match = re.fullmatch(r'([A-Za-z]+)(\d+)', ticker.rsplit('-', 1)[-1])
    return (match.group(1), int(match.group(2))) if match else (None, None)


def favourites(pool):
    games = defaultdict(dict)
    for r in pool:
        if r.get('mkt') not in ('SPREAD', 'ML') or r.get('status', 'active') != 'active':
            continue
        bid, ask = r.get('yes_bid'), r.get('yes_ask')
        if bid is None or ask is None or not (0 < bid <= ask < 1 and ask - bid <= .1000000001):
            continue
        games[r['game']][r['t']] = r
    out = {}
    for game, records in games.items():
        spreads = [r for r in records.values() if r['mkt'] == 'SPREAD' and _team(r['t'])[0]]
        teams = sorted({_team(r['t'])[0] for r in spreads})
        if len(teams) == 2:
            a, b = teams
            points = sorted(((k-.5 if team == a else -(k-.5)), (r['yes_bid']+r['yes_ask'])/2 if team == a else 1-(r['yes_bid']+r['yes_ask'])/2) for r in spreads for team,k in [_team(r['t'])])
            for (x,p), (xx,pp) in zip(points, points[1:]):
                if (p-.5)*(pp-.5) <= 0 and p != pp:
                    margin = x + (p-.5)/(p-pp)*(xx-x)
                    out[game] = a if margin > 0 else b
                    break
        if game not in out:
            ml = [r for r in records.values() if r['mkt'] == 'ML']
            if len(ml) == 2:
                mids = [(r['yes_bid']+r['yes_ask'])/2 for r in ml]
                codes = [r['t'].rsplit('-',1)[-1] for r in ml]
                if codes[0] != codes[1] and mids[0] != mids[1]:
                    out[game] = codes[0] if mids[0] > mids[1] else codes[1]
    return out


def classification(leg, favs):
    if leg['mkt'] != 'SPREAD': return 'unclassified'
    team, _ = _team(leg['t'])
    fav = favs.get(leg['game'])
    if not team or not fav: return 'unclassified'
    return 'fav' if team == fav else 'dog'


def haircut(mkt, side, cls, mode='sideaware', flat=.02, dog_no=.035, fav_no=0.):
    if mode not in ('sideaware', 'flat'): raise ValueError('invalid CBB_HAIRCUT_MODE')
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in (flat, dog_no, fav_no)): raise ValueError('invalid CBB haircut')
    if mkt == 'ML': return 0.
    if mkt == 'TOTAL': return flat
    if mkt != 'SPREAD': return 0.
    if mode == 'flat' or side.lower() != 'no' or cls not in ('dog', 'fav'): return flat
    return dog_no if cls == 'dog' else fav_no
