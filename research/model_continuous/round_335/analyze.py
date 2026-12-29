#!/usr/bin/env python3
import collections, datetime, hashlib, json, math, re
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_335'); SRC=D.parent/'round_321/rows.jsonl'; ROOT=Path('data/nba_factors/summary_slim')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def alias(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def secs(s):
 try:
  a=str(s).split(':');return float(a[0]) if len(a)==1 else int(a[0])*60+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else None
 except (TypeError,ValueError):return None
def ft(e):return 'free throw' in str(e.get('t','')).lower()
def stop(e):
 t=str(e.get('t','')).lower();d=str(e.get('x','')).lower()
 return ft(e) or any(x in t for x in ('rebound','turnover','foul')) or (any(x in t for x in ('shot','jumper','layup','dunk','hook','tip shot')) and (' makes ' in d or ' misses ' in d))
hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')};cache={};issues=collections.Counter()
def game(gid):
 if gid in cache:return cache[gid]
 path=ROOT/(gid+'.json')
 try:
  j=json.loads(path.read_text());assert str(j['id'])==gid
  day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  ids={str(c['id']):alias(c['abbr']) for c in j['competitors']};assert len(ids)==2 and len(set(ids.values()))==2
  per=collections.defaultdict(list)
  for e in j['plays']:
   p=e.get('p');t=secs(e.get('c'))
   if not isinstance(p,int) or p<1 or t is None or not 0<=t<=(720 if p<=4 else 300):raise ValueError('clock')
   per[p].append((t,e))
  if not per or any(any(a[0]<b[0] for a,b in zip(es,es[1:])) for es in per.values()):raise ValueError('order')
  rows=[];local=collections.Counter()
  for es in per.values():
   parsed=[]
   for t,e in es:
    typ=str(e.get('t','')).lower(); team=ids.get(str(e.get('tm'))); d=str(e.get('x','')).lower()
    attempt=None
    if ft(e):
     m=re.search(r'free throw\s+(\d+)\s+of\s+(\d+)',d);ath=e.get('ath');made=1 if ' makes ' in d else 0 if ' misses ' in d else None
     if not m or not team or not isinstance(ath,list) or len(ath)!=1 or made is None or not 1<=int(m.group(1))<=int(m.group(2)):
      local['unparseable_free_throws']+=1
     else:attempt=(int(m.group(1)),int(m.group(2)),str(ath[0]),team,made);local['recognized_attempts']+=1
    parsed.append((t,e,typ,team,attempt))
   for i,(t,e,typ,team,a) in enumerate(parsed):
    if not a or a[4]:continue
    defense=next(v for v in ids.values() if v!=team)
    nxt=next((j for j in range(i+1,len(parsed)) if stop(parsed[j][1])),None)
    if a[:2]==(1,2) and nxt is not None:
     q=parsed[nxt];b=q[4]
     if q[0]==t and b and b[:2]==(2,2) and b[2:4]==a[2:4]:
      flag=any(v[0]==t and v[2]=='substitution' and v[3]==defense for v in parsed[i+1:nxt]);rows.append(('pair',defense,flag));local['eligible_pairs']+=1
    if a[0]==a[1]:
     success=nxt is not None and 'rebound' in parsed[nxt][2] and parsed[nxt][3]==team
     rows.append(('miss_final',team,success));local['missed_finals']+=1
  issues.update(local);hashes[str(path)]=sha(path);cache[gid]=(day,set(ids.values()),rows)
 except (OSError,ValueError,AssertionError,KeyError,TypeError):issues['invalid_game']+=1;cache[gid]=None
 return cache[gid]
source=[json.loads(s) for s in SRC.open()];rows=[];excluded=collections.Counter();support=[]
for r in source:
 if r['game_date']>='2026-11-29':excluded['date']+=1;continue
 p,ask,y=r['p'],r['ask'],r['hit'];sign={'yes':1,'no':-1}.get(r['side'])
 if not sign or not isinstance(y,int) or y not in (0,1) or not 0<p<1 or not 0<ask<1:excluded['invalid_side']+=1;continue
 histories=[]
 for key,team in [('player_history',alias(r['team'])),('opponent_history',alias(r['opponent']))]:
  hist=[];seen=set()
  for h in r[key]:
   day,gid=h['date'],str(h['game_id'])
   if day>=r['game_date'] or gid in seen:issues['future_or_duplicate']+=1;continue
   seen.add(gid);g=game(gid)
   if g is None or team not in g[1] or day!=g[0]:issues['date_or_team_mismatch']+=1;continue
   if key=='player_history':
    rel=[v for v in g[2] if v[0]=='miss_final' and v[1]==team]; d={'n':len(rel),'miss':sum(v[2] for v in rel)}
   else:
    rel=[v for v in g[2] if v[0]=='pair' and v[1]==team];d={'n':len(rel),'sub':sum(v[2] for v in rel)}
   hist.append({'date':day,'game_id':gid,**d})
  histories.append(hist)
 h1,h2=histories
 if len(h1)<5 or len(h2)<5:excluded['insufficient_games']+=1;continue
 zd=sum(h['n'] for h in h1);zn=sum(h['miss'] for h in h1);xd=sum(h['n'] for h in h2);xn=sum(h['sub'] for h in h2)
 support.append({'ticker':r['ticker'],'side':r['side'],'game':r['game'],'xd':xd,'xn':xn,'zd':zd,'zn':zn})
 if xd<10 or zd<10:excluded['insufficient_opportunities']+=1;continue
 x=xn/xd-.1;z=zn/zd-.1;base=math.log(p/(1-p))+sign*.2*(x+z);sig=lambda v:1/(1+math.exp(-v))
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(x=x,xnum=xn,xden=xd,z=z,znum=zn,zden=zd,player_history=h1,opponent_history=h2,control=sig(base),plus=sig(base+sign*.4*x*z),minus=sig(base-sign*.4*x*z));rows.append(row)
assert len(source)==len(rows)+sum(excluded.values())
(D/'support.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in support));(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
res={'source':len(source),'scored':len(rows),'exclusions':dict(excluded),'history_problems':dict(issues),'unique_historical_games':len(cache),'support':{'sides_defense_ge_10':sum(r['xd']>=10 for r in support),'sides_player_ge_10':sum(r['zd']>=10 for r in support)},'inputs_sha256':hashes}
if rows:
 y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
 for k in ['p','ask','control','plus','minus']:
  p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
 rng=np.random.default_rng(335);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else [];paired={}
 for a,b in [('p','ask'),('control','ask'),('plus','ask'),('minus','ask'),('plus','control'),('minus','control')]:
  d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None;paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
 res.update(games=len(games),dates=len({r['game_date'] for r in rows}),hits=int(sum(y)),sides=dict(collections.Counter(r['side'] for r in rows)),nonzero_interaction=sum(r['x']*r['z']!=0 for r in rows),ranges={k:[min(r[k] for r in rows),max(r[k] for r in rows)] for k in ['x','z','xnum','xden','znum','zden']},metrics=metrics,paired=paired)
(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
