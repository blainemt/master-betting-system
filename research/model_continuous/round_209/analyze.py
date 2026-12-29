#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_209'); S=Path('data/nba_factors/summary_slim'); P=Path('data/nba_factors/player_features.pkl'); SRC=Path('research/model_continuous/round_208/rows.jsonl')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def team(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
source=[json.loads(x) for x in SRC.read_text().splitlines()]; gids={str(h[1]) for r in source for k in ('player_history','opponent_history') for h in r[k]}
panel=pd.read_pickle(P)[['gid','pid','team']];panel['gid']=panel.gid.astype(str);panel['pid']=panel.pid.astype(str);panel['team']=panel.team.map(team)
rosters={gid:{(str(r.pid),r.team) for r in g.itertuples()} for gid,g in panel[panel.gid.isin(gids)].groupby('gid')}
hist={}; stats=collections.Counter()
for gid in sorted(gids):
 path=S/(gid+'.json');j=json.loads(path.read_text()); ids={str(c['id']):team(c['abbr']) for c in j['competitors']};roster=rosters[gid]
 shots=collections.defaultdict(list); blocks=collections.Counter(); plays=j['plays']
 for i,e in enumerate(plays):
  typ=(e.get('t') or '').lower();txt=(e.get('x') or '').lower();t=ids.get(str(e.get('tm')));ath=e.get('ath') or []
  # Original separate-event encoding is counted as written, including its same-clock requirement.
  if typ=='block shot' and i:
   prev=plays[i-1];pt=(prev.get('t') or '').lower();px=(prev.get('x') or '').lower();pa=prev.get('ath') or [];pp=ids.get(str(prev.get('tm')))
   if any(z in pt for z in ('shot','jumper','layup','dunk','hook')) and ' misses ' in px and len(pa)>=1 and len(ath)>=1 and pp and t and pp!=t and (str(pa[0]),pp) in roster and (str(ath[0]),t) in roster and prev.get('p')==e.get('p') and prev.get('c')==e.get('c'):stats['original_adjacencies']+=1
  if not any(z in typ for z in ('shot','jumper','layup','dunk','hook')) or 'free throw' in txt or not ath or not t or (str(ath[0]),t) not in roster:continue
  isblock=' blocks ' in txt
  if isblock:
   if len(ath)<2:stats['block_missing_athlete']+=1;continue
   other=[v for v in ids.values() if v!=t]
   if len(other)!=1 or (str(ath[1]),other[0]) not in roster:stats['block_bad_roster']+=1;continue
   blocks[other[0]]+=1;stats['corrected_blocks']+=1
  elif not (' makes ' in txt or ' misses ' in txt):continue
  three=any(z in typ+' '+txt for z in ('three point','three-point','3pt'))
  shots[str(ath[0])].append((three,isblock))
 players={}
 for pid, seq in shots.items():
  post=[seq[i+1][0] for i in range(len(seq)-1) if seq[i][1]]
  players[pid]={'attempts':len(seq),'threes':sum(x[0] for x in seq),'post_attempts':len(post),'post_threes':sum(post)}
 hist[gid]={'players':players,'blocks':dict(blocks)}
counts=collections.Counter(); rows=[]
for r in source:
 ph=r['player_history'];oh=r['opponent_history'];pid=r['player_id'];opp=r['opponent'];day=r['game_date']
 assert all(h[0]<day for h in ph+oh) and len(ph)>=5 and len(oh)>=5
 z=[hist[str(h[1])]['players'].get(pid,{}) for h in ph]
 attempts=sum(v.get('attempts',0) for v in z); threes=sum(v.get('threes',0) for v in z); post=sum(v.get('post_attempts',0) for v in z); post3=sum(v.get('post_threes',0) for v in z)
 if attempts<20: counts['under_20_attempts']+=1;continue
 if post<2: counts['under_2_post_block']+=1;continue
 blk=sum(hist[str(h[1])]['blocks'].get(opp,0) for h in oh);adapt=post3/post-threes/attempts;x=adapt*blk/len(oh); sign=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(player_history=[h[1] for h in ph],opponent_history=[h[1] for h in oh],attempts=attempts,threes=threes,post_attempts=post,post_threes=post3,opponent_blocks=blk,opponent_games=len(oh),adaptation=adapt,x=x,plus=float(np.clip(r['p']+sign*.02*x,.001,.999)),minus=float(np.clip(r['p']-sign*.02*x,.001,.999)));rows.append(row)
counts['included']=len(rows);counts['source']=len(source);assert counts['source']==sum(v for k,v in counts.items() if k!='source')
keys=['p','ask','plus','minus'];metrics={};losses={};y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows})
for k in keys:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);b=(p-y)**2;l=-y*np.log(q)-(1-y)*np.log1p(-q);losses[k]={'brier':b,'logloss':l};metrics[k]={'mean':float(p.mean()),'brier':float(b.mean()),'logloss':float(l.mean())} if len(p) else None
pairs=[('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')];diff={}
for a,b in pairs:
 for m in ('brier','logloss'):
  delta=losses[a][m]-losses[b][m];key=f'{a}-{b}-{m}';diff[key]={'mean':float(delta.mean()) if len(delta) else None}
  if len(games)>=10:
   rng=np.random.default_rng(209); sums=np.array([delta[[r['game']==g for r in rows]].sum() for g in games]); ns=np.array([sum(r['game']==g for r in rows) for g in games]);ix=rng.integers(0,len(games),size=(5000,len(games)));v=sums[ix].sum(axis=1)/ns[ix].sum(axis=1);diff[key]['ci95']=list(map(float,np.percentile(v,[2.5,97.5])))
out={'input_sha256':{str(p):sha(p) for p in [D/'PREREG.md',SRC,P,*[S/(g+'.json') for g in sorted(gids)]]},'counts':dict(counts),'archive':dict(stats),'archive_games':len(gids),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'yes':sum(r['side']=='yes' for r in rows),'metrics':metrics,'paired':diff,'ranges':{k:[min((r[k] for r in rows),default=None),max((r[k] for r in rows),default=None)] for k in ('attempts','post_attempts','adaptation','opponent_blocks','x')},'max_shift':max((abs(r['plus']-r['p']) for r in rows),default=None)}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='input_sha256'},indent=2))
