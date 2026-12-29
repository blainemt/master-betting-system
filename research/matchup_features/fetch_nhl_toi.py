"""Fetch 2026-27 regular-season per-game skater TOI split (EV/PP/SH) from the public NHL stats API (api.nhle.com).
Polite: paged, 1.5 s between requests. Output: small gzipped CSV (scratch, git-ignored)."""
import json, time, urllib.request, csv, gzip
D = '/workspace/master-betting/research/matchup_features'
URL = ('https://api.nhle.com/stats/rest/en/skater/timeonice?isAggregate=false&isGame=true&start={s}&limit=5000'
       '&sort=%5B%7B%22property%22:%22gameId%22,%22direction%22:%22ASC%22%7D,%7B%22property%22:%22playerId%22,%22direction%22:%22ASC%22%7D%5D'
       '&cayenneExp=seasonId=20262027%20and%20gameTypeId=2%20and%20gameId%3E{g}')
cols = ['gameId', 'gameDate', 'playerId', 'skaterFullName', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad', 'positionCode',
        'timeOnIce', 'evTimeOnIce', 'ppTimeOnIce', 'shTimeOnIce', 'shifts']
import os
rows, s, g = [], 0, 0
while True:
    req = urllib.request.Request(URL.format(s=s, g=g), headers={'User-Agent': 'Mozilla/5.0 (research; low volume)'})
    d = json.load(urllib.request.urlopen(req, timeout=60))
    data = d.get('data', []); rows += data
    total = d.get('total', 0)
    print(s, len(data), total, flush=True)
    s += len(data)
    if not data: break
    if s >= total:
        if total < 10000: break
        g = max(int(r['gameId']) for r in rows); s = 0
        rows = [r for r in rows if int(r['gameId']) < g]; g -= 1  # refetch the boundary game whole
    time.sleep(1.5)
with gzip.open(f'{D}/scratch_nhl_toi.csv.gz', 'wt', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
print('rows', len(rows))
