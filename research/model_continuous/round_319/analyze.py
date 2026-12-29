#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_319'); SRC=D.parent/'round_208/rows.jsonl'; ROOT=Path('data/nba_factors/summary_slim')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def alias(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def seconds(v):
 try:
  z=str(v).split(':')
  if len(z)==1:return float(z[0])
  if len(z)==2 and 0<=float(z[1])<60:return int(z[0])*60+float(z[1])
 except (ValueError,TypeError):pass
 return None
def isshot(e):
 t=str(e.get('t','')).lower();s=str(e.get('x','')).lower()
 return any(k in t for k in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in t and (' makes ' in s or ' misses ' in s)
hashes={str(SRC):sha(SRC),str(D/'PREREG.md'):sha(D/'PREREG.md')};cache={};issues=collections.Counter()
def getgame(gid):
 if gid in cache:return cache[gid]
 p=ROOT/(gid+'.json')
 try:
  j=json.loads(p.read_text()); ids={str(c['id']):alias(c['abbr']) for c in j['competitors']}; assert len(j['competitors'])==2 and len(ids)==2 and len(set(ids.values()))==2
  date=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat(); pp=collections.defaultdict(list)
  for e in j['plays']:
   per=e.get('p');s=seconds(e.get('c'))
   if not isinstance(per,int) or per<1 or s is None or not 0<=s<=(720 if per<=4 else 300):raise ValueError('period or clock')
   pp[per].append((s,e))
  if not pp or any(any(a[0]<b[0] for a,b in zip(es,es[1:])) for es in pp.values()):raise ValueError('event order')
  hashes[str(p)]=sha(p);cache[gid]=(date,ids,dict(pp))
 except (OSError,ValueError,AssertionError,KeyError,TypeError):issues['invalid_game']+=1;cache[gid]=None
 return cache[gid]
def blocks(ev,ids):
 out=[]; i=0
 while i<len(ev):
  t,e=ev[i]; team=ids.get(str(e.get('tm')))
  if str(e.get('t','')).lower()!='substitution':i+=1;continue
  if team is None:raise ValueError('unknown substitution team')
  k=i+1
  while k<len(ev) and ev[k][0]==t and str(ev[k][1].get('t','')).lower()=='substitution' and ids.get(str(ev[k][1].get('tm')))==team:k+=1
  shot=None
  for s,f in ev[k:]:
   typ=str(f.get('t','')).lower()
   if t-s>12 or typ=='substitution' or 'end period' in typ or 'end of' in typ:break
   if isshot(f):
    shot=ids.get(str(f.get('tm')))
    if shot is None:raise ValueError('unknown shot team')
    break
  out.append((k-1,team,shot));i=k
 return out
def player(g,team,pid):
 _,ids,pp=g
 if team not in ids.values():return None
 num=den=mins=valid=0
 for per,ev in pp.items():
  acts={};bad=False
  for i,(s,e) in enumerate(ev):
   ath=[str(a) for a in (e.get('ath') or [])]
   if pid not in ath:continue
   if str(e.get('t','')).lower()=='substitution':
    if len(ath)!=2 or ath[0]==ath[1] or ' enters the game for ' not in str(e.get('x','')).lower() or ids.get(str(e.get('tm')))!=team:bad=True;break
    acts[i]='in' if ath[0]==pid else 'out'
   else:acts[i]='event'
  if bad:issues['invalid_player_period']+=1;continue
  if not acts:issues['unknown_player_period']+=1;continue
  state=next(iter(acts.values()))!='in';prev=720 if per<=4 else 300;elapsed=0;states={}
  for i,(s,e) in enumerate(ev):
   if state:elapsed+=prev-s
   prev=s;a=acts.get(i)
   if a=='in':
    if state:bad=True;break
    state=True
   elif a=='out':
    if not state:bad=True;break
    state=False
   elif a=='event' and not state:bad=True;break
   states[i]=state
  if bad:issues['invalid_player_period']+=1;continue
  if state:elapsed+=prev
  try:bs=blocks(ev,ids)
  except ValueError:issues['invalid_blocks_period']+=1;continue
  valid+=1;mins+=elapsed/60
  for idx,tm,sh in bs:
   if tm==team and states[idx]:den+=1;num+=int(sh is not None and sh!=team)
 return {'minutes':mins,'opportunities':den,'shots':num,'valid_periods':valid}
def opponent(g,team):
 _,ids,pp=g
 if team not in ids.values():return None
 den=num=0
 try:
  for ev in pp.values():
   for _,tm,sh in blocks(ev,ids):
    if tm!=team:den+=1;num+=int(sh==team)
 except ValueError:issues['invalid_opponent_game']+=1;return None
 return {'opportunities':den,'shots':num}
source=[json.loads(s) for s in SRC.open()];rows=[];ex=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':ex['date']+=1;continue
 p,ask,y=r['p'],r['ask'],r['hit'];sign={'yes':1,'no':-1}.get(r['side'])
 if not sign or not isinstance(y,int) or y not in (0,1) or not 0<p<1 or not 0<ask<1:ex['invalid_side']+=1;continue
 hs=[]
 for key,team,fn in [('player_history',alias(r['team']),'p'),('opponent_history',alias(r['opponent']),'o')]:
  seen=set();history=[]
  for h in r[key]:
   date,gid=str(h[0]),str(h[1])
   if date>=r['game_date'] or gid in seen:issues['future_or_duplicate_history']+=1;continue
   seen.add(gid);g=getgame(gid)
   if not g or g[0]!=date:issues['missing_or_date_mismatch']+=1;continue
   v=player(g,team,str(r['player_id'])) if fn=='p' else opponent(g,team)
   if v is None or (fn=='p' and v['minutes']<5):continue
   history.append({'date':date,'game_id':gid,'value':v})
  hs.append(history)
 a,b=hs
 if len(a)<5 or len(b)<5:ex['fewer_than_5_games']+=1;continue
 xd=sum(h['value']['opportunities'] for h in a);zd=sum(h['value']['opportunities'] for h in b)
 if xd<20 or zd<20:ex['fewer_than_20_opportunities']+=1;continue
 xn=sum(h['value']['shots'] for h in a);zn=sum(h['value']['shots'] for h in b);x=xn/xd;z=zn/zd
 logistic=lambda v:1/(1+math.exp(-v));base=math.log(p/(1-p))+sign*(.2*x+.2*z)
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(x=x,z=z,xnum=xn,xden=xd,znum=zn,zden=zd,player_history=a,opponent_history=b,control=logistic(base),plus=logistic(base+sign*.4*x*z),minus=logistic(base-sign*.4*x*z));rows.append(row)
assert len(source)==len(rows)+sum(ex.values())
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in ['p','ask','control','plus','minus']:
 v=np.array([r[k] for r in rows]);q=np.clip(v,.001,.999);loss[k]=np.column_stack(((v-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'mean':float(v.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
rng=np.random.default_rng(319);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
paired={}
for a,b in [('p','ask'),('control','ask'),('plus','control'),('minus','control'),('plus','ask'),('minus','ask')]:
 v=loss[a]-loss[b];ci=np.quantile([v[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
res={'source':len(source),'scored':len(rows),'exclusions':dict(ex),'issues':dict(issues),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'sides':dict(collections.Counter(r['side'] for r in rows)),'ranges':{k:[min(r[k] for r in rows),max(r[k] for r in rows)] for k in ('x','z','xnum','xden','znum','zden')},'nonzero':sum(r['x']*r['z']>0 for r in rows),'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
