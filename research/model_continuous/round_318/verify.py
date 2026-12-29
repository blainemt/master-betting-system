#!/usr/bin/env python3
import hashlib,json,math
from pathlib import Path
from collections import defaultdict
import numpy as np
D=Path('research/model_continuous/round_318'); root=Path('data/nba_factors/summary_slim')
R=json.loads((D/'results.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];src=[json.loads(x) for x in (D.parent/'round_208/rows.jsonl').read_text().splitlines()]
for f,h in R['inputs_sha256'].items():assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h
assert len(rows)==len(src)==R['scored']==R['source']; assert len({r['game'] for r in rows})==R['games']; assert len({r['game_date'] for r in rows})==R['dates'];assert sum(r['hit'] for r in rows)==R['hits']
def alias(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def shot(e):
 t=str(e.get('t','')).lower();x=str(e.get('x','')).lower();return 'free throw' not in t and any(k in t for k in ['shot','jumper','layup','dunk','hook','tip shot']) and (' makes ' in x or ' misses ' in x)
def sec(c):
 s=str(c).split(':');return float(s[0]) if len(s)==1 else int(s[0])*60+float(s[1])
cache={}
def counts(gid):
 if gid in cache:return cache[gid]
 j=json.loads((root/(gid+'.json')).read_text());mapping={str(t['id']):alias(t['abbr']) for t in j['competitors']}; assert len(mapping)==2 and len(set(mapping.values()))==2
 out={t:dict(own_sub=0,allow=0,opp_sub=0,attack=0) for t in mapping.values()};pending=None; prevperiod=None; last=None
 for e in j['plays']:
  period=e['p'];t=sec(e['c']);assert period>=1 and 0<=t<=(720 if period<=4 else 300)
  if period!=prevperiod:pending=None;last=None;prevperiod=period
  if last is not None:assert t<=last
  last=t;typ=str(e.get('t','')).lower();team=mapping.get(str(e.get('tm')))
  if typ=='substitution':
   assert team is not None
   if pending is None or pending[0]!=team or pending[1]!=t or pending[2] is False:
    other=next(v for v in out if v!=team);out[team]['own_sub']+=1;out[other]['opp_sub']+=1
   pending=(team,t,True)
  else:
   if pending is not None:
    subteam,start,consecutive=pending
    if start-t>12:pending=None
    elif shot(e):
     assert team is not None
     if team!=subteam:out[subteam]['allow']+=1;out[team]['attack']+=1
     pending=None
    else:pending=(subteam,start,False)
 cache[gid]=out;return out
for r,s in zip(rows,src):
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==s[k]
 for hk,sk,team in [('player_history','player_history',alias(r['team'])),('opponent_history','opponent_history',alias(r['opponent']))]:
  expected={(str(h[0]),str(h[1])) for h in s[sk] if str(h[0])<r['game_date']};assert len(r[hk])>=5 and len(expected)==len(r[hk]);assert expected=={(h['date'],h['game_id']) for h in r[hk]}
  for h in r[hk]:assert h['value']==counts(h['game_id'])[team]
 a=r['player_history'];b=r['opponent_history'];assert r['xnum']==sum(h['value']['allow'] for h in a);assert r['xden']==sum(h['value']['own_sub'] for h in a)>=20;assert r['znum']==sum(h['value']['attack'] for h in b);assert r['zden']==sum(h['value']['opp_sub'] for h in b)>=20
 x=r['xnum']/r['xden'];z=r['znum']/r['zden'];assert x==r['x'] and z==r['z'];sign=1 if r['side']=='yes' else -1;L=math.log(r['p']/(1-r['p']))+sign*(.2*x+.2*z)
 for k,v in [('control',L),('plus',L+sign*.4*x*z),('minus',L-sign*.4*x*z)]:assert math.isclose(r[k],1/(1+math.exp(-v)),abs_tol=1e-14)
for k in R['ranges']:
 assert R['ranges'][k]==[min(r[k] for r in rows),max(r[k] for r in rows)]
loss={}
for name in ['p','ask','control','plus','minus']:
 ps=np.array([r[name] for r in rows]);y=np.array([r['hit'] for r in rows]);q=np.clip(ps,.001,.999);loss[name]=np.column_stack(((ps-y)**2,-y*np.log(q)-(1-y)*np.log(1-q)))
 for key,val in [('mean',ps.mean()),('brier',loss[name][:,0].mean()),('logloss',loss[name][:,1].mean())]:assert math.isclose(R['metrics'][name][key],val,abs_tol=1e-14)
games=sorted({r['game'] for r in rows});indexes={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(318);boot=[np.concatenate([indexes[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for key,v in R['paired'].items():
 a,b=key.split('-');d=loss[a]-loss[b];bounds=np.quantile([d[i].mean(axis=0) for i in boot],[.025,.975],axis=0)
 for i,metric in enumerate(['brier','logloss']):assert math.isclose(v[metric],d[:,i].mean(),abs_tol=1e-14) and np.allclose(v[metric+'_ci'],bounds[:,i],atol=1e-14,rtol=0)
report={'status':'pass','source_sides':len(src),'scored_sides':len(rows),'games':len(games),'historical_games_replayed':len(cache),'input_hashes_checked':len(R['inputs_sha256']),'bootstrap_draws':len(boot),'limitations':'No independent authentication of historic custody, settlement, quote timing, fills, or roster/possession context.'};(D/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
