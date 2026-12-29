#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_345'); SRC=D.parent/'round_320/rows.jsonl'; ROOT=Path('data/nba_factors/summary_slim')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def alias(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def secs(c):
 try:
  a=str(c).split(':');return float(a[0]) if len(a)==1 else int(a[0])*60+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else None
 except (TypeError,ValueError):return None
def shot(e):
 t=str(e.get('t','')).lower();s=str(e.get('x','')).lower()
 return any(x in t for x in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and (' makes ' in s or ' misses ' in s)
hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')}; cache={}; problems=collections.Counter()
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
  stats={v:{'opp_rebounds':0,'def_foul':0,'own_rebounds':0,'quick_make':0} for v in ids.values()}
  for events in periods.values():
   for i,(t,e) in enumerate(events):
    if str(e.get('t','')).strip().lower() != 'offensive rebound':continue
    team=ids.get(str(e.get('tm')))
    if team is None:problems['unidentified_rebound']+=1;continue
    defense=next(v for v in ids.values() if v!=team);stats[team]['own_rebounds']+=1;stats[defense]['opp_rebounds']+=1
    if i+1<len(events):
     nt,n=events[i+1]
     if nt==t and str(n.get('t','')).strip().lower()=='loose ball foul' and ids.get(str(n.get('tm')))==defense:stats[defense]['def_foul']+=1
    for s,f in events[i+1:]:
     ft=str(f.get('t','')).lower();fx=str(f.get('x','')).lower()
     if t-s>12 or 'rebound' in ft or 'turnover' in ft:break
     if shot(f):
      if ids.get(str(f.get('tm')))==team and ' makes ' in fx:stats[team]['quick_make']+=1
      break
  hashes[str(path)]=sha(path);cache[gid]=(day,stats)
 except (OSError,ValueError,AssertionError,KeyError,TypeError) as e:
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
  for h in r[key]:
   day,gid=str(h['date']),str(h['game_id'])
   if day>=r['game_date'] or gid in seen:problems['future_or_duplicate']+=1;continue
   seen.add(gid);g=game(gid)
   if g is None or team not in g[1] or g[0]!=day:problems['missing_team_or_date_mismatch']+=1;continue
   hist.append({'date':day,'game_id':gid,'value':g[1][team]})
  histories.append(hist)
 a,b=histories
 if len(a)<5 or len(b)<5:excluded['insufficient_games']+=1;continue
 xden=sum(h['value']['opp_rebounds'] for h in a);zden=sum(h['value']['own_rebounds'] for h in b)
 if xden<20 or zden<20:excluded['insufficient_opportunities']+=1;continue
 xnum=sum(h['value']['def_foul'] for h in a);znum=sum(h['value']['quick_make'] for h in b);x=xnum/xden;z=znum/zden
 logit=math.log(p/(1-p));sigmoid=lambda v:1/(1+math.exp(-v));base=logit+sign*(x+z)
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(x=x,z=z,xnum=xnum,xden=xden,znum=znum,zden=zden,player_history=a,opponent_history=b,control=sigmoid(base),plus=sigmoid(base+sign*5*x*z),minus=sigmoid(base-sign*5*x*z));rows.append(row)
assert len(source)==len(rows)+sum(excluded.values())
support_games={r['game'] for r in rows if r['xnum']*r['znum']>0}
supported=len(rows)>=10 and len(support_games)>=5
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in (['p','ask','control','plus','minus'] if supported else ['p','ask']):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
rng=np.random.default_rng(345);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in ([('p','ask'),('control','ask'),('plus','control'),('minus','control'),('plus','ask'),('minus','ask')] if supported else [('p','ask')]):
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
def span(k):return [min(r[k] for r in rows),max(r[k] for r in rows)]
res={'source':len(source),'scored':len(rows),'exclusions':dict(excluded),'history_problems':dict(problems),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'sides':dict(collections.Counter(r['side'] for r in rows)),'interaction_supported':supported,'nonzero_interaction_games':len(support_games),'nonzero_x':sum(r['xnum']>0 for r in rows),'nonzero_z':sum(r['znum']>0 for r in rows),'nonzero_interaction':sum(r['x']*r['z']>0 for r in rows),'ranges':{k:span(k) for k in ['x','z','xnum','xden','znum','zden']},'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
