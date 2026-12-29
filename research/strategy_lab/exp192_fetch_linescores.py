"""Exp 192 data prep (after spec hash): public unauthenticated ESPN scoreboard linescores for NBA/NHL. No key. Writes /workspace/exp192_work/linescores_{nba,nhl}.json"""
import json, sys, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
RANGES = {'nba': [('2024-10-22', '2025-04-13'), ('2025-10-21', '2026-04-12'), ('2026-10-21', '2026-12-03')], 'nhl': [('2024-10-08', '2025-04-17'), ('2025-10-07', '2026-04-16'), ('2026-10-07', '2026-12-03')]}
SPORT = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
def days(a, b):
    d = dt.date.fromisoformat(a); e = dt.date.fromisoformat(b)
    while d <= e: yield d; d += dt.timedelta(days=1)
def get(lg, d):
    u = f'https://site.api.espn.com/apis/site/v2/sports/{SPORT[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200'
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'exp192-readonly/1'}), timeout=30) as r: return json.load(r)
        except Exception: time.sleep(1 + k)
    return None
def one(args):
    lg, d = args; j = get(lg, d); out = []
    if not j: return d.isoformat(), None
    for e in j.get('events', []):
        c = e['competitions'][0]; st = e['status']['type']
        if not st.get('completed'): continue
        cs = {x['homeAway']: x for x in c['competitors']}
        if 'home' not in cs or 'away' not in cs: continue
        out.append(dict(id=e['id'], date=e['date'], day=d.isoformat(), home=cs['home']['team']['abbreviation'], away=cs['away']['team']['abbreviation'], home_ls=[x['value'] for x in cs['home'].get('linescores', [])], away_ls=[x['value'] for x in cs['away'].get('linescores', [])], season_type=e.get('season', {}).get('type')))
    return d.isoformat(), out
for lg in ('nba', 'nhl'):
    jobs = [(lg, d) for a, b in RANGES[lg] for d in days(a, b)]; res = {}; bad = []
    with ThreadPoolExecutor(6) as ex:
        for ds, out in ex.map(one, jobs):
            if out is None: bad.append(ds)
            else: res[ds] = out
    json.dump(dict(games=res, failed_days=bad), open(f'/workspace/exp192_work/linescores_{lg}.json', 'w'))
    print(lg, 'days', len(res), 'failed', len(bad), 'games', sum(len(v) for v in res.values()), flush=True)
