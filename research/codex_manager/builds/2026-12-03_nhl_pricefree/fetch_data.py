"""Fetch public NHL schedules and finished box results; cache compact, reproducible records."""
import concurrent.futures as cf
import datetime as dt
import glob
import gzip
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = 'https://api-web.nhle.com/v1/'
TEAMS = 'ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SEA SJS STL TBL TOR VAN VGK WPG WSH'.split()

def get(path):
    for attempt in range(4):
        try:
            req = urllib.request.Request(BASE + path, headers={'User-Agent':'pricefree-research/1.0'})
            with urllib.request.urlopen(req, timeout=25) as r: return json.load(r)
        except Exception:
            if attempt == 3: raise
            time.sleep(1 + attempt * 2)

def compact(d):
    sides = {}
    for key in ('homeTeam', 'awayTeam'):
        team = d[key]
        goalies = d.get('playerByGameStats', {}).get(key, {}).get('goalies', [])
        sides[key] = {'id': team['id'], 'abbrev': team['abbrev'], 'score': team['score'], 'sog': team.get('sog'),
                      'goalies': [{'id': g['playerId'], 'starter': bool(g.get('starter')), 'saves': g.get('saves'), 'sa': g.get('shotsAgainst')} for g in goalies]}
    return {'id': d['id'], 'date': d['gameDate'], 'start': d['startTimeUTC'], **sides}

def main():
    # Historical club schedules are deduplicated by game ID. ARI relocated to Utah in 2024.
    tasks = [(season, t) for season in range(2022,2027) for t in TEAMS + (['ARI'] if season < 2024 else ['UTA'])]
    def schedule(x):
        year,t=x; return get(f'club-schedule-season/{t}/{year}{year+1}')['games']
    games={}
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        for group in pool.map(schedule,tasks):
            for g in group:
                if g['gameType']==2 and g['gameState'] in ('OFF','FINAL') and g['gameDate'] < dt.date.today().isoformat(): games[g['id']]=g
    print('Completed schedule games:',len(games),flush=True)
    local={}
    for p in glob.glob(str(ROOT.parents[3] / 'data/raw/nhl_box/*.json')):
        with open(p) as f: d=json.load(f)
        if d.get('gameState') in ('OFF','FINAL') and d.get('id') in games: local[d['id']]=compact(d)
    print('Usable local boxes:',len(local),flush=True)
    def fetch(gid): return compact(get(f'gamecenter/{gid}/boxscore'))
    ids=[gid for gid in sorted(games) if gid not in local]
    with cf.ThreadPoolExecutor(max_workers=12) as pool:
        for i, d in enumerate(pool.map(fetch,ids),1):
            local[d['id']]=d
            if i%500==0: print('Fetched boxes',i,'/',len(ids),flush=True)
    out=ROOT/'games.json.gz'
    with gzip.open(out,'wt') as f: json.dump(sorted(local.values(), key=lambda d:(d['date'],d['id'])),f,separators=(',',':'))
    print('Wrote',len(local), 'to',out,flush=True)

if __name__=='__main__': main()
