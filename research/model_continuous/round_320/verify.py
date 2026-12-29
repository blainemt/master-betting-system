#!/usr/bin/env python3
import collections, datetime, hashlib, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
D=Path('research/model_continuous/round_320');root=Path('data/nba_factors/summary_slim');result=json.loads((D/'results.json').read_text());rows=[json.loads(s) for s in (D/'rows.jsonl').open()]; original=[json.loads(s) for s in (D.parent/'round_208/rows.jsonl').open()]; assert len(original)==len(rows)==result['scored']
for filename,digest in result['inputs_sha256'].items():assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==digest
alias={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'};cache={}
def feature(gid,team,which):
 key=(gid,team)
 if key in cache:return cache[key]
 j=json.loads((root/(gid+'.json')).read_text()); assert str(j['id'])==gid
 day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();teams={str(x['id']):alias.get(x['abbr'],x['abbr']) for x in j['competitors']};c=collections.Counter();events=j['plays']
 def sec(x):
  y=str(x).split(':');return float(y[0]) if len(y)==1 else int(y[0])*60+float(y[1])
 def shot(e):
  t=e['t'].lower();s=e['x'].lower();return ('free throw' not in t and (' makes ' in s or ' misses ' in s) and any(w in t for w in ['shot','jumper','layup','dunk','hook','tip shot']))
 for i,e in enumerate(events):
  if 'offensive rebound' not in str(e.get('x','')).lower():continue
  owner=teams.get(str(e.get('tm')))
  if owner is None:continue
  if owner!=team:
   c['opp_rebounds']+=1
   if i+1<len(events):
    a=events[i+1]
    if a['p']==e['p'] and sec(a['c'])==sec(e['c']) and a['t'].lower()=='substitution' and teams.get(str(a.get('tm')))==team:c['def_sub']+=1
  else:
   c['own_rebounds']+=1
   for a in events[i+1:]:
    if a['p']!=e['p'] or sec(e['c'])-sec(a['c'])>12 or 'rebound' in a['t'].lower() or 'turnover' in a['t'].lower():break
    if shot(a):
     if teams.get(str(a.get('tm')))==team and any(w in a['x'].lower() for w in ['three point','three-point','3-point','3pt','3 pt']):c['quick_three']+=1
     break
 cache[key]=(day,c);return cache[key]
for row,src in zip(rows,original):
 for k in ['ticker','side','game','game_date','p','ask','hit']:assert row[k]==src[k]
 for histkey,teamkey in [('player_history','team'),('opponent_history','opponent')]:
  assert len(row[histkey])>=5
  assert [str(x[1]) for x in src[histkey]]==[h['game_id'] for h in row[histkey]]
  for h in row[histkey]:
   day,c=feature(h['game_id'],alias.get(row[teamkey],row[teamkey]),histkey);assert day==h['date'] and day<row['game_date']
   for k in ['opp_rebounds','def_sub','own_rebounds','quick_three']:assert c[k]==h['value'][k],(h['game_id'],k,c[k],h['value'][k])
 xden=sum(h['value']['opp_rebounds'] for h in row['player_history']);xnum=sum(h['value']['def_sub'] for h in row['player_history']);zden=sum(h['value']['own_rebounds'] for h in row['opponent_history']);znum=sum(h['value']['quick_three'] for h in row['opponent_history']);assert (xnum,xden,znum,zden)==tuple(row[k] for k in ['xnum','xden','znum','zden']);assert abs(row['x']-xnum/xden)<1e-14 and abs(row['z']-znum/zden)<1e-14
 sign=1 if row['side']=='yes' else -1; odds=row['p']/(1-row['p']);shift=sign*(.2*row['x']+.2*row['z'])
 for name,extra in [('control',0),('plus',sign*.4*row['x']*row['z']),('minus',-sign*.4*row['x']*row['z'])]:
  newodds=odds*math.exp(shift+extra);assert abs(row[name]-newodds/(1+newodds))<1e-14
assert result['hits']==sum(r['hit'] for r in rows);assert result['games']==len({r['game'] for r in rows});assert result['dates']==len({r['game_date'] for r in rows});assert result['nonzero_interaction']==sum(r['x']*r['z']>0 for r in rows)
loss={};y=np.array([r['hit'] for r in rows]);
for k in ['p','ask','control','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]=np.array([[(v-yi)**2,-yi*math.log(w)-(1-yi)*math.log(1-w)] for v,w,yi in zip(p,q,y)])
 for n,v in [('mean',np.mean(p)),('brier',np.mean(loss[k][:,0])),('logloss',np.mean(loss[k][:,1]))]:assert abs(result['metrics'][k][n]-v)<1e-12
games=sorted({r['game'] for r in rows});idx={g:[i for i,r in enumerate(rows) if r['game']==g] for g in games};rng=np.random.default_rng(320);boots=[]
for _ in range(5000):boots.append([i for g in rng.integers(0,len(games),len(games)) for i in idx[games[g]]])
for name,out in result['paired'].items():
 a,b=name.split('-');d=loss[a]-loss[b];lo,hi=np.quantile(np.array([d[ix].mean(axis=0) for ix in boots]),[.025,.975],axis=0)
 assert abs(out['brier']-d[:,0].mean())<1e-12 and abs(out['logloss']-d[:,1].mean())<1e-12
 assert np.allclose(out['brier_ci'],[lo[0],hi[0]],atol=1e-12) and np.allclose(out['logloss_ci'],[lo[1],hi[1]],atol=1e-12)
print(json.dumps({'verified_sides':len(rows),'verified_team_game_histories':len(cache),'verified_input_hashes':len(result['inputs_sha256']),'games':len(games),'verified_bootstrap_draws':len(boots)},indent=2))
