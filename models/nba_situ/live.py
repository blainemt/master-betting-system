"""Cheap pregame NBA situational context for pick 'reasons for/against'.

Context only: NS1 (research/nba_factors/RESULTS.md) found no factor that beats the close, so these notes
explain a pick and never change its probability. Schedule facts come from the cached ESPN scoreboard,
player availability from the recent cached box scores. Read-only; no network.
"""
import functools, glob, json, os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from odds_hist.eval import norm
from .geo import CITY, HOME, miles

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT/'data/raw'
ET = ZoneInfo('America/New_York')


def _events(days):
    out = []
    for d in days:
        p = RAW/'nba_v2/scoreboard'/f'{d}.json'
        if not p.exists(): continue
        try: evs = json.loads(p.read_text()).get('events', [])
        except ValueError: continue
        for e in evs:
            c = e.get('competitions', [{}])[0]; cs = c.get('competitors', [])
            if len(cs) != 2 or e.get('season', {}).get('type') not in (2, None): continue
            ab = {x.get('homeAway'): x['team']['abbreviation'] for x in cs}
            city = (c.get('venue') or {}).get('address', {}).get('city')
            nat = any(b.get('market') == 'national' for b in c.get('broadcasts', []))
            out.append(dict(id=str(e['id']), when=datetime.fromisoformat(e['date'].replace('Z', '+00:00')).astimezone(ET), home=ab.get('home'), away=ab.get('away'),
                            city=city if city in CITY else HOME.get(ab.get('home')), national=nat, periods=max(len(x.get('linescores') or []) for x in cs),
                            done=c.get('status', {}).get('type', {}).get('completed', False)))
    return sorted(out, key=lambda x: x['when'])


@functools.lru_cache(maxsize=4)
def _state(day, stamp):
    d0 = date.fromisoformat(day)
    evs = _events([(d0 - timedelta(days=i)).isoformat() for i in range(14, -2, -1)])
    names = {}; played = {}
    files = sorted(glob.glob(str(RAW/'nba_box/*.json')))[-400:]
    for f in files:
        try: b = json.loads(Path(f).read_text())
        except ValueError: continue
        for t in b.get('players', []):
            team = t.get('team', {}).get('abbreviation')
            for s in t.get('statistics', [])[:1]:
                for a in s.get('athletes', []):
                    nm = norm(a.get('athlete', {}).get('displayName', ''))
                    if nm: names[nm] = team
                    if nm and not a.get('didNotPlay') and a.get('stats'): played.setdefault(nm, set()).add(str(b['id']))
    return evs, names, played


def notes(player, day=None):
    """[(text, favours)] with favours in {'over','under',None}."""
    day = day or datetime.now(ET).date().isoformat()
    try: stamp = int(os.path.getmtime(RAW/'nba_v2/scoreboard'/f'{day}.json'))
    except OSError: return []
    evs, names, played = _state(day, stamp)
    nm = norm(player or ''); team = names.get(nm)
    if not team: return []
    mine = [e for e in evs if team in (e['home'], e['away'])]
    game = next((e for e in mine if not e['done'] and e['when'].date().isoformat() >= day), None)
    if not game: return []
    prev = [e for e in mine if e['done'] and e['when'] < game['when']]
    out = []
    home = game['home'] == team; opp = game['away'] if home else game['home']
    if game['national']: out.append(('National TV game', None))
    if prev:
        p = prev[-1]; rest = (game['when'].date() - p['when'].date()).days - 1
        if rest == 0:
            out.append(('Second night of a back-to-back', 'under'))
            if p['periods'] > 4: out.append(('Played overtime last night', 'under'))
            if p['city'] in ('Denver', 'Salt Lake City') and game['city'] != p['city']: out.append(('Day after playing at altitude', 'under'))
        elif rest >= 2: out.append((f'{rest} days rest', None))
        mi = miles(p['city'], game['city'])
        if mi and mi >= 1000: out.append((f'Travelled ~{mi:,.0f} miles since last game', 'under'))
        trip = 0
        for e in reversed(prev + [game]):
            if e['home'] == team: break
            trip += 1
        if trip >= 4: out.append((f'Game {trip} of a road trip', 'under'))
        mine_ids = [e['id'] for e in prev[-6:]]
        if nm in played and mine_ids:
            miss = 0
            for gid in reversed(mine_ids):
                if gid in played[nm]: break
                miss += 1
            if 3 <= miss < len(mine_ids): out.append((f'First game back after missing {miss} games (minutes risk)', 'under'))
    oprev = [e for e in evs if opp in (e['home'], e['away']) and e['done'] and e['when'] < game['when']]
    if oprev and (game['when'].date() - oprev[-1]['when'].date()).days == 1: out.append((f'Opponent {opp} on a back-to-back', 'over'))
    if game['city'] in ('Denver', 'Salt Lake City') and not home: out.append(('Road game at altitude', None))
    return out
