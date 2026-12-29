#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_331'); SRC=D.parent/'round_321/rows.jsonl'; ROOT=Path('data/nba_factors/summary_slim')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def alias(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def secs(c):
 try:
  a=str(c).split(':');return float(a[0]) if len(a)==1 else int(a[0])*60+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else None
 except (TypeError,ValueError):return None
def shot(e):
 t=str(e.get('t','')).lower();s=str(e.get('x','')).lower()
 return any(q in t for q in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and (' makes ' in s or ' misses ' in s)
def endpoint(e):
 t=str(e.get('t','')).lower();return shot(e) or any(q in t for q in ('rebound','turnover','foul','timeout'))
hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')};cache={};errors=collections.Counter()
def game(gid):
 if gid in cache:return cache[gid]
 path=ROOT/(gid+'.json')
 try:
  j=json.loads(path.read_text());assert str(j['id'])==gid
  day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  ids={str(c['id']):alias(c['abbr']) for c in j['competitors']};assert len(ids)==2 and len(set(ids.values()))==2
  periods=collections.defaultdict(list)
  for e in j['plays']:
   per=e.get('p');t=secs(e.get('c'))
   if not isinstance(per,int) or per<1 or t is None or not 0<=t<=(720 if per<=4 else 300):raise ValueError('clock')
   periods[per].append((t,e))
  if not periods or any(any(a[0]<b[0] for a,b in zip(es,es[1:])) for es in periods.values()):raise ValueError('order')
  stat={v:{'challenges':0,'substitutions':0,'opponent_challenges':0,'subsequent_makes':0} for v in ids.values()}
  for es in periods.values():
   def challenge(e):return 'challenge' in str(e.get('t','')).lower() or 'challenge' in str(e.get('x','')).lower()
   events=[(t,e) for t,e in es if endpoint(e) or challenge(e) or str(e.get('t','')).lower()=='substitution']
   seen=set()
   for i,(t,e) in enumerate(events):
    if not challenge(e):continue
    team=ids.get(str(e.get('tm')))
    if team is None:errors['unidentified_challenge_occurrences']+=1;continue
    key=(t,team)
    if key in seen:errors['collapsed_duplicate_challenges']+=1;continue
    seen.add(key);other=next(v for v in ids.values() if v!=team)
    stat[team]['challenges']+=1;stat[other]['opponent_challenges']+=1
    substituted=False
    for t1,e1 in events[i+1:]:
     typ=str(e1.get('t','')).lower();team1=ids.get(str(e1.get('tm')))
     if t1==t and challenge(e1):continue
     if typ=='substitution':
      if t1==t and team1==team:substituted=True
      continue
     if shot(e1) and team1==other and t-t1<=24 and ' makes ' in str(e1.get('x','')).lower():stat[other]['subsequent_makes']+=1
     break
    if substituted:stat[team]['substitutions']+=1
  hashes[str(path)]=sha(path);cache[gid]=(day,stat)
 except (OSError,ValueError,AssertionError,KeyError,TypeError):errors['invalid_game']+=1;cache[gid]=None
 return cache[gid]
source=[json.loads(s) for s in SRC.open()];rows=[];excluded=collections.Counter();support=[]
for r in source:
 if r['game_date']>='2026-11-29':excluded['date']+=1;continue
 p,ask,y=r['p'],r['ask'],r['hit'];sign={'yes':1,'no':-1}.get(r['side'])
 if not sign or not (isinstance(y,int) and y in (0,1) and 0<p<1 and 0<ask<1):excluded['invalid_side']+=1;continue
 histories=[]
 for key,team in [('player_history',alias(r['team'])),('opponent_history',alias(r['opponent']))]:
  hist=[];seen=set()
  for h in r[key]:
   day,gid=h['date'],str(h['game_id'])
   if day>=r['game_date'] or gid in seen:errors['future_or_duplicate']+=1;continue
   seen.add(gid);g=game(gid)
   if g is None or team not in g[1] or g[0]!=day:errors['missing_team_or_date_mismatch']+=1;continue
   hist.append({'date':day,'game_id':gid,**g[1][team]})
  histories.append(hist)
 h1,h2=histories
 if len(h1)<5 or len(h2)<5:excluded['insufficient_games']+=1;continue
 xd=sum(h['challenges'] for h in h1);xn=sum(h['substitutions'] for h in h1);zd=sum(h['opponent_challenges'] for h in h2);zn=sum(h['subsequent_makes'] for h in h2)
 support.append({'ticker':r['ticker'],'side':r['side'],'game':r['game'],'xd':xd,'xn':xn,'zd':zd,'zn':zn})
 if xd<2 or zd<2:excluded['insufficient_opportunities']+=1;continue
 x=xn/xd;z=zn/zd;base=math.log(p/(1-p))+sign*(.2*x+.2*z);sig=lambda v:1/(1+math.exp(-v))
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','p','ask','hit')};row.update(x=x,xnum=xn,xden=xd,z=z,znum=zn,zden=zd,team_history=h1,opponent_history=h2,control=sig(base),plus=sig(base+sign*.4*x*z),minus=sig(base-sign*.4*x*z));rows.append(row)
assert len(source)==len(rows)+sum(excluded.values())
(D/'support.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in support))
if not rows:
 res={'source':len(source),'scored':0,'exclusions':dict(excluded),'history_problems':dict(errors),'unique_historical_games':len(cache),'support':{'sides_with_2_x':sum(r['xd']>=2 for r in support),'sides_with_2_z':sum(r['zd']>=2 for r in support),'max_x':max((r['xd'] for r in support),default=0),'max_z':max((r['zd'] for r in support),default=0)},'inputs_sha256':hashes}
 (D/'rows.jsonl').write_text('');(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2));raise SystemExit
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
rng=np.random.default_rng(331);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
res={'source':len(source),'scored':len(rows),'exclusions':dict(excluded),'history_problems':dict(errors),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'sides':dict(collections.Counter(r['side'] for r in rows)),'nonzero_interaction':sum(r['x']*r['z']>0 for r in rows),'ranges':{k:[min(r[k] for r in rows),max(r[k] for r in rows)] for k in ['x','z','xnum','xden','znum','zden']},'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
