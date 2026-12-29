#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

D=Path('research/model_continuous/round_306'); SRC=Path('research/model_continuous/round_208/rows.jsonl'); TEAM=Path('data/nba_factors/team_games.pkl'); S=Path('data/nba_factors/summary_slim')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def norm(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def clk(x):
 try:
  a=str(x).split(':'); v=float(a[0]) if len(a)==1 else 60*int(a[0])+float(a[1]) if len(a)==2 and 0<=float(a[1])<60 else -1
  return v if 0<=v<=720 else None
 except (TypeError, ValueError):return None
source=[json.loads(x) for x in SRC.open()]; df=pd.read_pickle(TEAM)[['gid','team','date','travel_miles']].copy(); df['gid']=df.gid.astype(str);df['team']=df.team.map(norm)
groups={k:g for k,g in df.groupby(['gid','team'],sort=False)}; del df
hashes={str(p):sha(p) for p in (SRC,TEAM,D/'PREREG.md')}; cache={}; issues=collections.Counter()
def game(gid,tm,expected):
 key=(gid,tm,expected)
 if key in cache:return cache[key]
 g=groups.get((gid,tm))
 if g is None or len(g)!=1:issues['missing_or_duplicate_team_game']+=1;cache[key]=None;return None
 tr=g.iloc[0].travel_miles
 try: tr=float(tr)
 except (TypeError,ValueError):tr=float('nan')
 if not math.isfinite(tr) or tr<0:issues['invalid_travel']+=1;cache[key]=None;return None
 p=S/(gid+'.json')
 try:
  j=json.loads(p.read_text());hashes[str(p)]=sha(p); actual=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();cs=j['competitors']; plays=j['plays']; ids={str(c['id']):norm(c['abbr']) for c in cs}; home=[norm(c['abbr']) for c in cs if c['homeAway']=='home'];away=[norm(c['abbr']) for c in cs if c['homeAway']=='away']
  if actual!=expected or str(g.iloc[0].date)[:10]!=expected or len(ids)!=2 or len(home)!=1 or len(away)!=1 or tm not in ids.values() or not isinstance(plays,list):raise ValueError()
 except (OSError,KeyError,ValueError,TypeError):issues['invalid_game']+=1;cache[key]=None;return None
 target_index=0 if tm==home[0] else 1; prev=None;period=None;score=None;scorer=None;run=0;reached=False; opportunities=[]
 for i,e in enumerate(plays):
  try: per=int(e['p']); t=clk(e['c']); hs=int(e['h']); a=int(e['a'])
  except (KeyError,ValueError,TypeError):t=None
  if t is None: issues['invalid_event']+=1;prev=period=score=scorer=None;run=0;reached=False;continue
  if period!=per:
   period=per;prev=t;score=(hs,a);scorer=None;run=0;reached=False;continue
  dh=hs-score[0];da=a-score[1]
  if t>prev or dh<0 or da<0 or (dh>0 and da>0):
   issues['inconsistent_event']+=1;prev=t;score=(hs,a);scorer=None;run=0;reached=False;continue
  prev=t;score=(hs,a)
  if not (dh or da):continue
  who=0 if dh else 1; delta=dh or da
  if scorer!=who:scorer=who;run=0;reached=False
  run+=delta
  if who==target_index or reached or run<6:continue
  reached=True;valid=True;response=0;last=t;lastscore=(hs,a)
  for e2 in plays[i+1:]:
   try:p2=int(e2['p']);t2=clk(e2['c']);s2=(int(e2['h']),int(e2['a']))
   except (ValueError,KeyError,TypeError):valid=False;break
   if p2!=per:break
   if t2 is None or t2>last or s2[0]<lastscore[0] or s2[1]<lastscore[1] or (s2[0]>lastscore[0] and s2[1]>lastscore[1]):valid=False;break
   if t-t2>60:break
   if s2!=lastscore:break
   if 'timeout' in str(e2.get('t','')).lower():
    timeout_team=ids.get(str(e2.get('tm')))
    if timeout_team is None:valid=False;break
    if timeout_team==tm:response=1;break
   last=t2;lastscore=s2
  if valid:opportunities.append([i,per,t,response])
  else:issues['invalid_response_window']+=1
 result={'gid':gid,'day':actual,'travel':tr,'opportunities':opportunities};cache[key]=result;return result
rows=[];excluded=collections.Counter()
for r in source:
 if r['game_date']>='2026-11-29':excluded['date']+=1;continue
 hist=[];seen=set()
 for x in r['player_history']:
  day,gid=str(x[0]),str(x[1])
  if gid in seen or day>=r['game_date']:issues['future_or_duplicate_history']+=1;continue
  seen.add(gid);g=game(gid,norm(r['team']),day)
  if g is not None:hist.append(g)
 if len(hist)<5:excluded['fewer_than_5_valid_games']+=1;continue
 low=[o for g in hist if g['travel']<500 for o in g['opportunities']];high=[o for g in hist if g['travel']>=500 for o in g['opportunities']]
 if len(low)<5 or len(high)<5:excluded['fewer_than_5_opportunities_per_class']+=1;continue
 x=sum(o[3] for o in high)/len(high)-sum(o[3] for o in low)/len(low);sign={'yes':1,'no':-1}.get(r['side'])
 if sign is None:excluded['invalid_side']+=1;continue
 row={k:r[k] for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit')};row.update(history=hist,low_n=len(low),low_responses=sum(o[3] for o in low),high_n=len(high),high_responses=sum(o[3] for o in high),x=x,plus=float(np.clip(r['p']+sign*.05*x,.001,.999)),minus=float(np.clip(r['p']-sign*.05*x,.001,.999)));rows.append(row)
assert len(source)==len(rows)+sum(excluded.values())
y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});loss={};metrics={}
for k in ('p','ask','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)));metrics[k]={'brier':float(loss[k][:,0].mean()) if len(rows) else None,'logloss':float(loss[k][:,1].mean()) if len(rows) else None,'mean':float(p.mean()) if len(rows) else None}
paired={};rng=np.random.default_rng(306);idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([idx[games[z]] for z in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 if not rows:continue
 d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 paired[a+'-'+b]={'brier':float(d[:,0].mean()),'logloss':float(d[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
res={'prereg_commit':'33c4d7cab','source_n':len(source),'scored_n':len(rows),'excluded':dict(excluded),'history_issues':dict(issues),'games':len(games),'dates':len({r['game_date'] for r in rows}),'hits':int(sum(y)),'nonzero_x':sum(r['x']!=0 for r in rows),'x_range':[min((r['x'] for r in rows),default=None),max((r['x'] for r in rows),default=None)],'high_range':[min((r['high_n'] for r in rows),default=None),max((r['high_n'] for r in rows),default=None)],'low_range':[min((r['low_n'] for r in rows),default=None),max((r['low_n'] for r in rows),default=None)],'metrics':metrics,'paired':paired,'inputs_sha256':hashes}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in res.items() if k!='inputs_sha256'},indent=2))
