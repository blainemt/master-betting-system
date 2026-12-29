#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_329');source=[json.loads(s) for s in Path('research/model_continuous/round_321/rows.jsonl').open()];rows=[json.loads(s) for s in (D/'rows.jsonl').open()];res=json.loads((D/'results.json').read_text())
assert len(source)==len(rows)==res['scored']
for p,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
aliases={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def team(s):return aliases.get(s,s)
def clock(s):
 a=str(s).split(':');return float(a[0]) if len(a)==1 else int(a[0])*60+float(a[1])
def isshot(e):
 k=str(e.get('t','')).lower();d=str(e.get('x','')).lower()
 return 'free throw' not in k and any(v in k for v in ('shot','jumper','layup','dunk','hook','tip shot')) and (' makes ' in d or ' misses ' in d)
def end(e):return isshot(e) or any(v in str(e.get('t','')).lower() for v in ('rebound','turnover','foul','timeout'))
cache={}
def reconstruct(gid,expected,target):
 key=(gid,target)
 if key in cache:return cache[key]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());assert str(j['id'])==gid
 assert datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()==expected
 tids={str(c['id']):team(c['abbr']) for c in j['competitors']};assert len(tids)==2 and len(set(tids.values()))==2 and target in tids.values()
 per=collections.defaultdict(list)
 for e in j['plays']:
  t=clock(e['c']);p=e['p'];assert isinstance(p,int) and p>0 and 0<=t<=(720 if p<=4 else 300);per[p].append((t,e))
 assert per and all(all(a[0]>=b[0] for a,b in zip(es,es[1:])) for es in per.values())
 opportunities=responses=timeouts=timeout_makes=0
 for es in per.values():
  for i,(t,e) in enumerate(es):
   tm=tids.get(str(e.get('tm')));typ=str(e.get('t','')).lower();desc=str(e.get('x','')).lower()
   subsequent=[(u,f) for u,f in es[i+1:] if end(f)]
   if tm==target and 'timeout' in typ:
    timeouts+=1
    if subsequent:
     u,f=subsequent[0]
     if t-u<=24 and tids.get(str(f.get('tm')))==target and isshot(f) and ' makes ' in str(f.get('x','')).lower():timeout_makes+=1
   if tm is None or tm==target or 'offensive rebound' not in desc or len(subsequent)<3:continue
   (u,f),(v,g),(w,h)=subsequent[:3]
   if not (t-u<=14 and u-v<=14 and v-w<=14 and all(tids.get(str(e2.get('tm')))==tm for e2 in (f,g,h)) and isshot(f) and 'offensive rebound' in str(g.get('x','')).lower() and isshot(h)):continue
   opportunities+=1
   if len(subsequent)>=4:
    q,e4=subsequent[3]
    if w-q<=20 and 'timeout' in str(e4.get('t','')).lower() and tids.get(str(e4.get('tm')))==target:responses+=1
 cache[key]={'opportunities':opportunities,'responses':responses,'timeouts':timeouts,'timeout_makes':timeout_makes};return cache[key]
for s,r in zip(source,rows):
 for k in ('ticker','side','game','game_date','team','opponent','p','ask','hit'):assert s[k]==r[k]
 for key,sk,tm in [('team_history','player_history',r['team']),('opponent_history','opponent_history',r['opponent'])]:
  hs=r[key];assert len(hs)>=5 and len({h['game_id'] for h in hs})==len(hs)
  assert [(h['date'],h['game_id']) for h in hs]==[(h['date'],str(h['game_id'])) for h in s[sk]]
  for h in hs:
   assert h['date']<r['game_date'];v=reconstruct(h['game_id'],h['date'],team(tm))
   for k in v:assert v[k]==h[k]
 assert r['xnum']==sum(h['responses'] for h in r['team_history']) and r['xden']==sum(h['opportunities'] for h in r['team_history'])>=3
 assert r['znum']==sum(h['timeout_makes'] for h in r['opponent_history']) and r['zden']==sum(h['timeouts'] for h in r['opponent_history'])>=20
 assert abs(r['x']-r['xnum']/r['xden'])<1e-12 and abs(r['z']-r['znum']/r['zden'])<1e-12
 sign=1 if r['side']=='yes' else -1;v=math.log(r['p']/(1-r['p']))+sign*.2*(r['x']+r['z'])
 for k,w in [('control',0),('plus',1),('minus',-1)]:assert abs(r[k]-1/(1+math.exp(-v-w*sign*.4*r['x']*r['z'])))<1e-12
assert len({r['game'] for r in rows})==res['games'] and len({r['game_date'] for r in rows})==res['dates'] and sum(r['hit'] for r in rows)==res['hits']
assert collections.Counter(r['side'] for r in rows)==res['sides'] and sum(r['x']*r['z']>0 for r in rows)==res['nonzero_interaction']
for k,v in res['ranges'].items():assert v==[min(r[k] for r in rows),max(r[k] for r in rows)]
loss={}
for k in ['p','ask','control','plus','minus']:
 arr=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));arr.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log(1-q)))
 loss[k]=np.array(arr);assert np.allclose(loss[k].mean(axis=0),[res['metrics'][k]['brier'],res['metrics'][k]['logloss']],rtol=0,atol=1e-12);assert abs(sum(r[k] for r in rows)/len(rows)-res['metrics'][k]['mean'])<1e-12
games=sorted(set(r['game'] for r in rows));ix={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(329);draws=[np.concatenate([ix[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for pair,v in res['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0)
 assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12,rtol=0) and np.allclose(ci[:,0],v['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12,rtol=0)
summary={'verified_rows':len(rows),'unique_game_team_histories':len(cache),'hashes':len(res['inputs_sha256']),'scoring_and_intervals':'pass','limits':'Original settlements, feed completeness, historical custody, quote timing and fills not independently authenticated'}
(D/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
