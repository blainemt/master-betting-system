"""Build NHL player-prop rows: served forecast pmf (data/predictions/nhl_DATE.json, 'pmf') vs outcome (data/raw/nhl_box).
Leak guard: keep a game only if the forecast file's 'generated' timestamp < that game's startTimeUTC. Read-only."""
import json,glob,os
from datetime import datetime
ROOT='/workspace/master-betting'
box={}
def getbox(eid):
    if eid in box:return box[eid]
    f=f'{ROOT}/data/raw/nhl_box/{eid}.json'
    if not os.path.exists(f):box[eid]=None;return None
    d=json.load(open(f))
    if d.get('gameState') not in ('OFF','FINAL') or not d.get('playerByGameStats'):box[eid]=None;return None
    S={}
    for side in ('awayTeam','homeTeam'):
        for grp in ('forwards','defense'):
            for p in d['playerByGameStats'][side][grp]:S[str(p['playerId'])]=dict(points=p['points'],sog=p['sog'],toi=p['toi'])
    box[eid]=(d['startTimeUTC'],S);return box[eid]
rows=[];dropped={'leak':0,'nobox':0,'dnp':0}
for f in sorted(glob.glob(f'{ROOT}/data/predictions/nhl_2026-*.json')):
    d=json.load(open(f));gen=datetime.fromisoformat(d['generated'].replace('Z','+00:00'))
    for p in d['players'].values():
        b=getbox(str(p['event_id']))
        if b is None:dropped['nobox']+=1;continue
        if gen>=datetime.fromisoformat(b[0].replace('Z','+00:00')):dropped['leak']+=1;continue
        s=b[1].get(str(p['athlete_id']))
        if s is None:dropped['dnp']+=1;continue
        for mk,key in (('player_points','points'),('player_shots_on_goal','sog')):
            m=p['markets'].get(mk)
            if not m or not m.get('pmf'):continue
            rows.append(dict(date=d['date'],g=str(p['event_id']),pid=str(p['athlete_id']),name=p['display'],mk=key,pmf=[round(x,6) for x in m['pmf'][:8]],mean=m['mean'],y=s[key]))
json.dump(dict(rows=rows,dropped=dropped),open('rows.json','w'))
import collections;print(len(rows),dropped,collections.Counter(r['date'] for r in rows if r['mk']=='points'))
