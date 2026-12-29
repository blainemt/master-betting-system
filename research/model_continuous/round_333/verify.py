#!/usr/bin/env python3
import collections,datetime,hashlib,json,math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_333');src=[json.loads(x) for x in (D.parent/'round_321/rows.jsonl').open()];rows=[json.loads(x) for x in (D/'rows.jsonl').open()];support=[json.loads(x) for x in (D/'support.jsonl').open()];res=json.loads((D/'results.json').read_text())
for p,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
aliases={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def alias(x):return aliases.get(x,x)
def seconds(s):
 x=str(s).split(':');return float(x[0]) if len(x)==1 else 60*int(x[0])+float(x[1])
def ft(e):return 'free throw' in str(e.get('t','')).lower()
def rev(e):return any(v in (str(e.get('t',''))+' '+str(e.get('x',''))).lower() for v in ('timeout','time out'))
def stop(e):
 t=str(e.get('t','')).lower();s=str(e.get('x','')).lower()
 return ft(e) or 'rebound' in t or 'turnover' in t or (any(v in t for v in ('shot','jumper','layup','dunk','hook','tip shot')) and (' makes ' in s or ' misses ' in s))
cache={};timeout_records=0;bad_ft=0
def load(gid):
 global timeout_records,bad_ft
 if gid in cache:return cache[gid]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());assert str(j['id'])==gid
 dt=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();teams={str(c['id']):alias(c['abbr']) for c in j['competitors']};assert len(teams)==2 and len(set(teams.values()))==2
 per=collections.defaultdict(list)
 for e in j['plays']:
  per[e['p']].append(e);t=seconds(e['c']);assert isinstance(e['p'],int) and e['p']>=1 and 0<=t<=(720 if e['p']<=4 else 300)
 assert per and all(all(seconds(a['c'])>=seconds(b['c']) for a,b in zip(es,es[1:])) for es in per.values())
 found=[]
 for es in per.values():
  for i,e in enumerate(es):
   if rev(e):timeout_records+=1
   if not ft(e):continue
   d=str(e.get('x','')).lower();team=teams.get(str(e.get('tm')));a=e.get('ath');made=1 if ' makes ' in d else 0 if ' misses ' in d else None
   if team is None or not isinstance(a,list) or len(a)!=1 or made is None:bad_ft+=1;continue
   associated=rev(e)
   if not associated:
    for earlier in reversed(es[:i]):
     if seconds(earlier['c'])!=seconds(e['c']) or stop(earlier):break
     if rev(earlier):associated=True;break
   found.append((team,str(a[0]),associated,made))
 cache[gid]=(dt,set(teams.values()),found);return cache[gid]
all_support=[];matches=[]
for r in src:
 assert r['game_date']<'2026-11-29' and r['side'] in ('yes','no') and r['hit'] in (0,1) and 0<r['p']<1 and 0<r['ask']<1
 team=alias(r['team']);pid=str(r['player_id']);hs=[]
 for h in r['player_history']:
  gid=str(h['game_id']);day=h['date'];assert day<r['game_date'] and gid not in [z['game_id'] for z in hs]
  dt,teams,plays=load(gid);assert day==dt and team in teams
  f=[p for p in plays if p[0]==team and p[1]==pid]
  hs.append({'date':day,'game_id':gid,'timeout_n':sum(p[2] for p in f),'timeout_made':sum(p[2] and p[3] for p in f),'ordinary_n':sum(not p[2] for p in f),'ordinary_made':sum(not p[2] and p[3] for p in f)})
 assert len(hs)>=5
 d={k:sum(h[k] for h in hs) for k in ('timeout_n','timeout_made','ordinary_n','ordinary_made')}; all_support.append(dict(ticker=r['ticker'],side=r['side'],game=r['game'],**d))
 if d['timeout_n']<1 or d['ordinary_n']<10:continue
 q=rows[len(matches)];matches.append(q)
 for k in ('ticker','side','game','game_date','team','player_id','p','ask','hit'):assert r[k]==q[k]
 assert q['history']==hs and all(q[k]==v for k,v in d.items())
 x=d['timeout_made']/d['timeout_n']-d['ordinary_made']/d['ordinary_n'];z=d['ordinary_made']/d['ordinary_n']-.75;assert abs(q['x']-x)<1e-12 and abs(q['z']-z)<1e-12
 s=1 if r['side']=='yes' else -1;base=math.log(r['p']/(1-r['p']))+s*.2*(x+z)
 for k,v in [('control',0),('plus',1),('minus',-1)]:assert abs(q[k]-1/(1+math.exp(-base-v*s*.4*x*z)))<1e-12
assert all_support==support and len(src)==len(rows)+sum(res['exclusions'].values()) and len(matches)==res['scored'];assert timeout_records==res['history_problems']['timeout_records'] and bad_ft==res['history_problems'].get('unparseable_free_throws',0)
assert len(cache)==res['unique_historical_games'] and len({r['game'] for r in rows})==res['games'] and len({r['game_date'] for r in rows})==res['dates'] and sum(r['hit'] for r in rows)==res['hits']
assert collections.Counter(r['side'] for r in rows)==res['sides'] and sum(r['x']*r['z']!=0 for r in rows)==res['nonzero_interaction']
for k,v in res['ranges'].items():assert v==[min(r[k] for r in rows),max(r[k] for r in rows)]
loss={}
for k in ('p','ask','control','plus','minus'):
 arr=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));arr.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log(1-q)))
 loss[k]=np.array(arr);assert np.allclose(loss[k].mean(axis=0),[res['metrics'][k]['brier'],res['metrics'][k]['logloss']],atol=1e-12,rtol=0) and abs(sum(r[k] for r in rows)/len(rows)-res['metrics'][k]['mean'])<1e-12
games=sorted({r['game'] for r in rows});idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(333);draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
for pair,v in res['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12,rtol=0)
 if draws:assert np.allclose(ci[:,0],v['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12,rtol=0)
assert res['support']=={'sides_timeout_ge_1':sum(r['timeout_n']>=1 for r in support),'sides_ordinary_ge_10':sum(r['ordinary_n']>=10 for r in support),'max_timeout_n':max(r['timeout_n'] for r in support),'max_ordinary_n':max(r['ordinary_n'] for r in support)}
out={'verified_source_sides':len(src),'verified_scored_sides':len(rows),'unique_historical_games':len(cache),'hashes':len(res['inputs_sha256']),'reconstruction_and_scores':'pass','limits':'No independent verification of settlement, original quote, fill, completeness or point-in-time custody.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
