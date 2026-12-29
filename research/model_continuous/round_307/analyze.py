#!/usr/bin/env python3
import collections, datetime as dt, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_307'); SRC=Path('research/model_continuous/round_208/rows.jsonl'); S=Path('data/nba_factors/summary_slim')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def team(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def clock(x):
 try:
  a=str(x).split(':'); v=float(a[0])*60+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else float(a[0]) if len(a)==1 else -1
  return v if 0<=v<=720 else None
 except (ValueError, TypeError): return None
def shot(e):
 typ=str(e.get('t','')).lower(); text=str(e.get('x','')).lower()
 return 'free throw' not in typ and any(x in typ for x in ('shot','jumper','layup','dunk','hook','tip')) and (' makes ' in text or ' misses ' in text)
source=[json.loads(line) for line in SRC.open()]; cache={}; hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')}; problems=collections.Counter()
def history(gid):
 if gid in cache:return cache[gid]
 path=S/(gid+'.json')
 try:
  j=json.loads(path.read_text()); hashes[str(path)]=sha(path); cs=j['competitors']; plays=j['plays']; ids={str(c['id']):team(c['abbr']) for c in cs}
  if str(j['id'])!=gid or len(cs)!=2 or len(ids)!=2 or len(set(ids.values()))!=2 or not isinstance(plays,list):raise ValueError()
  day=dt.datetime.fromisoformat(j['date'].replace('Z','+00:00')).date()
 except (OSError,ValueError,KeyError,TypeError):problems['invalid_history_file']+=1;cache[gid]=None;return None
 stats={t:collections.Counter() for t in ids.values()}
 for i,e in enumerate(plays):
  if not shot(e) or ' makes ' not in str(e.get('x','')).lower():continue
  scoring=ids.get(str(e.get('tm'))); per=e.get('p'); sec=clock(e.get('c'))
  if scoring not in stats or sec is None or not isinstance(per,int):problems['invalid_made_shot']+=1;continue
  conceding=next(t for t in stats if t!=scoring); turn=0;valid=True;last=sec
  for f in plays[i+1:]:
   if f.get('p')!=per:break
   c=clock(f.get('c'))
   if c is None or c>last:valid=False;break
   last=c
   if sec-c>12:break
   typ=str(f.get('t','')).lower()
   if 'turnover' in typ:
    ft=ids.get(str(f.get('tm')))
    if ft is None:valid=False
    else:turn=int(ft==conceding)
    break
   if shot(f) or any(z in typ for z in ('foul','rebound','end period','end of')):break
  if not valid:problems['invalid_opportunity_sequence']+=1;continue
  stats[scoring]['score_opps']+=1;stats[scoring]['forced']+=turn
  stats[conceding]['conceded_opps']+=1;stats[conceding]['committed']+=turn
 cache[gid]=(day,stats);return cache[gid]
rows=[]; exclusions=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':exclusions['date']+=1;continue
 histories=[]
 for key,tm in [('player_history',r['team']),('opponent_history',r['opponent'])]:
  acc=[];seen=set()
  for h in r[key]:
   day,gid=str(h[0]),str(h[1])
   if day>=r['game_date'] or gid in seen:problems['future_or_duplicate_history']+=1;continue
   seen.add(gid);v=history(gid)
   if v is None or team(tm) not in v[1]:problems['history_team_missing']+=1;continue
   if abs((v[0]-dt.date.fromisoformat(day)).days)>1:problems['history_date_mismatch']+=1;continue
   acc.append((day,gid,v[1][team(tm)]))
  histories.append(acc)
 ts,os=histories
 if len(ts)<5 or len(os)<5:exclusions['fewer_than_5_games']+=1;continue
 committed=sum(v['committed'] for _,_,v in ts); conceded=sum(v['conceded_opps'] for _,_,v in ts);forced=sum(v['forced'] for _,_,v in os);scored=sum(v['score_opps'] for _,_,v in os)
 if conceded<20 or scored<20:exclusions['fewer_than_20_opportunities']+=1;continue
 sign={'yes':1,'no':-1}.get(r['side'])
 if sign is None:exclusions['side']+=1;continue
 x=forced/scored*committed/conceded
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(team_history=[[a,b] for a,b,_ in ts],opp_history=[[a,b] for a,b,_ in os],committed=committed,conceded=conceded,forced=forced,scored=scored,x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)));rows.append(row)
assert len(source)==len(rows)+sum(exclusions.values())
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows}); loss={};metrics={}
for k in ('p','ask','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'brier':float(loss[k][:,0].mean()) if len(rows) else None,'logloss':float(loss[k][:,1].mean()) if len(rows) else None}
rng=np.random.default_rng(307);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[z]] for z in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 if not rows:continue
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
def extent(key):return [min((r[key] for r in rows),default=None),max((r[key] for r in rows),default=None)]
res={'prereg_commit':'faa2fbb34','source':len(source),'scored':len(rows),'excluded':dict(exclusions),'history_problems':dict(problems),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'nonzero':sum(r['x']>0 for r in rows),'feature_range':extent('x'),'forced_range':extent('forced'),'scored_opps_range':extent('scored'),'committed_range':extent('committed'),'conceded_range':extent('conceded'),'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
