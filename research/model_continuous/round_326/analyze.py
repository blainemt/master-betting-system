#!/usr/bin/env python3
import collections, datetime as dt, hashlib, json, math, re
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_326'); SRC=Path('research/model_continuous/round_307/rows.jsonl'); BASE=Path('data/nba_factors/summary_slim')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def team(v): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(v,v)
def norm(v): return ' '.join(str(v).lower().split())
def clock(v):
 try:
  parts=str(v).split(':'); x=float(parts[0])*60+float(parts[1]) if len(parts)==2 and 0<=float(parts[1])<60 else float(parts[0]) if len(parts)==1 else -1
  return x if 0<=x<=720 else None
 except (ValueError,TypeError): return None
def shot(e):
 t=norm(e.get('t','')); v=norm(e.get('x',''))
 return 'free throw' not in t and any(z in t for z in ('shot','jumper','layup','dunk','hook','tip')) and (' makes ' in v or ' misses ' in v)
source=[json.loads(x) for x in SRC.read_text().splitlines()]; hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')}; cache={}; issues=collections.Counter()
def history(gid):
 if gid in cache: return cache[gid]
 path=BASE/(gid+'.json')
 try:
  j=json.loads(path.read_text());hashes[str(path)]=sha(path); cs=j['competitors']; ids={str(c['id']):team(c['abbr']) for c in cs}; plays=j['plays']
  if str(j['id'])!=gid or len(cs)!=2 or len(ids)!=2 or len(set(ids.values()))!=2 or not isinstance(plays,list): raise ValueError('identity')
  day=dt.datetime.fromisoformat(j['date'].replace('Z','+00:00')).date()
 except (ValueError,KeyError,TypeError,OSError): issues['invalid_history_file']+=1;cache[gid]=None;return None
 stats={t:collections.Counter() for t in ids.values()}
 for i,e in enumerate(plays):
  if 'substitution' not in norm(e.get('t','')): continue
  m=re.fullmatch(r'(.+?) enters the game for (.+)',norm(e.get('x',''))); tm=ids.get(str(e.get('tm'))); sec=clock(e.get('c')); per=e.get('p')
  if not m or tm not in stats or sec is None or not isinstance(per,int): issues['invalid_substitution']+=1;continue
  entrant=m.group(1); last=sec;valid=True; found=0
  for f in plays[i+1:]:
   if f.get('p')!=per: break
   c=clock(f.get('c'))
   if c is None or c>last: valid=False;break
   last=c
   if sec-c>24:break
   typ=norm(f.get('t',''))
   if 'turnover' in typ:
    fteam=ids.get(str(f.get('tm')))
    if fteam is None: valid=False
    else: found=int(fteam==tm and re.search(r'(?<!\w)'+re.escape(entrant)+r'(?!\w)',norm(f.get('x',''))) is not None)
    break
   if 'substitution' in typ:
    fteam=ids.get(str(f.get('tm')))
    if fteam is None:valid=False;break
    if fteam==tm:break
   if shot(f) or any(z in typ for z in ('foul','rebound','end period','end of')):break
  if not valid: issues['invalid_opportunity_sequence']+=1;continue
  stats[tm]['opportunities']+=1;stats[tm]['turnovers']+=found
 cache[gid]=(day,stats);return cache[gid]
def sig(v):return 1/(1+math.exp(-v))
rows=[];ex=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':ex['target_date']+=1;continue
 acc=[];seen=set()
 for day,gid in r['team_history']:
  gid=str(gid)
  if day>=r['game_date'] or gid in seen:issues['future_or_duplicate_history']+=1;continue
  seen.add(gid);v=history(gid)
  if v is None or team(r['team']) not in v[1]:issues['history_team_missing']+=1;continue
  if abs((v[0]-dt.date.fromisoformat(day)).days)>1:issues['history_date_mismatch']+=1;continue
  acc.append((day,gid,v[1][team(r['team'])]))
 if len(acc)<5:ex['fewer_than_five_games']+=1;continue
 opps=sum(v['opportunities'] for _,_,v in acc);turns=sum(v['turnovers'] for _,_,v in acc)
 if opps<20 or r['scored']<20:ex['fewer_than_twenty_opportunities']+=1;continue
 if r['side'] not in ('yes','no') or r['hit'] not in (0,1) or not 0<r['p']<1 or not 0<r['ask']<1:ex['invalid_side']+=1;continue
 x=turns/opps;z=r['forced']/r['scored'];sign=1 if r['side']=='yes' else -1; base=math.log(r['p']/(1-r['p']))+sign*(.2*x+.2*z)
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','p','ask','hit','forced','scored')};row.update(history=[[a,b] for a,b,_ in acc],opportunities=opps,turnovers=turns,x=x,z=z,interaction=x*z,control=sig(base),plus=sig(base+sign*.4*x*z),minus=sig(base-sign*.4*x*z));rows.append(row)
assert len(source)==len(rows)+sum(ex.values())
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
res={'screened':len(source),'n':len(rows),'exclusions':dict(ex),'history_problems':dict(issues),'games':len({r['game'] for r in rows}),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'nonzero':sum(r['interaction']>0 for r in rows),'input_sha256':hashes}
if rows:
 for k in ('x','z','interaction','opportunities','turnovers'):res[k+'_range']=[min(r[k] for r in rows),max(r[k] for r in rows)]
if res['nonzero']:
 keys=('p','ask','control','plus','minus');y=np.array([r['hit'] for r in rows]);loss={};res['metrics']={}
 for k in keys:
  p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));res['metrics'][k]={'mean_p':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
 games=sorted({r['game'] for r in rows});inds=[np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games];rng=np.random.default_rng(326);draws=[np.concatenate([inds[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
 res['differences']={}
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
  res['differences'][a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='input_sha256'},indent=2))
