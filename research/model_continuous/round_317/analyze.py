#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np

D=Path('research/model_continuous/round_317'); SRC=D.parent/'round_208/rows.jsonl'; ROOT=Path('data/nba_factors/summary_slim')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def alias(s): return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def secs(s):
 try:
  x=str(s).split(':'); return float(x[0]) if len(x)==1 else int(x[0])*60+float(x[1]) if len(x)==2 and 0<=float(x[1])<60 else None
 except (TypeError, ValueError): return None

def shot(e):
 t=str(e.get('t','')).lower(); x=str(e.get('x','')).lower()
 return any(z in t for z in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and (' makes ' in x or ' misses ' in x)
cache={}; hashes={str(SRC):digest(SRC),str(D/'PREREG.md'):digest(D/'PREREG.md')}; issues=collections.Counter()
def game(gid):
 if gid in cache:return cache[gid]
 path=ROOT/(gid+'.json')
 try:
  j=json.loads(path.read_text()); ids={str(c['id']):alias(c['abbr']) for c in j['competitors']}; assert len(ids)==2 and len(set(ids.values()))==2
  pp=collections.defaultdict(list)
  for e in j['plays']:
   per=e.get('p'); s=secs(e.get('c'))
   if not isinstance(per,int) or per<1 or s is None or s<0 or s>(720 if per<=4 else 300): raise ValueError('bad period or clock')
   pp[per].append((s,e))
  if not pp: raise ValueError('empty plays')
  if any(any(a[0]<b[0] for a,b in zip(ev,ev[1:])) for ev in pp.values()): raise ValueError('clock order')
  hashes[str(path)]=digest(path); cache[gid]=(ids,dict(pp)); return cache[gid]
 except (OSError, ValueError, AssertionError, KeyError, TypeError):
  issues['invalid_game']+=1;cache[gid]=None;return None

def quicks(ev,ids,off):
 result=[]
 for i in range(1,len(ev)):
  s,e=ev[i]; prior_s,prior=ev[i-1]
  if str(prior.get('t','')).lower()=='defensive rebound' and ids.get(str(prior.get('tm')))==off and ids.get(str(e.get('tm')))==off and 0<=prior_s-s<=8 and shot(e):result.append(i)
 return result

def player_game(gid,team,pid):
 g=game(gid)
 if not g:return None
 ids,periods=g
 if team not in ids.values():return None
 opp=next(t for t in ids.values() if t!=team); mins=0.; qs=0; valid=0
 for per,ev in periods.items():
  acts=[]; bad=False
  for i,(s,e) in enumerate(ev):
   ath=[str(a) for a in (e.get('ath') or [])]
   if pid not in ath:continue
   if str(e.get('t','')).lower()=='substitution':
    if len(ath)!=2 or ' enters the game for ' not in str(e.get('x','')).lower() or ids.get(str(e.get('tm')))!=team or ath[0]==ath[1]:bad=True;break
    action='in' if ath[0]==pid else 'out'
   else:
    action='event'
   acts.append((i,s,action))
  if bad or not acts:continue
  state=acts[0][2]!='in'; start=720 if per<=4 else 300; last=float(start); on=0.; states={}; ai=0
  for i,(s,e) in enumerate(ev):
   if state:on+=last-s
   last=s
   if ai<len(acts) and acts[ai][0]==i:
    action=acts[ai][2];ai+=1
    if action=='in':
     if state:bad=True;break
     state=True
    elif action=='out':
     if not state:bad=True;break
     state=False
    elif not state:bad=True;break
   states[i]=state
  if bad:continue
  if state:on+=last
  mins+=on/60; qs+=sum(states[i] for i in quicks(ev,ids,opp));valid+=1
 return {'minutes':mins,'shots':qs,'periods':valid}

def opp_game(gid,team):
 g=game(gid)
 if not g:return None
 ids,periods=g
 if team not in ids.values():return None
 return sum(len(quicks(ev,ids,team)) for ev in periods.values())

source=[json.loads(x) for x in SRC.open()]; rows=[]; exclusions=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':exclusions['date']+=1;continue
 p=r['p']; ask=r['ask']; y=r['hit']; sign={'yes':1,'no':-1}.get(r['side'])
 if not sign or not (isinstance(y,int) and y in (0,1) and 0<p<1 and 0<ask<1):exclusions['invalid_side']+=1;continue
 players=[]; opponents=[]
 for key,team,dest,kind in [('player_history',alias(r['team']),players,'p'),('opponent_history',alias(r['opponent']),opponents,'o')]:
  seen=set()
  for h in r[key]:
   day,gid=str(h[0]),str(h[1])
   if day>=r['game_date'] or gid in seen:issues['future_or_duplicate_history']+=1;continue
   seen.add(gid); v=player_game(gid,team,str(r['player_id'])) if kind=='p' else opp_game(gid,team)
   if v is None:continue
   if kind=='p' and v['minutes']<5:continue
   dest.append({'date':day,'game_id':gid,'value':v})
 if len(players)<5:exclusions['insufficient_player_history']+=1;continue
 if len(opponents)<5:exclusions['insufficient_opponent_history']+=1;continue
 mins=sum(a['value']['minutes'] for a in players); nshots=sum(a['value']['shots'] for a in players); other=sum(a['value'] for a in opponents); x=nshots/mins; z=other/len(opponents)
 logit=math.log(p/(1-p)); logistic=lambda t:1/(1+math.exp(-t)); base=logit+sign*(.05*x+.005*z)
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(x=x,z=z,known_minutes=mins,opponent_quick_shots=nshots,opponent_history_shots=other,player_history=players,opponent_history=opponents,control=logistic(base),plus=logistic(base+sign*.05*x*z),minus=logistic(base-sign*.05*x*z));rows.append(row)
assert len(source)==len(rows)+sum(exclusions.values())
y=np.array([r['hit'] for r in rows]); games=sorted({r['game'] for r in rows}); loss={}; metrics={}
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(p.mean()) if len(rows) else None,'brier':float(loss[k][:,0].mean()) if len(rows) else None,'logloss':float(loss[k][:,1].mean()) if len(rows) else None}
rng=np.random.default_rng(317); index={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([index[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('control','ask'),('plus','control'),('minus','control'),('plus','ask'),('minus','ask')]:
 if not rows:continue
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
def span(k):return [min((r[k] for r in rows),default=None),max((r[k] for r in rows),default=None)]
res={'source':len(source),'scored':len(rows),'exclusions':dict(exclusions),'history_problems':dict(issues),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'x_range':span('x'),'z_range':span('z'),'minutes_range':span('known_minutes'),'nonzero_interactions':sum(r['x']*r['z']>0 for r in rows),'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
