#!/usr/bin/env python3
import collections, datetime, hashlib, json
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_292'); SRC=Path('research/model_continuous/round_208/rows.jsonl'); S=Path('data/nba_factors/summary_slim')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def team(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def clock(x):
 try:
  v=str(x).split(':')
  if len(v)==1:
   n=float(v[0]); return n if 0<=n<60 else None
  if len(v)!=2:return None
  n=int(v[0])*60+float(v[1]); return n if 0<=n<=720 and 0<=float(v[1])<60 else None
 except (ValueError,TypeError):return None
source=[json.loads(line) for line in SRC.open()]; cache={}; hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')}; problems=collections.Counter()
def history(gid):
 if gid in cache:return cache[gid]
 p=S/(gid+'.json')
 try:
  j=json.loads(p.read_text()); hashes[str(p)]=sha(p); cs=j['competitors']; plays=j['plays']; ids={str(c['id']):team(c['abbr']) for c in cs}; day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  if len(cs)!=2 or len(ids)!=2 or len(set(ids.values()))!=2 or not isinstance(plays,list):raise ValueError('competitors or plays')
 except (OSError,ValueError,KeyError,TypeError):
  problems['invalid_history_file']+=1; cache[gid]=None; return None
 stats={t:collections.Counter() for t in ids.values()}
 for i,e in enumerate(plays):
  if e.get('p')!=4 or 'timeout' not in str(e.get('t','')).lower():continue
  sec=clock(e.get('c')); offense=ids.get(str(e.get('tm')))
  if sec is None or offense is None:problems['invalid_timeout']+=1;continue
  if sec>120:continue
  defense=next(t for t in stats if t!=offense); foul=made=0; valid=True
  for f in plays[i+1:]:
   if f.get('p')!=4:break
   c=clock(f.get('c'))
   if c is None or c>sec:valid=False;break
   if sec-c>24:break
   typ=str(f.get('t','')).lower();txt=str(f.get('x','')).lower();t=ids.get(str(f.get('tm')))
   if 'timeout' in typ or 'turnover' in typ or 'end period' in typ or 'end of' in typ:break
   if 'foul' in typ:
    if t is None:valid=False;break
    if t==defense:foul=1
   shot=any(z in typ for z in ('shot','jumper','layup','dunk','hook')) and 'free throw' not in txt and (' makes ' in txt or ' misses ' in txt or ' blocks ' in txt)
   if shot:
    if t is None:valid=False;break
    made=int(t==offense and ' makes ' in txt);break
  if not valid:problems['invalid_sequence']+=1;continue
  stats[defense]['def_timeouts']+=1; stats[defense]['fouls']+=foul; stats[offense]['off_timeouts']+=1; stats[offense]['made']+=made
 cache[gid]=(day,stats);return cache[gid]
rows=[]; exclusions=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':exclusions['date']+=1;continue
 ts=[];os=[]
 for key,tm,dest in [('player_history',r['team'],ts),('opponent_history',r['opponent'],os)]:
  seen=set()
  for h in r[key]:
   day,gid=str(h[0]),str(h[1])
   if day>=r['game_date'] or gid in seen:problems['future_or_duplicate_history']+=1;continue
   seen.add(gid);v=history(gid)
   if v is None:continue
   actual,stats=v
   if actual!=day or actual>=r['game_date']:problems['history_date_mismatch']+=1;continue
   v=stats.get(team(tm))
   if v is None:problems['history_team_missing']+=1;continue
   dest.append((day,gid,v))
 if len(ts)<5 or len(os)<5:exclusions['fewer_than_5_games']+=1;continue
 dn=sum(t[2]['def_timeouts'] for t in ts);on=sum(t[2]['off_timeouts'] for t in os)
 if dn<5 or on<5:exclusions['fewer_than_5_timeouts']+=1;continue
 foul=sum(t[2]['fouls'] for t in ts);made=sum(t[2]['made'] for t in os);x=foul/dn*made/on;sign={'yes':1,'no':-1}.get(r['side'])
 if sign is None:exclusions['side']+=1;continue
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(team_history=[[a,b] for a,b,_ in ts],opp_history=[[a,b] for a,b,_ in os],def_timeouts=dn,fouls=foul,opp_timeouts=on,opp_makes=made,x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)));rows.append(row)
assert len(source)==len(rows)+sum(exclusions.values())
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in ('p','ask','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'brier':float(loss[k][:,0].mean()) if len(rows) else None,'logloss':float(loss[k][:,1].mean()) if len(rows) else None,'mean':float(p.mean()) if len(rows) else None}
paired={};rng=np.random.default_rng(292);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[z]] for z in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 if not rows:continue
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
res={'prereg_commit':'26d266124','source':len(source),'scored':len(rows),'excluded':dict(exclusions),'history_problems':dict(problems),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'nonzero':sum(r['x']>0 for r in rows),'feature_range':[min((r['x'] for r in rows),default=None),max((r['x'] for r in rows),default=None)],'def_timeout_range':[min((r['def_timeouts'] for r in rows),default=None),max((r['def_timeouts'] for r in rows),default=None)],'off_timeout_range':[min((r['opp_timeouts'] for r in rows),default=None),max((r['opp_timeouts'] for r in rows),default=None)],'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
