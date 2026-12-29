"""Fetch NHL right-rail (referees + team PP/PIM) per game from public api-web.nhle.com. Resumable, polite (4 workers)."""
import json, os, sys, time, urllib.request, concurrent.futures as cf
import pandas as pd
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nhl_rightrail_slim')
os.makedirs(OUT, exist_ok=True)
tg = pd.read_pickle('/workspace/master-betting/data/projection_cache/nhl_situ/team_games.pkl')
gids = sorted(set(tg.gid.astype(str)))
extra = [f'2026{"02"}{i:04d}' for i in range(149, 420)]
gids += extra
def get(gid):
    p = f'{OUT}/{gid}.json'
    if os.path.exists(p): return gid, 'cached'
    url = f'https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail'
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 research'}), timeout=20) as r:
                j = json.load(r)
            gi = j.get('gameInfo', {})
            slim = dict(gid=gid, fetched=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                        referees=[x['fullName']['default'] for x in gi.get('referees', [])],
                        linesmen=[x['fullName']['default'] for x in gi.get('linesmen', [])],
                        teamGameStats=j.get('teamGameStats'))
            json.dump(slim, open(p, 'w')); return gid, 'ok'
        except urllib.error.HTTPError as e:
            if e.code == 404:
                json.dump(dict(gid=gid, missing=True), open(p, 'w')); return gid, '404'
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return gid, 'fail'
t = time.time(); n = 0
with cf.ThreadPoolExecutor(4) as ex:
    for gid, st in ex.map(get, gids):
        n += 1
        if n % 200 == 0: print(n, len(gids), round(time.time() - t), flush=True)
print('done', time.time() - t)
