"""R1 fetch step 2: ESPN public scoreboards (start times) for 2025-26 NBA/NHL regular-season dates. Read-only."""
import json, os, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache', 'espn'); os.makedirs(C, exist_ok=True)
P = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
def one(a):
    lg, d = a; f = os.path.join(C, f'{lg}_{d:%Y%m%d}.json')
    if os.path.exists(f): return
    for i in range(5):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/{P[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)); break
        except Exception: time.sleep(2 * (i + 1))
    else: return
    out = []
    for e in j.get('events', []):
        cs = e['competitions'][0]['competitors']
        out.append(dict(id=e['id'], date=e['date'], home=[c['team']['abbreviation'] for c in cs if c['homeAway'] == 'home'][0], away=[c['team']['abbreviation'] for c in cs if c['homeAway'] == 'away'][0]))
    json.dump(out, open(f, 'w'))
jobs = []
for lg, a, b in (('nba', dt.date(2025, 10, 20), dt.date(2026, 4, 14)), ('nhl', dt.date(2025, 10, 6), dt.date(2026, 4, 18))):
    d = a
    while d <= b: jobs.append((lg, d)); d += dt.timedelta(days=1)
with ThreadPoolExecutor(8) as ex: list(ex.map(one, jobs))
print('espn files', len(os.listdir(C)))
