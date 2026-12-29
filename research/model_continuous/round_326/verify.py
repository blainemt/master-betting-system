#!/usr/bin/env python3
import collections,datetime,hashlib,json,math,re
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_326'); source=[json.loads(x) for x in Path('research/model_continuous/round_307/rows.jsonl').read_text().splitlines()];rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; result=json.loads((D/'results.json').read_text())
def norm(x):return ' '.join(str(x).lower().split())
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def seconds(c):
 try:
  a=str(c).split(':')
  if len(a)==2:
   if not 0<=float(a[1])<60:return None
   v=float(a[0])*60+float(a[1])
  elif len(a)==1:v=float(a[0])
  else:return None
  return v if 0<=v<=720 else None
 except (ValueError,TypeError):return None
def isshot(f):
 t=norm(f.get('t',''));x=norm(f.get('x',''))
 return 'free throw' not in t and any(y in t for y in ('shot','jumper','layup','dunk','hook','tip')) and (' makes ' in x or ' misses ' in x)
for name,h in result['input_sha256'].items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h,name
cache={};bad=collections.Counter()
def calculate(gid):
 if gid in cache:return cache[gid]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());cs=j['competitors']; ids={str(c['id']):team(c['abbr']) for c in cs};assert j['id']==gid and len(cs)==2 and len(ids)==2 and len(set(ids.values()))==2
 d=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).date();p=j['plays'];counts={n:[0,0] for n in ids.values()}
 for i,e in enumerate(p):
  if 'substitution' not in norm(e.get('t','')):continue
  pieces=norm(e.get('x','')).split(' enters the game for ',1);t=ids.get(str(e.get('tm')));start=seconds(e.get('c'));period=e.get('p')
  if len(pieces)!=2 or not all(pieces) or t not in counts or start is None or not isinstance(period,int):bad['invalid_substitution']+=1;continue
  valid=True;turn=0;previous=start
  for f in p[i+1:]:
   if f.get('p')!=period:break
   sec=seconds(f.get('c'))
   if sec is None or sec>previous:valid=False;break
   previous=sec
   if start-sec>24:break
   typ=norm(f.get('t',''))
   if 'turnover' in typ:
    ft=ids.get(str(f.get('tm')))
    if ft is None:valid=False
    elif ft==t and re.search(r'(?<!\w)'+re.escape(pieces[0])+r'(?!\w)',norm(f.get('x',''))):turn=1
    break
   if 'substitution' in typ:
    ft=ids.get(str(f.get('tm')))
    if ft is None:valid=False;break
    if ft==t:break
   if isshot(f) or any(k in typ for k in ('foul','rebound','end period','end of')):break
  if valid:counts[t][0]+=1;counts[t][1]+=turn
  else:bad['invalid_opportunity_sequence']+=1
 cache[gid]=(d,counts);return cache[gid]
expected=[]
for r in source:
 assert r['game_date']<'2026-11-29'; seen=set(); hist=[]
 for day,g in r['team_history']:
  g=str(g);assert day<r['game_date'] and g not in seen;seen.add(g);d,counts=calculate(g);t=team(r['team']);assert t in counts and abs((d-datetime.date.fromisoformat(day)).days)<=1;hist.append((day,g,counts[t]))
 opportunities=sum(q[2][0] for q in hist); turns=sum(q[2][1] for q in hist)
 assert len(hist)>=5 and opportunities>=20 and r['scored']>=20 and r['side'] in ('yes','no') and r['hit'] in (0,1) and 0<r['p']<1 and 0<r['ask']<1
 x=turns/opportunities;z=r['forced']/r['scored'];sign=1 if r['side']=='yes' else -1;u=math.log(r['p']/(1-r['p']))+sign*(.2*x+.2*z)
 ex={**{k:r[k] for k in ('ticker','side','game','game_date','team','opponent','p','ask','hit','forced','scored')},'history':[[a,b] for a,b,_ in hist],'opportunities':opportunities,'turnovers':turns,'x':x,'z':z,'interaction':x*z,'control':1/(1+math.exp(-u)),'plus':1/(1+math.exp(-(u+sign*.4*x*z))),'minus':1/(1+math.exp(-(u-sign*.4*x*z)))};expected.append(ex)
assert len(rows)==len(source)==result['n']==result['screened']
for e,r in zip(expected,rows):
 assert e.keys()==r.keys()
 for k,v in e.items():
  if isinstance(v,float):assert abs(v-r[k])<1e-12,(k,v,r[k])
  else:assert v==r[k],k
assert dict(bad)==result['history_problems']
assert result['games']==len({r['game'] for r in rows}) and result['dates']==len({r['game_date'] for r in rows}) and result['hits']==sum(r['hit'] for r in rows) and result['nonzero']==sum(r['interaction']>0 for r in rows)
for k in ('x','z','interaction','opportunities','turnovers'):assert result[k+'_range']==[min(r[k] for r in rows),max(r[k] for r in rows)]
loss={}
for k in ('p','ask','control','plus','minus'):
 arr=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));arr.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log(1-q)))
 loss[k]=np.array(arr);m=result['metrics'][k]
 assert abs(m['mean_p']-sum(r[k] for r in rows)/len(rows))<1e-12
 assert abs(m['brier']-loss[k][:,0].mean())<1e-12 and abs(m['logloss']-loss[k][:,1].mean())<1e-12
games=sorted({r['game'] for r in rows});bygame=[[i for i,r in enumerate(rows) if r['game']==g] for g in games];rng=np.random.default_rng(326);draws=[np.array([i for j in rng.integers(0,len(games),len(games)) for i in bygame[j]]) for _ in range(5000)]
for key,entry in result['differences'].items():
 a,b=key.split('-');dif=loss[a]-loss[b];ci=np.quantile([dif[ind].mean(axis=0) for ind in draws],[.025,.975],axis=0)
 assert np.allclose([entry['brier'],entry['logloss']],dif.mean(axis=0),rtol=0,atol=1e-12)
 assert np.allclose(entry['brier_ci'],ci[:,0],rtol=0,atol=1e-12) and np.allclose(entry['logloss_ci'],ci[:,1],rtol=0,atol=1e-12)
output={'verified_rows':len(rows),'verified_histories':len(cache),'input_hashes_verified':len(result['input_sha256']),'independent_replay':True,'scores_and_bootstrap_verified':True,'event_feed_or_quote_custody_independently_authenticated':False}
(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2))
