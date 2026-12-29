"""Phase 5 data pull (free public ESPN endpoints, plain fetches, no paid APIs).
For each NBA game id in data/nba_factors/team_games.pkl (read-only), fetch:
  1. core odds  -> pregame spread (home line) and total by provider  -> cache/odds.jsonl
  2. summary PBP -> per team-game and per player-game shot zones (rim <=4 ft, short 2, long 2, 3PA)
     and per team-game personal fouls by period -> cache/shots.jsonl
Resumable: skips gids already present. Writes only inside this folder.
"""
import json, os, re, sys, math, time, urllib.request, concurrent.futures as cf
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache')
UA = {'User-Agent': 'Mozilla/5.0'}
def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read())
        except Exception as e:
            err = e; time.sleep(2 + 3 * k)
    raise err
def done(path):
    s = set()
    if os.path.exists(path):
        for l in open(path):
            try: s.add(json.loads(l)['gid'])
            except Exception: pass
    return s
FT = re.compile(r'(\d+)-foot')
def zone(p):
    pa = p.get('pointsAttempted'); t = (p.get('type') or {}).get('text', '').lower(); txt = (p.get('text') or '').lower()
    if 'free throw' in t or pa == 1: return None
    if pa == 3 or 'three point' in txt: return 'z3'
    c = p.get('coordinate') or {}; x, y = c.get('x'), c.get('y'); d = None
    if x is not None and y is not None and -5 <= x <= 55 and -5 <= y <= 60: d = math.hypot(x - 25, y)
    m = FT.search(txt)
    if m: d = float(m.group(1))
    if any(w in t for w in ('dunk', 'layup', 'tip', 'alley oop', 'finger roll', 'putback')): return 'rim'
    if d is None: return 'unk2'
    return 'rim' if d <= 4 else ('s2' if d <= 14 else 'l2')
def one(gid):
    out = {}
    try:
        o = get(f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{gid}/competitions/{gid}/odds')
        out['odds'] = [dict(prov=(i.get('provider') or {}).get('name'), pid=(i.get('provider') or {}).get('id'),
                            spread=i.get('spread'), total=i.get('overUnder'),
                            hml=((i.get('homeTeamOdds') or {}).get('moneyLine')), aml=((i.get('awayTeamOdds') or {}).get('moneyLine')))
                       for i in o.get('items', [])]
    except Exception as e:
        out['odds_err'] = str(e)[:100]
    try:
        s = get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}')
        comp = s['header']['competitions'][0]['competitors']
        tmap = {c['team']['id']: c['team']['abbreviation'] for c in comp}
        home = [c['team']['abbreviation'] for c in comp if c.get('homeAway') == 'home']
        T = {}; P = {}; F = {}
        for p in s.get('plays', []):
            tid = (p.get('team') or {}).get('id'); ab = tmap.get(tid)
            tt = (p.get('type') or {}).get('text', '').lower()
            if ab and 'foul' in tt and 'technical' not in tt:
                per = (p.get('period') or {}).get('number', 0); k = f'{ab}|{min(per,5)}'; F[k] = F.get(k, 0) + 1
            if not p.get('shootingPlay') or not ab: continue
            z = zone(p)
            if z is None: continue
            made = 1 if p.get('scoringPlay') else 0
            T.setdefault(ab, {}); T[ab][z + '_a'] = T[ab].get(z + '_a', 0) + 1; T[ab][z + '_m'] = T[ab].get(z + '_m', 0) + made
            parts = p.get('participants') or []
            if parts:
                aid = (parts[0].get('athlete') or {}).get('id')
                if aid:
                    P.setdefault(aid, {'team': ab}); P[aid][z + '_a'] = P[aid].get(z + '_a', 0) + 1; P[aid][z + '_m'] = P[aid].get(z + '_m', 0) + made
        out.update(team=T, player=P, fouls=F, home=home[0] if home else None, nplays=len(s.get('plays', [])))
    except Exception as e:
        out['sum_err'] = str(e)[:100]
    return out
if __name__ == '__main__':
    tg = pd.read_pickle('/workspace/master-betting/data/nba_factors/team_games.pkl')
    gids = sorted(set(tg.gid.astype(str)))
    path = os.path.join(C, 'espn.jsonl'); have = done(path)
    todo = [g for g in gids if g not in have]
    print('todo', len(todo), 'of', len(gids), flush=True)
    with open(path, 'a') as fh, cf.ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as ex:
        for i, (g, r) in enumerate(zip(todo, ex.map(one, todo))):
            r['gid'] = g; fh.write(json.dumps(r) + '\n'); fh.flush()
            if i % 200 == 0: print(i, time.strftime('%H:%M:%S'), flush=True)
    print('done', flush=True)
