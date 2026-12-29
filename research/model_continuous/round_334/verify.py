#!/usr/bin/env python3
import collections, datetime, hashlib, json, math, re
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_334');src=[json.loads(s) for s in (D.parent/'round_321/rows.jsonl').open()];rows=[json.loads(s) for s in (D/'rows.jsonl').open()];support=[json.loads(s) for s in (D/'support.jsonl').open()];res=json.loads((D/'results.json').read_text())
for p,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
aliasmap={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def alias(x):return aliasmap.get(x,x)
def seconds(x):
 a=str(x).split(':');return float(a[0]) if len(a)==1 else int(a[0])*60+float(a[1])
def end(e):
 t=str(e.get('t','')).lower();d=str(e.get('x','')).lower()
 return 'free throw' in t or any(q in t for q in ('rebound','turnover','foul')) or (any(q in t for q in ('shot','jumper','layup','dunk','hook','tip shot')) and (' makes ' in d or ' misses ' in d))
cache={};bad=final=0
def load(gid):
 global bad,final
 if gid in cache:return cache[gid]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());assert str(j['id'])==gid
 day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();teams={str(c['id']):alias(c['abbr']) for c in j['competitors']};assert len(teams)==2 and len(set(teams.values()))==2
 per=collections.defaultdict(list)
 for e in j['plays']:
  t=seconds(e['c']);assert isinstance(e['p'],int) and e['p']>=1 and 0<=t<=(720 if e['p']<=4 else 300);per[e['p']].append(e)
 assert per and all(all(seconds(a['c'])>=seconds(b['c']) for a,b in zip(es,es[1:])) for es in per.values())
 plays=[]
 for es in per.values():
  for i,e in enumerate(es):
   if 'free throw' not in str(e.get('t','')).lower():continue
   d=str(e.get('x','')).lower();m=re.search(r'free throw\s+(\d+)\s+of\s+(\d+)',d);team=teams.get(str(e.get('tm')));a=e.get('ath');made=1 if ' makes ' in d else 0 if ' misses ' in d else None
   if not m or not team or not isinstance(a,list) or len(a)!=1 or made is None or int(m.group(1))<1 or int(m.group(1))>int(m.group(2)):bad+=1;continue
   if int(m.group(1))!=int(m.group(2)):continue
   defense=next(x for x in teams.values() if x!=team);flag=False
   for prev in reversed(es[:i]):
    if seconds(prev['c'])!=seconds(e['c']) or end(prev):break
    if str(prev.get('t','')).lower()=='substitution' and teams.get(str(prev.get('tm')))==defense:flag=True
   plays.append((team,str(a[0]),made,defense,flag));final+=1
 cache[gid]=(day,set(teams.values()),plays);return cache[gid]
all_support=[];matches=[];exclusions=collections.Counter()
for r in src:
 assert r['game_date']<'2026-11-29' and r['side'] in ('yes','no') and r['hit'] in (0,1) and 0<r['p']<1 and 0<r['ask']<1
 histories=[]
 for key,team in [('player_history',alias(r['team'])),('opponent_history',alias(r['opponent']))]:
  hist=[];seen=set()
  for h in r[key]:
   gid=str(h['game_id']);day=h['date'];assert day<r['game_date'] and gid not in seen;seen.add(gid)
   dt,teams,plays=load(gid);assert day==dt and team in teams
   if key=='player_history':
    f=[p for p in plays if p[0]==team and p[1]==str(r['player_id'])];v={'n':len(f),'miss':sum(not p[2] for p in f)}
   else:
    f=[p for p in plays if p[3]==team];v={'n':len(f),'sub':sum(p[4] for p in f)}
   hist.append({'date':day,'game_id':gid,**v})
  histories.append(hist)
 h1,h2=histories
 if len(h1)<5 or len(h2)<5:exclusions['insufficient_games']+=1;continue
 zd=sum(h['n'] for h in h1);zn=sum(h['miss'] for h in h1);xd=sum(h['n'] for h in h2);xn=sum(h['sub'] for h in h2)
 all_support.append(dict(ticker=r['ticker'],side=r['side'],game=r['game'],xd=xd,xn=xn,zd=zd,zn=zn))
 if xd<10 or zd<10:exclusions['insufficient_opportunities']+=1;continue
 q=rows[len(matches)];matches.append(q)
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==q[k]
 assert q['player_history']==h1 and q['opponent_history']==h2 and [q[k] for k in ('xden','xnum','zden','znum')]==[xd,xn,zd,zn]
 x=xn/xd-.1;z=zn/zd-.25;assert abs(q['x']-x)<1e-12 and abs(q['z']-z)<1e-12
 s=1 if r['side']=='yes' else -1;base=math.log(r['p']/(1-r['p']))+s*.2*(x+z)
 for k,v in [('control',0),('plus',1),('minus',-1)]:assert abs(q[k]-1/(1+math.exp(-base-v*s*.4*x*z)))<1e-12
assert all_support==support and dict(exclusions)==res['exclusions'] and len(matches)==res['scored'] and len(src)==len(rows)+sum(exclusions.values())
assert bad==res['history_problems'].get('unparseable_free_throws',0) and final==res['history_problems']['final_attempts'] and len(cache)==res['unique_historical_games']
assert res['support']=={'sides_defense_ge_10':sum(r['xd']>=10 for r in support),'sides_player_ge_10':sum(r['zd']>=10 for r in support)}
assert len({r['game'] for r in rows})==res['games'] and len({r['game_date'] for r in rows})==res['dates'] and sum(r['hit'] for r in rows)==res['hits'] and dict(collections.Counter(r['side'] for r in rows))==res['sides'] and sum(r['x']*r['z']!=0 for r in rows)==res['nonzero_interaction']
for k,v in res['ranges'].items():assert v==[min(r[k] for r in rows),max(r[k] for r in rows)]
loss={}
for k in ('p','ask','control','plus','minus'):
 arr=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));arr.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log(1-q)))
 loss[k]=np.array(arr);assert np.allclose(loss[k].mean(axis=0),[res['metrics'][k]['brier'],res['metrics'][k]['logloss']],atol=1e-12,rtol=0) and abs(sum(r[k] for r in rows)/len(rows)-res['metrics'][k]['mean'])<1e-12
games=sorted({r['game'] for r in rows});idx={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};rng=np.random.default_rng(334);draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
for pair,v in res['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0) if draws else None
 assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12,rtol=0)
 if draws:assert np.allclose(ci[:,0],v['brier_ci'],atol=1e-12,rtol=0) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12,rtol=0)
out={'verified_source_sides':len(src),'verified_scored_sides':len(rows),'unique_historical_games':len(cache),'hashes':len(res['inputs_sha256']),'reconstruction_and_scores':'pass','limits':'No independent verification of settlement, original quote, fill, completeness or point-in-time custody.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
