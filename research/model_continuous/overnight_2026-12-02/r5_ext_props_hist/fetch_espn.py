"""R5: ESPN scoreboards for WNBA/MLB/NFL 2026 up to the Kalshi historical cutoff (NBA/NHL copied from R4 cache). Read-only."""
import json, os, time, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache', 'espn'); os.makedirs(C, exist_ok=True)
P = {'wnb': 'basketball/wnba', 'mlb': 'baseball/mlb', 'nfl': 'football/nfl'}
def one(a):
    lg, d = a; f = os.path.join(C, f'{lg}_{d:%Y%m%d}.json')
    if os.path.exists(f): return
    for i in range(5):
        try: j = json.load(urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/{P[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200', headers={'User-Agent': 'Mozilla/5.0'}), timeout=30)); break
        except Exception: time.sleep(2 * (i + 1))
    else: return
    ev = []
    for e in j.get('events', []):
        cs = e['competitions'][0]['competitors']
        ev.append(dict(id=e['id'], date=e['date'], home=[c['team']['abbreviation'] for c in cs if c['homeAway'] == 'home'][0], away=[c['team']['abbreviation'] for c in cs if c['homeAway'] == 'away'][0]))
    json.dump(ev, open(f, 'w'))
jobs = []
for lg, d0, d1 in (('wnb', dt.date(2026, 5, 1), dt.date(2026, 10, 3)), ('mlb', dt.date(2026, 3, 20), dt.date(2026, 10, 3)), ('nfl', dt.date(2026, 9, 1), dt.date(2026, 10, 3)), ('nfl', dt.date(2025, 9, 1), dt.date(2026, 2, 15))):
    d = d0
    while d <= d1: jobs.append((lg, d)); d += dt.timedelta(days=1)
with ThreadPoolExecutor(6) as ex: list(ex.map(one, jobs))
print(len(os.listdir(C)))
