#!/usr/bin/env python3
import collections, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_211'); SRC=Path('research/model_continuous/round_210/rows.jsonl'); PANEL=Path('data/nba_factors/player_features.pkl'); SLIM=Path('data/nba_factors/summary_slim')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
src=[json.loads(x) for x in SRC.read_text().splitlines()]; gids={str(g) for r in src for g in r['prior_games']}
panel=pd.read_pickle(PANEL)[['gid','pid','team']];panel['gid']=panel.gid.astype(str);panel['pid']=panel.pid.astype(str);panel['team']=panel.team.map(team)
rosters={g:set(zip(z.pid,z.team)) for g,z in panel[panel.gid.isin(gids)].groupby('gid')}
net={}
for gid in sorted(gids):
 j=json.loads((SLIM/(gid+'.json')).read_text()); ids={str(c['id']):team(c['abbr']) for c in j['competitors']}; count=collections.Counter(); roster=rosters[gid]
 for e in j['plays']:
  typ=(e.get('t') or '').lower(); txt=(e.get('x') or '').lower(); tm=ids.get(str(e.get('tm'))); a=[str(v) for v in (e.get('ath') or [])]
  if not tm or len(a)<2 or (a[0],tm) not in roster or (a[1],tm) not in roster or 'free throw' in txt or not any(z in typ for z in ('shot','jumper','layup','dunk','hook')):continue
  if ' makes ' in txt and ' assists)' in txt:count[(tm,a[0],a[1])]+=1
 net[gid]=count
rows=[];excluded=[]
for r in src:
 counts=collections.Counter()
 for gid in r['prior_games']: counts.update({(scorer,assist):n for (tm,scorer,assist),n in net[gid].items() if tm==r['team']})
 den=sum(counts.values())
 if not den:excluded.append({'ticker':r['ticker'],'side':r['side'],'reason':'no team assisted baskets'});continue
 target=r['player_id']; providers={a for (s,a),n in counts.items() if s==target and n>0}; out=set(r['qualifying_out'].values()); N=sum(n for (s,a),n in counts.items() if s in out and a in providers); A=sum(n for (s,a),n in counts.items() if s in out)
 x=N/den; sign=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ('ticker','side','game','game_date','team','player_id','p','ask','hit','prior_games','qualifying_out','report_utc','start_utc','unmatched_out')};row.update(den=den,numerator=N,absent_assisted=A,shared_provider_ids=sorted(providers),x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)));rows.append(row)
y=np.array([r['hit'] for r in rows]); games=sorted(set(r['game'] for r in rows));metrics={};losses={};paired={}
for k in ['p','ask','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);losses[k]={'brier':(p-y)**2,'logloss':-y*np.log(q)-(1-y)*np.log1p(-q)};metrics[k]={'mean':float(p.mean()),**{n:float(v.mean()) for n,v in losses[k].items()}}
rng=np.random.default_rng(211); idx=rng.integers(0,len(games),size=(5000,len(games))) if len(games)>=10 else None
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 for name in ('brier','logloss'):
  delta=losses[a][name]-losses[b][name]; res={'mean':float(delta.mean())}
  if idx is not None:
   sums=np.array([sum(delta[i] for i,r in enumerate(rows) if r['game']==g) for g in games]); ns=np.array([sum(r['game']==g for r in rows) for g in games]); res['ci95']=np.percentile(sums[idx].sum(axis=1)/ns[idx].sum(axis=1),[2.5,97.5]).tolist()
  paired[a+'-'+b+'-'+name]=res
paths=[D/'PREREG.md',SRC,PANEL]+[SLIM/(g+'.json') for g in sorted(gids)]
out={'input_sha256':{str(p):sha(p) for p in paths},'source_rows':len(src),'excluded':excluded,'n':len(rows),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'yes':sum(r['side']=='yes' for r in rows),'no':sum(r['side']=='no' for r in rows),'nonzero':sum(r['x']>0 for r in rows),'zero':sum(r['x']==0 for r in rows),'absent_assisted_nonzero':sum(r['absent_assisted']>0 for r in rows),'x_range':[min(r['x'] for r in rows),max(r['x'] for r in rows)],'max_shift':max(abs(r['plus']-r['p']) for r in rows),'metrics':metrics,'paired':paired}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n'); print(json.dumps({k:v for k,v in out.items() if k!='input_sha256'},indent=2))
