#!/usr/bin/env python3
import collections, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_213'); S=Path('data/nba_factors/summary_slim'); P=Path('data/nba_factors/player_features.pkl'); SRC=Path('research/model_continuous/round_208/rows.jsonl')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def team(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
source=[json.loads(x) for x in SRC.read_text().splitlines()]
gids={str(h[1]) for r in source for h in r['player_history']}
panel=pd.read_pickle(P)[['gid','pid','team']].copy();panel['gid']=panel.gid.astype(str);panel['pid']=panel.pid.astype(str);panel['team']=panel.team.map(team)
rosters={gid:{(r.pid,r.team) for r in g.itertuples()} for gid,g in panel[panel.gid.isin(gids)].groupby('gid')}
cache={}
for gid in sorted(gids):
 j=json.loads((S/(gid+'.json')).read_text()); ids={str(c['id']):team(c['abbr']) for c in j['competitors']}; roster=rosters[gid]; shots=collections.defaultdict(list)
 assert len(ids)==2 and len(set(ids.values()))==2
 for e in j['plays']:
  typ=(e.get('t') or '').lower();txt=(e.get('x') or '').lower();t=ids.get(str(e.get('tm')));ath=e.get('ath') or []
  if not any(z in typ for z in ('shot','jumper','layup','dunk','hook')) or 'free throw' in txt or not ath or not t or (str(ath[0]),t) not in roster:continue
  blocked=' blocks ' in txt
  if blocked:
   other=next(v for v in ids.values() if v!=t)
   if len(ath)<2 or (str(ath[1]),other) not in roster:continue
  elif ' makes ' not in txt and ' misses ' not in txt:continue
  shots[(str(ath[0]),t)].append((any(z in typ+' '+txt for z in ('three point','three-point','3pt')),blocked))
 players={}
 for (pid,t),seq in shots.items():
  post=[seq[i+1][0] for i in range(len(seq)-1) if seq[i][1]]
  players[pid+'|'+t]={'attempts':len(seq),'threes':sum(z[0] for z in seq),'post':len(post),'post_threes':sum(post)}
 cache[gid]={'teams':sorted(ids.values()),'players':players}
counts=collections.Counter();rows=[];details=[]
for r in source:
 assert all(h[0]<r['game_date'] for h in r['player_history'])
 direct=[str(h[1]) for h in r['player_history'] if cache[str(h[1])]['teams']==sorted([r['team'],r['opponent']])]
 z=[cache[g]['players'].get(r['player_id']+'|'+r['team'],{}) for g in direct]
 attempts=sum(a.get('attempts',0) for a in z);threes=sum(a.get('threes',0) for a in z);post=sum(a.get('post',0) for a in z);post3=sum(a.get('post_threes',0) for a in z)
 if attempts<10:reason='under_10_attempts'
 elif post<1:reason='no_post_block_shot'
 else:reason='included'
 counts[reason]+=1
 details.append({'ticker':r['ticker'],'side':r['side'],'direct_games':direct,'attempts':attempts,'threes':threes,'post':post,'post_threes':post3,'reason':reason})
 if reason!='included':continue
 x=post3/post-threes/attempts;sign=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')}
 row.update(direct_games=direct,attempts=attempts,threes=threes,post=post,post_threes=post3,x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)));rows.append(row)
counts['source']=len(source);assert counts['source']==counts['included']+counts['under_10_attempts']+counts['no_post_block_shot']
games=sorted({r['game'] for r in rows});y=np.array([r['hit'] for r in rows]);metrics={};losses={};pairs={}
for k in ('p','ask','plus','minus'):
 a=np.array([r[k] for r in rows]);q=np.clip(a,.001,.999);bs=(a-y)**2;ll=-y*np.log(q)-(1-y)*np.log1p(-q);losses[k]=(bs,ll);metrics[k]={'mean':float(a.mean()),'brier':float(bs.mean()),'logloss':float(ll.mean())} if len(rows) else None
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 for i,m in enumerate(('brier','logloss')):
  d=losses[a][i]-losses[b][i];res={'mean':float(d.mean()) if len(d) else None}
  if len(games)>=10:
   rng=np.random.default_rng(213); sums=np.array([sum(d[j] for j,r in enumerate(rows) if r['game']==g) for g in games]);ns=np.array([sum(r['game']==g for r in rows) for g in games]);ix=rng.integers(0,len(games),size=(5000,len(games)));res['ci95']=list(map(float,np.percentile(sums[ix].sum(axis=1)/ns[ix].sum(axis=1),[2.5,97.5])))
  pairs[f'{a}-{b}-{m}']=res
out={'input_sha256':{str(p):sha(p) for p in [D/'PREREG.md',SRC,P,*[S/(g+'.json') for g in sorted(gids)]]},'counts':dict(counts),'history_games':len(gids),'direct_history_games':len({g for a in details for g in a['direct_games']}),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'yes':sum(r['side']=='yes' for r in rows),'no':sum(r['side']=='no' for r in rows),'ranges':{k:[min((r[k] for r in rows),default=None),max((r[k] for r in rows),default=None)] for k in ('attempts','post','x')},'max_shift':max((abs(r['plus']-r['p']) for r in rows),default=None),'metrics':metrics,'paired':pairs}
(D/'features.json').write_text(json.dumps(details,indent=2,sort_keys=True)+'\n');(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='input_sha256'},indent=2))
