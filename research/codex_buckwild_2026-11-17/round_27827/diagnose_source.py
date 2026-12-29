"""Retain source responses and report schema failures for the aborted R27823 study.
No model scores are computed. This is an exposed historical data integrity check.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import gzip, json, urllib.request

HERE = Path(__file__).resolve().parent
BASE = 'https://api-web.nhle.com/v1/'
SEASONS = (20222023, 20232024, 20242025)
def fetch(path):
    req = urllib.request.Request(BASE+path, headers={'User-Agent':'historical-research/1.0'})
    with urllib.request.urlopen(req, timeout=30) as response:
        return {'url': BASE+path, 'retrieved_utc':datetime.now(timezone.utc).isoformat(), 'data':json.load(response)}
leaders=fetch('skater-stats-leaders/20222023/2?categories=points&limit=50')
ids=[p['id'] for p in leaders['data']['points']]
if len(ids)!=50 or len(set(ids))!=50: raise RuntimeError('leader identity failure')
tasks=[(p,s) for p in ids for s in SEASONS]
def load(pair):
    p,s=pair
    return {'player':p,'season':s,**fetch(f'player/{p}/game-log/{s}/2')}
with ThreadPoolExecutor(max_workers=5) as executor:
    logs=list(executor.map(load,tasks))
archive={'leaders':leaders,'logs':logs}
raw=json.dumps(archive,sort_keys=True,separators=(',',':')).encode()
with gzip.open(HERE/'source_audit.json.gz','xb',compresslevel=9) as fh: fh.write(raw)
invalid=[]
for record in logs:
    for game in record['data'].get('gameLog',[]):
        gid,goal,shots=(game.get(k) for k in ('gameId','goals','shots'))
        valid=lambda x:isinstance(x,int) and not isinstance(x,bool)
        reasons=[]
        if not all(valid(x) for x in (gid,goal,shots)): reasons.append('type')
        if valid(gid) and str(gid)[:6] != f"{str(record['season'])[:4]}02": reasons.append('game_id_prefix')
        if valid(goal) and valid(shots) and (goal<0 or shots<0 or goal>shots): reasons.append('goals_shots_relation')
        if reasons: invalid.append({'player':record['player'],'season':record['season'],'game':gid,'goals':goal,'shots':shots,'reasons':reasons})
report={'records':len(logs),'invalid_count':len(invalid),'invalid':invalid}
(HERE/'source_audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
