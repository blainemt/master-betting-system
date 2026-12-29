#!/usr/bin/env python3
import collections, datetime, hashlib, json, math, re
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_322'); SRC=D.parent/'round_208/rows.jsonl'; ROOT=Path('data/nba_factors/summary_slim')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def alias(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def secs(c):
 try:
  a=str(c).split(':'); return float(a[0]) if len(a)==1 else int(a[0])*60+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else None
 except (TypeError,ValueError):return None
def shot(e):
 t=str(e.get('t','')).lower();s=str(e.get('x','')).lower()
 return any(x in t for x in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and (' makes ' in s or ' misses ' in s)
hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')};cache={};problems=collections.Counter()
def game(gid):
 if gid in cache:return cache[gid]
 path=ROOT/(gid+'.json')
 try:
  j=json.loads(path.read_text());assert str(j['id'])==gid
  day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  ids={str(c['id']):alias(c['abbr']) for c in j['competitors']}; assert len(ids)==2 and len(set(ids.values()))==2
  periods=collections.defaultdict(list)
  for e in j['plays']:
   per=e.get('p');s=secs(e.get('c'))
   if not isinstance(per,int) or per<1 or s is None or not 0<=s<=(720 if per<=4 else 300):raise ValueError('clock')
   periods[per].append((s,e))
  if not periods or any(any(a[0]<b[0] for a,b in zip(es,es[1:])) for es in periods.values()):raise ValueError('order')
  stats={v:{'def_rebounds':0,'subs':0,'off_rebounds':0,'shooters':collections.Counter(),'unknown_shots':0} for v in ids.values()}
  for events in periods.values():
   for i,(t,e) in enumerate(events):
    if 'offensive rebound' not in str(e.get('x','')).lower():continue
    offense=ids.get(str(e.get('tm')))
    if offense is None:problems['unidentified_rebound']+=1;continue
    defense=next(v for v in ids.values() if v!=offense)
    stats[defense]['def_rebounds']+=1;stats[offense]['off_rebounds']+=1
    response=False
    for later,f in events[i+1:]:
     typ=str(f.get('t','')).lower()
     if t-later>14:break
     fteam=ids.get(str(f.get('tm')))
     if 'substitution' in typ and fteam==defense:response=True
     if shot(f):
      m=re.match(r'^\s*(.+?)\s+(?:makes|misses)\s+',str(f.get('x','')),re.IGNORECASE)
      if fteam==offense and m:
       name=' '.join(m.group(1).casefold().split());stats[offense]['shooters'][name]+=1
      else:stats[offense]['unknown_shots']+=1
      break
     if any(k in typ for k in ('turnover','foul','rebound','end period','end of')):break
    stats[defense]['subs']+=int(response)
  hashes[str(path)]=sha(path);cache[gid]=(day,stats)
 except (OSError,ValueError,AssertionError,KeyError,TypeError):
  problems['invalid_game']+=1;cache[gid]=None
 return cache[gid]
source=[json.loads(s) for s in SRC.open()];rows=[];excluded=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':excluded['date']+=1;continue
 p,ask,y=r['p'],r['ask'],r['hit'];sign={'yes':1,'no':-1}.get(r['side'])
 if not sign or not (isinstance(y,int) and y in (0,1) and 0<p<1 and 0<ask<1):excluded['invalid_side']+=1;continue
 histories=[]
 for key,team in [('player_history',alias(r['team'])),('opponent_history',alias(r['opponent']))]:
  seen=set();hist=[]
  for day,gid,*_ in r[key]:
   day,gid=str(day),str(gid)
   if day>=r['game_date'] or gid in seen:problems['future_or_duplicate']+=1;continue
   seen.add(gid);g=game(gid)
   if g is None or team not in g[1] or g[0]!=day:problems['missing_team_or_date_mismatch']+=1;continue
   hist.append({'date':day,'game_id':gid,'value':g[1][team]})
  histories.append(hist)
 a,b=histories
 if len(a)<5 or len(b)<5:excluded['insufficient_games']+=1;continue
 xden=sum(h['value']['def_rebounds'] for h in a);oden=sum(h['value']['off_rebounds'] for h in b)
 if xden<20 or oden<20:excluded['insufficient_rebounds']+=1;continue
 xnum=sum(h['value']['subs'] for h in a);shooters=collections.Counter()
 for h in b:shooters.update(h['value']['shooters'])
 n=sum(shooters.values())
 if n<20:excluded['insufficient_identified_shots']+=1;continue
 x=xnum/xden;z=sum((v/n)**2 for v in shooters.values()); logit=math.log(p/(1-p));sigmoid=lambda v:1/(1+math.exp(-v));base=logit+sign*(.2*x+.2*z)
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(x=x,z=z,xnum=xnum,xden=xden,off_rebounds=oden,shot_n=n,shooters=dict(shooters),unknown_shots=sum(h['value']['unknown_shots'] for h in b),player_history=a,opponent_history=b,control=sigmoid(base),plus=sigmoid(base+sign*.4*x*z),minus=sigmoid(base-sign*.4*x*z));rows.append(row)
assert len(source)==len(rows)+sum(excluded.values())
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())} if len(rows) else None
rng=np.random.default_rng(322);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('control','ask'),('plus','control'),('minus','control'),('plus','ask'),('minus','ask')]:
 if not len(rows):continue
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
def span(k):return [min((r[k] for r in rows),default=None),max((r[k] for r in rows),default=None)]
res={'prereg_commit':'6c39b3026','source':len(source),'scored':len(rows),'exclusions':dict(excluded),'history_problems':dict(problems),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'sides':dict(collections.Counter(r['side'] for r in rows)),'nonzero_interaction':sum(r['x']*r['z']>0 for r in rows),'ranges':{k:span(k) for k in ['x','z','xnum','xden','off_rebounds','shot_n','unknown_shots']},'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
