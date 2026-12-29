"""Load modal book main-line contracts (odds_hist) joined to box outcomes; cache to pickle. Read-only."""
import sys, pickle, sqlite3, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
import odds_hist.eval as ev
from odds_hist.pull import nhl_regular
OUT=Path(__file__).parent/'cache_contracts.pkl'
_orig=ev.outcomes
def nhl_outcomes(root,lg):
    if lg!='nhl': return _orig(root,lg)
    names={}
    for folder in ('nhl_v2/stats','nhl_v2/complete_stats'):
        for path in (root/'raw'/folder).glob('*.json'):
            for r in json.loads(path.read_text()).get('data',[]):
                if r.get('skaterFullName'): names[str(r['playerId'])]=r['skaterFullName']
    p2=root/'raw/nhl_names.json'
    if p2.exists():
        for k,v in json.loads(p2.read_text()).items(): names.setdefault(k,v)
    for path in (root/'raw/nhl_v2/rosters').glob('*.json'):
        for group in json.loads(path.read_text()).values():
            if isinstance(group,list):
                for p in group: names.setdefault(str(p['id']),p['firstName']['default']+' '+p['lastName']['default'])
    rows=[];seen=set()
    for folder in ('nhl_v2/box','nhl_box'):
        for path in sorted((root/'raw'/folder).glob('*.json')):
            try: d=json.loads(path.read_text()); gid=str(d['id'])
            except Exception: continue
            if gid in seen or not nhl_regular(d) or d.get('gameState') not in ('OFF','FINAL'): continue
            seen.add(gid)
            for side in ('homeTeam','awayTeam'):
                for group in ('forwards','defense'):
                    for p in d.get('playerByGameStats',{}).get(side,{}).get(group,[]):
                        if p.get('toi') in (None,'0:00','00:00','0:00:00'): continue
                        pid=str(p['playerId'])
                        rows.append(dict(gid=gid,pid=pid,name=names.get(pid,p.get('name',{}).get('default','')),start=d['startTimeUTC'],date=d['gameDate'],sog=p.get('sog',0),goals=p.get('goals',0),points=p.get('points',p.get('goals',0)+p.get('assists',0)),toi=p.get('toi')))
    return rows
ev.outcomes=nhl_outcomes
db=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro',uri=True)
res={}
for sport,mk in [('basketball_nba',['player_points','player_rebounds','player_assists','player_threes']),('icehockey_nhl',['player_shots_on_goal','player_points'])]:
    matched,modal,cov=ev.contracts(db,ROOT/'data',sport,mk)
    res[sport]=modal; print(sport,len(matched),len(modal),cov['match_rate'])
res['nhl_box']=nhl_outcomes(ROOT/'data','nhl')
pickle.dump(res,OUT.open('wb'))
