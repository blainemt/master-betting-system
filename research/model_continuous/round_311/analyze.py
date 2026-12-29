#!/usr/bin/env python3
import collections, datetime as dt, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_311'); SRC=Path('research/model_continuous/round_208/rows.jsonl'); S=Path('data/nba_factors/summary_slim')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def team(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def clock(x):
 try:
  a=str(x).split(':'); v=float(a[0])*60+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else float(a[0]) if len(a)==1 else -1
  return v if 0<=v<=720 else None
 except (ValueError,TypeError):return None
def shot(e):
 t=str(e.get('t','')).lower();x=str(e.get('x','')).lower()
 return 'free throw' not in t and any(z in t for z in ('shot','jumper','layup','dunk','hook','tip')) and (' makes ' in x or ' misses ' in x)
source=[json.loads(x) for x in SRC.open()];cache={};problems=collections.Counter();hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')}
def history(gid):
 if gid in cache:return cache[gid]
 path=S/(gid+'.json')
 try:
  j=json.loads(path.read_text());hashes[str(path)]=sha(path);cs=j['competitors'];plays=j['plays'];ids={str(c['id']):team(c['abbr']) for c in cs}
  if str(j['id'])!=gid or len(cs)!=2 or len(ids)!=2 or len(set(ids.values()))!=2 or not isinstance(plays,list):raise ValueError()
  day=dt.datetime.fromisoformat(j['date'].replace('Z','+00:00')).date()
 except (OSError,ValueError,KeyError,TypeError):problems['invalid_history_file']+=1;cache[gid]=None;return None
 windows=[];seen=set()
 for i,e in enumerate(plays):
  if e.get('t')!='Ejection':continue
  per=e.get('p');sec=clock(e.get('c')); tm=ids.get(str(e.get('tm')))
  if not isinstance(per,int) or not 1<=per<=4 or sec is None or sec<120 or tm is None:problems['ineligible_ejection']+=1;continue
  key=(per,sec,tm)
  if key in seen:problems['duplicate_ejection_window']+=1;continue
  seen.add(key);subs=shots=0;last=sec;valid=True
  for f in plays[i+1:]:
   if f.get('p')!=per:break
   c=clock(f.get('c'))
   if c is None or c>last:valid=False;break
   last=c
   if sec-c>120:break
   typ=str(f.get('t','')).lower()
   if 'substitution' in typ or shot(f):
    ft=ids.get(str(f.get('tm')))
    if ft is None:valid=False;break
    if 'substitution' in typ and ft==tm:subs+=1
    if shot(f):shots+=1
  if not valid:problems['invalid_window']+=1;continue
  opponent=next(t for t in ids.values() if t!=tm)
  windows.append({'gid':gid,'period':per,'clock':sec,'ejected_team':tm,'opponent':opponent,'subs':subs,'shots':shots})
 cache[gid]=(day,ids,windows);return cache[gid]
rows=[];excluded=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':excluded['date']+=1;continue
 p=r['p'];ask=r['ask'];y=r['hit']
 if not (isinstance(p,(float,int)) and 0<p<1 and isinstance(ask,(float,int)) and 0<ask<1 and y in (0,1)):excluded['invalid_side']+=1;continue
 groups=[]
 for key,tm,role in [('player_history',r['team'],'ejected_team'),('opponent_history',r['opponent'],'opponent')]:
  acc=[];seen=set()
  for h in r[key]:
   day,gid=str(h[0]),str(h[1])
   if day>=r['game_date'] or gid in seen:problems['future_or_duplicate_history']+=1;continue
   seen.add(gid);v=history(gid)
   if v is None or team(tm) not in v[1].values():problems['history_team_missing']+=1;continue
   if abs((v[0]-dt.date.fromisoformat(day)).days)>1:problems['history_date_mismatch']+=1;continue
   acc.extend(w for w in v[2] if w[role]==team(tm))
  groups.append(acc)
 own,opp=groups
 if not own:excluded['no_own_ejection_window']+=1;continue
 if not opp:excluded['no_opponent_ejection_window']+=1;continue
 a=sum(w['subs'] for w in own)/len(own)/10;b=sum(w['shots'] for w in opp)/len(opp)/10;x=a*b;z=math.log(p/(1-p))
 logistic=lambda z:1/(1+math.exp(-z))
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')}
 row.update(own=own,opp=opp,a=a,b=b,x=x,plus=logistic(z+.05*x),minus=logistic(z-.05*x),plus_main=logistic(z+.05*a),minus_main=logistic(z-.05*a));rows.append(row)
assert len(source)==len(rows)+sum(excluded.values())
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in ('p','ask','plus','minus','plus_main','minus_main'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'brier':float(loss[k][:,0].mean()) if rows else None,'logloss':float(loss[k][:,1].mean()) if rows else None}
rng=np.random.default_rng(311);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[z]] for z in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('plus','ask'),('minus','ask'),('plus','plus_main'),('minus','minus_main')]:
 if not rows:continue
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
res={'prereg_commit':'331566977','source':len(source),'scored':len(rows),'excluded':dict(excluded),'history_problems':dict(problems),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'mean_p':float(np.mean([r['p'] for r in rows])) if rows else None,'mean_ask':float(np.mean([r['ask'] for r in rows])) if rows else None,'nonzero':sum(r['x']>0 for r in rows),'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
