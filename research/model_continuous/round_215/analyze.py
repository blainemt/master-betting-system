import collections, hashlib, json, re, unicodedata
from pathlib import Path
import pandas as pd

ROOT=Path('research/model_continuous/round_215')
ROWS=Path('research/model_continuous/round_208/rows.jsonl')
PANEL=Path('data/nba_factors/player_features.pkl')
ATH=Path('data/nba_factors/athletes')
NAMES=['Marvin Bagley III','Michael Porter Jr.','Deandre Ayton','DeMar DeRozan','Nikola Vucevic','Keldon Johnson','RJ Barrett','Brandon Miller','Miles Bridges','CJ McCollum']
def norm(name):
 s=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()
 words=re.findall(r'[a-z]+',s)
 if words and words[-1] in ('jr','sr','ii','iii','iv','v'):words.pop()
 return ''.join(words)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
source=[json.loads(x) for x in ROWS.read_text().splitlines() if x.strip()]
panel=pd.read_pickle(PANEL)[['gid','pid','team','date','min']].copy()
panel['gid']=panel.gid.astype(str);panel['pid']=panel.pid.astype(str)
panel['date']=pd.to_datetime(panel.date,errors='coerce').dt.strftime('%Y-%m-%d');panel['team']=panel.team.map(team)
panel['min']=pd.to_numeric(panel['min'],errors='coerce')
panel=panel[(panel.date>='2026-10-01') & (panel['min']>0)]
ids=sorted({r['player_id'] for r in source}); files=[ATH/(i+'.json') for i in ids]
names={}
for f in files:
 if f.exists():names[f.stem]=json.loads(f.read_text()).get('displayName','')
matches={n:[i for i,v in names.items() if norm(v)==norm(n)] for n in NAMES}
counts=collections.Counter();out=[];decisions=[]
for r in source:
 name=names.get(r['player_id'],''); matching=[n for n,ids_ in matches.items() if ids_==[r['player_id']]]
 if not matching:counts['not_uniquely_named']+=1;continue
 d=r['game_date'];p=panel[panel.pid==r['player_id']];this=p[(p.date==d)&(p.team==r['team'])]
 prior=p[p.date<d];gids=sorted(prior.gid.unique().tolist());reason=''
 if this.gid.nunique()!=1:reason='target_positive_minutes_game_not_unique'
 elif len(gids)+1>20:reason='after_game_20'
 row={'ticker':r['ticker'],'side':r['side'],'game':r['game'],'game_date':d,'player_id':r['player_id'],'name':name,'list_name':matching[0],'target_panel_game_ids':sorted(this.gid.unique().tolist()),'prior_panel_game_ids':gids,'ordinal':len(gids)+1,'reason':reason}
 decisions.append(row)
 if reason:counts[reason]+=1;continue
 row.update({k:r[k] for k in ('p','ask','hit')});out.append(row)
counts['included']=len(out)
files=[ROWS,PANEL]+[f for f in files if f.exists()]
result={'source_sha256':{str(f):sha(f) for f in files},'source_n':len(source),'matching_names':matches,'panel_date_min':str(panel.date.min()),'panel_date_max':str(panel.date.max()),'panel_current_season_positive_rows':int(len(panel)),'counts':dict(counts),'named_decisions':decisions,'included_rows':out,'exposed_n':len(out),'held_out_oos_n':0,'timed_live_ask_n':0,'note':'Scores and intervals unavailable when zero eligible rows.'}
if out:raise RuntimeError('Unexpected eligible rows: extend implementation with preregistered score and bootstrap before reporting.')
(ROOT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('source_sha256','named_decisions','included_rows')},indent=2))
