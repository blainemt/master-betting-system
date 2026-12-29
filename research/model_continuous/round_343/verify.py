#!/usr/bin/env python3
import datetime as dt, hashlib, json, math
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_343')
r=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]
source=[json.loads(x) for x in Path('research/model_continuous/round_321/rows.jsonl').read_text().splitlines()]
assert len(rows)==len(source)==r['scored']==84
for path,sha in r['inputs_sha256'].items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha
alias={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
cache={}
def read(gid):
 if gid not in cache:
  j=json.loads(Path('data/nba_factors/summary_slim',gid+'.json').read_text());assert str(j['id'])==gid
  day=dt.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
  teams={str(t['id']):alias.get(t['abbr'],t['abbr']) for t in j['competitors']};assert len(set(teams.values()))==2
  counts=Counter(); last={}
  for e in j['plays']:
   period=e['p']; c=str(e['c']).split(':'); sec=float(c[0])*60+float(c[1]) if len(c)==2 else float(c[0]); assert period>=1 and 0<=sec<=(720 if period<=4 else 300) and sec<=last.get(period,1000);last[period]=sec
   if e.get('t','').lower().strip()=='shot clock turnover' and str(e.get('tm')) in teams:counts[teams[str(e['tm'])]]+=1
  cache[gid]=(day,set(teams.values()),counts)
 return cache[gid]
for src,o in zip(source,rows):
 for k in ('ticker','side','game','game_date','team','opponent','player_id','p','ask','hit'):assert o[k]==src[k]
 assert o['game_date']<'2026-11-29' and 0<o['p']<1 and 0<o['ask']<1 and o['hit'] in (0,1)
 for label,team,against,num,den in [('player_history',src['team'],False,'xnum','xden'),('opponent_history',src['opponent'],True,'znum','zden')]:
  team=alias.get(team,team); out=o[label]; prior=src[label]; assert len(out)>=5 and len({q['game_id'] for q in out})==len(out)
  assert len(out)==len(prior)
  total=0
  for item,old in zip(out,prior):
   assert item['date']==old['date'] and item['game_id']==str(old['game_id']) and item['date']<src['game_date']
   day,teams,counts=read(item['game_id']);assert day==item['date'] and team in teams
   val=counts[next(iter(teams-{team})) if against else team];assert item['violations']==val;total+=val
  assert total==o[num] and len(out)==o[den]
 x=o['xnum']/o['xden']-.7;z=o['znum']/o['zden']-.7;assert abs(x-o['x'])<1e-12 and abs(z-o['z'])<1e-12
 sign=1 if o['side']=='yes' else -1;base=math.log(o['p']/(1-o['p']))+sign*.15*(x+z)
 for k,offset in [('control',0),('plus',sign*.2*x*z),('minus',-sign*.2*x*z)]:assert abs(o[k]-1/(1+math.exp(-(base+offset))))<1e-12
n=len(rows);y=np.array([o['hit'] for o in rows]); games=sorted({o['game'] for o in rows});assert len(games)==r['games'] and len({o['game_date'] for o in rows})==r['dates'] and sum(y)==r['hits']
loss={}
for k in ('p','ask','control','plus','minus'):
 p=np.array([o[k] for o in rows]);q=np.clip(p,.001,.999);loss[k]=np.stack(((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)),axis=1)
 for a,v in [('mean',p.mean()),('brier',loss[k][:,0].mean()),('logloss',loss[k][:,1].mean())]:assert abs(v-r['metrics'][k][a])<1e-12
rng=np.random.default_rng(343);indices={g:np.array([i for i,o in enumerate(rows) if o['game']==g]) for g in games}
draws=[np.concatenate([indices[games[i]] for i in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
for pair,v in r['paired'].items():
 a,b=pair.split('-');d=loss[a]-loss[b];ci=np.quantile([d[i].mean(axis=0) for i in draws],[.025,.975],axis=0)
 assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-12) and np.allclose(ci[:,0],v['brier_ci'],atol=1e-12) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-12)
out={'verified_rows':n,'games':len(games),'historical_files':len(cache),'input_hashes':len(r['inputs_sha256']),'bootstrap_draws':len(draws),'result':'PASS','limitation':'Reproduction is not source or custody authentication.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out))
