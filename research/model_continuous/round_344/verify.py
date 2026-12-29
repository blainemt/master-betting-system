#!/usr/bin/env python3
import datetime as dt, hashlib, json, math
from collections import Counter,defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_344'); result=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; source=[json.loads(x) for x in Path('research/model_continuous/round_321/rows.jsonl').read_text().splitlines()]
for path,digest in result['inputs_sha256'].items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
aliases={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}; cache={}
def get(gid):
 if gid not in cache:
  j=json.loads(Path('data/nba_factors/summary_slim',gid+'.json').read_text()); assert str(j['id'])==gid
  day=dt.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat(); teams={str(c['id']):aliases.get(c['abbr'],c['abbr']) for c in j['competitors']}; assert len(teams)==2 and len(set(teams.values()))==2
  per=defaultdict(list)
  for e in j['plays']:
   t=str(e['c']).split(':');sec=float(t[0])*60+float(t[1]) if len(t)==2 else float(t[0]);p=e['p'];assert p>=1 and 0<=sec<=(720 if p<=4 else 300); per[p].append((sec,e))
  counts={team:[0,0] for team in teams.values()}
  for ev in per.values():
   assert all(a[0]>=b[0] for a,b in zip(ev,ev[1:]))
   for i,(sec,e) in enumerate(ev):
    team=teams.get(str(e.get('tm')))
    if e.get('t','').lower().strip()!='offensive rebound' or team is None:continue
    counts[team][1]+=1
    if i+1<len(ev):
     later,next_event=ev[i+1]
     if 'turnover' in next_event.get('t','').lower() and teams.get(str(next_event.get('tm')))==team and 0<=sec-later<=6: counts[team][0]+=1
  cache[gid]=(day,counts)
 return cache[gid]
assert len(source)==len(rows)==result['source']==result['scored']
for src,row in zip(source,rows):
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert src[k]==row[k]
 assert row['game_date']<'2026-11-29' and row['hit'] in (0,1) and 0<row['p']<1 and 0<row['ask']<1
 for key,team,against,num,den in [('player_history',src['team'],False,'xnum','xden'),('opponent_history',src['opponent'],True,'znum','zden')]:
  team=aliases.get(team,team); history=row[key];assert len(history)==len(src[key]) and len(history)>=5 and len({x['game_id'] for x in history})==len(history);n=d=0
  for old,h in zip(src[key],history):
   assert old['date']==h['date'] and str(old['game_id'])==h['game_id'] and h['date']<src['game_date']
   day,counts=get(h['game_id']); assert day==h['date'] and team in counts
   name=next(iter(counts.keys()-{team})) if against else team; tn,td=counts[name];assert h['turnovers']==tn and h['rebounds']==td;n+=tn;d+=td
  assert n==row[num] and d==row[den] and d>=20
 x=row['xnum']/row['xden'];z=row['znum']/row['zden'];assert abs(x-row['x'])<1e-12 and abs(z-row['z'])<1e-12
 s=1 if row['side']=='yes' else -1;base=math.log(row['p']/(1-row['p']))+s*(x+z)
 for k,offset in [('control',0),('plus',s*5*x*z),('minus',-s*5*x*z)]:assert abs(row[k]-1/(1+math.exp(-(base+offset))))<1e-12
n=len(rows); y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows});assert len(games)==result['games'] and len({r['game_date'] for r in rows})==result['dates'] and sum(y)==result['hits']
for field in ('x','z'):
 assert sum(r[field+'num']>0 for r in rows)==result['nonzero_'+field]
 for k in [field,field+'num',field+'den']:assert [min(r[k] for r in rows),max(r[k] for r in rows)]==result['ranges'][k]
assert sum(r['xnum']*r['znum']>0 for r in rows)==result['nonzero_interaction']
loss={}
for k in ('p','ask','control','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)),axis=1)
 for name,v in [('mean',p.mean()),('brier',loss[k][:,0].mean()),('logloss',loss[k][:,1].mean())]:assert abs(v-result['metrics'][k][name])<1e-12
rng=np.random.default_rng(344);indices={g:np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in games};draws=[np.concatenate([indices[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for pair,v in result['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0);assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12) and np.allclose(ci[:,0],v['brier_ci'],atol=1e-12) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12)
out={'verified_rows':n,'games':len(games),'historical_files':len(cache),'input_hashes':len(result['inputs_sha256']),'bootstrap_draws':len(draws),'result':'PASS','limitation':'Reproduction does not authenticate source, clock resets, pressure, settlements, asks or custody.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
