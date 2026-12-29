"""R4: ESPN scoreboards Nov 2025 - Jun 2026 (NBA, NHL) incl. playoffs. Read-only."""
import json, os, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache', 'espn'); os.makedirs(C, exist_ok=True)
P = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
def one(a):
    lg, d = a; f = os.path.join(C, f'{lg}_{d:%Y%m%d}.json')
    if os.path.exists(f): return
    for i in range(5):
        try: j = json.load(urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/{P[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)); break
        except Exception: time.sleep(2 * (i + 1))
    else: return
    json.dump([dict(id=e['id'], date=e['date'], home=[c['team']['abbreviation'] for c in e['competitions'][0]['competitors'] if c['homeAway'] == 'home'][0], away=[c['team']['abbreviation'] for c in e['competitions'][0]['competitors'] if c['homeAway'] == 'away'][0]) for e in j.get('events', [])], open(f, 'w'))
jobs = []; d = dt.date(2025, 11, 1)
while d <= dt.date(2026, 6, 30): jobs += [('nba', d), ('nhl', d)]; d += dt.timedelta(days=1)
with ThreadPoolExecutor(6) as ex: list(ex.map(one, jobs))
print(len(os.listdir(C)))
