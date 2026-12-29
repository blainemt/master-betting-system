#!/usr/bin/env python3
import datetime, hashlib, json, math
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_345')
r=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; src=[json.loads(x) for x in Path('research/model_continuous/round_320/rows.jsonl').read_text().splitlines()]
for path,h in r['inputs_sha256'].items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
alias={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}; cache={}
def extract(gid):
 if gid in cache:return cache[gid]
 j=json.loads(Path('data/nba_factors/summary_slim',gid+'.json').read_text());assert str(j['id'])==gid
 date=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 teams={str(t['id']):alias.get(t['abbr'],t['abbr']) for t in j['competitors']};assert len(teams)==len(set(teams.values()))==2
 periods=defaultdict(list)
 for event in j['plays']:
  clock=str(event['c']).split(':');sec=float(clock[0])*60+float(clock[1]) if len(clock)==2 else float(clock[0]);p=event['p'];assert p>=1 and 0<=sec<=(720 if p<=4 else 300);periods[p].append((sec,event))
 stats={v:dict(opp_rebounds=0,def_foul=0,own_rebounds=0,quick_make=0) for v in teams.values()}
 for plays in periods.values():
  assert all(a[0]>=b[0] for a,b in zip(plays,plays[1:]))
  for i,(clock,e) in enumerate(plays):
   attack=teams.get(str(e.get('tm')))
   if e.get('t','').strip().lower()!='offensive rebound' or attack is None:continue
   defense=next(t for t in stats if t!=attack);stats[attack]['own_rebounds']+=1;stats[defense]['opp_rebounds']+=1
   rest=plays[i+1:]
   if rest and rest[0][0]==clock and rest[0][1].get('t','').strip().lower()=='loose ball foul' and teams.get(str(rest[0][1].get('tm')))==defense:stats[defense]['def_foul']+=1
   for later,evt in rest:
    typ=evt.get('t','').lower();desc=evt.get('x','').lower()
    if clock-later>12 or 'rebound' in typ or 'turnover' in typ:break
    if any(t in typ for t in ('shot','jumper','layup','dunk','hook','tip shot')) and 'free throw' not in typ and (' makes ' in desc or ' misses ' in desc):
     if teams.get(str(evt.get('tm')))==attack and ' makes ' in desc:stats[attack]['quick_make']+=1
     break
 cache[gid]=(date,stats);return cache[gid]
assert len(src)==len(rows)==r['source']==r['scored']
for a,b in zip(src,rows):
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert a[k]==b[k]
 assert b['game_date']<'2026-11-29' and b['hit'] in (0,1) and 0<b['p']<1 and 0<b['ask']<1
 for key,team,numerator,denominator,num,den in [('player_history',a['team'],'def_foul','opp_rebounds','xnum','xden'),('opponent_history',a['opponent'],'quick_make','own_rebounds','znum','zden')]:
  team=alias.get(team,team);hist=b[key];assert len(hist)==len(a[key]) and len(hist)>=5 and len({x['game_id'] for x in hist})==len(hist);n=d=0
  for old,h in zip(a[key],hist):
   assert old['date']==h['date'] and str(old['game_id'])==h['game_id'] and h['date']<a['game_date']
   date,stats=extract(h['game_id']);assert date==h['date'] and team in stats and h['value']==stats[team]
   n+=stats[team][numerator];d+=stats[team][denominator]
  assert n==b[num] and d==b[den] and d>=20
 x=b['xnum']/b['xden'];z=b['znum']/b['zden'];assert abs(x-b['x'])<1e-12 and abs(z-b['z'])<1e-12
 sign=1 if b['side']=='yes' else -1;baseline=math.log(b['p']/(1-b['p']))+sign*(x+z)
 for k,offset in [('control',0),('plus',sign*5*x*z),('minus',-sign*5*x*z)]:assert abs(b[k]-1/(1+math.exp(-baseline-offset)))<1e-12
games=sorted({x['game'] for x in rows});assert len(games)==r['games'] and len({x['game_date'] for x in rows})==r['dates'] and sum(x['hit'] for x in rows)==r['hits']
for f in ('x','z'):
 assert sum(x[f+'num']>0 for x in rows)==r['nonzero_'+f]
 for k in (f,f+'num',f+'den'):assert [min(x[k] for x in rows),max(x[k] for x in rows)]==r['ranges'][k]
assert sum(x['xnum']*x['znum']>0 for x in rows)==r['nonzero_interaction'];assert len({x['game'] for x in rows if x['xnum']*x['znum']>0})==r['nonzero_interaction_games']
y=np.array([x['hit'] for x in rows]);loss={}
for k in r['metrics']:
 p=np.array([x[k] for x in rows]);q=np.clip(p,.001,.999);loss[k]=np.column_stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)))
 for name,val in [('mean',p.mean()),('brier',loss[k][:,0].mean()),('logloss',loss[k][:,1].mean())]:assert abs(val-r['metrics'][k][name])<1e-12
rng=np.random.default_rng(345);idx={g:np.array([i for i,v in enumerate(rows) if v['game']==g]) for g in games};draws=[np.concatenate([idx[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for pair,v in r['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0);assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12) and np.allclose(ci[:,0],v['brier_ci'],atol=1e-12) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12)
out={'verified_rows':len(rows),'games':len(games),'historical_files':len(cache),'input_hashes':len(r['inputs_sha256']),'bootstrap_draws':len(draws),'result':'PASS','limitation':'Arithmetic and feed-sequence reproduction do not authenticate possession, source timing, prices or fills.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
