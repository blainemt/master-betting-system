#!/usr/bin/env python3
import hashlib, json, math
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_213');S=Path('data/nba_factors/summary_slim');P=Path('data/nba_factors/player_features.pkl');SRC=Path('research/model_continuous/round_208/rows.jsonl')
def canon(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
results=json.loads((D/'results.json').read_text());src=[json.loads(x) for x in SRC.read_text().splitlines()];features=json.loads((D/'features.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]
for name,digest in results['input_sha256'].items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
panel=pd.read_pickle(P)[['gid','pid','team']];roster={}
for a in panel.itertuples(index=False):roster.setdefault(str(a.gid),set()).add((str(a.pid),canon(a.team)))
cache={}
def extract(gid,pid,team):
 j=cache.setdefault(gid,json.loads((S/(gid+'.json')).read_text())); ids={str(x['id']):canon(x['abbr']) for x in j['competitors']};gshots=[]
 for e in j['plays']:
  typ=(e.get('t') or '').lower();txt=(e.get('x') or '').lower();actors=[str(v) for v in (e.get('ath') or [])]; t=ids.get(str(e.get('tm')))
  if t!=team or not actors or actors[0]!=pid or (pid,team) not in roster[gid] or 'free throw' in txt:continue
  if not any(w in typ for w in ['shot','jumper','layup','dunk','hook']):continue
  isblock=' blocks ' in txt
  if isblock:
   foes=set(ids.values())-{team}
   if len(foes)!=1 or len(actors)<2 or (actors[1],next(iter(foes))) not in roster[gid]:continue
  elif ' makes ' not in txt and ' misses ' not in txt:continue
  gshots.append((any(w in (typ+' '+txt) for w in ['three point','three-point','3pt']),isblock))
 following=[gshots[i+1][0] for i,s in enumerate(gshots[:-1]) if s[1]]
 return len(gshots),sum(a[0] for a in gshots),len(following),sum(following)
for r,f in zip(src,features,strict=True):
 assert (r['ticker'],r['side'])==(f['ticker'],f['side'])
 direct=[]
 for h in r['player_history']:
  assert h[0]<r['game_date'];gid=str(h[1]);j=cache.setdefault(gid,json.loads((S/(gid+'.json')).read_text()))
  if {canon(x['abbr']) for x in j['competitors']}=={r['team'],r['opponent']}:direct.append(gid)
 assert direct==f['direct_games']; totals=[0]*4
 for gid in direct:
  vals=extract(gid,r['player_id'],r['team']);totals=[a+b for a,b in zip(totals,vals)]
 assert totals==[f['attempts'],f['threes'],f['post'],f['post_threes']]
 expected='under_10_attempts' if totals[0]<10 else ('no_post_block_shot' if totals[2]<1 else 'included')
 assert f['reason']==expected
assert dict(Counter(f['reason'] for f in features))=={k:v for k,v in results['counts'].items() if k!='source'}
source={(r['ticker'],r['side']):r for r in src};fmap={(f['ticker'],f['side']):f for f in features};assert len(rows)==results['counts']['included']
for r in rows:
 key=(r['ticker'],r['side']);s=source[key];f=fmap[key]
 for k in ('game','game_date','team','opponent','player_id','p','ask','hit'):assert r[k]==s[k]
 assert f['reason']=='included' and r['direct_games']==f['direct_games']
 x=f['post_threes']/f['post']-f['threes']/f['attempts'];assert math.isclose(x,r['x'],abs_tol=1e-15)
 sign=1 if r['side']=='yes' else -1
 for k,m in [('plus',1),('minus',-1)]:assert math.isclose(r[k],max(.001,min(.999,r['p']+m*sign*.05*x)),abs_tol=1e-15)
games=sorted(set(r['game'] for r in rows));assert len(games)==results['games'] and len({r['game_date'] for r in rows})==results['dates'] and sum(r['hit'] for r in rows)==results['hits'];assert sum(r['side']=='yes' for r in rows)==results['yes'] and sum(r['side']=='no' for r in rows)==results['no']
loss={}
for k in ('p','ask','plus','minus'):
 vals=[]
 for r in rows:
  p=r[k];y=r['hit'];q=max(.001,min(.999,p));vals.append(((p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)))
 loss[k]=vals
 for ix,m in enumerate(('brier','logloss')):assert math.isclose(sum(v[ix] for v in vals)/len(vals),results['metrics'][k][m],abs_tol=1e-12)
 assert math.isclose(sum(r[k] for r in rows)/len(rows),results['metrics'][k]['mean'],abs_tol=1e-12)
for pair in ('p-ask','plus-p','minus-p','plus-ask','minus-ask'):
 a,b=pair.split('-')
 for ix,m in enumerate(('brier','logloss')):
  diff=[loss[a][i][ix]-loss[b][i][ix] for i in range(len(rows))];rec=results['paired'][pair+'-'+m];assert math.isclose(sum(diff)/len(diff),rec['mean'],abs_tol=1e-12)
  if len(games)>=10:
   sums=[sum(diff[i] for i,r in enumerate(rows) if r['game']==g) for g in games];ns=[sum(r['game']==g for r in rows) for g in games];rng=np.random.default_rng(213);draws=rng.integers(0,len(games),size=(5000,len(games)));dist=[sum(sums[i] for i in draw)/sum(ns[i] for i in draw) for draw in draws];assert np.allclose(np.percentile(dist,[2.5,97.5]),rec['ci95'],atol=1e-12)
assert results['history_games']==len({str(h[1]) for r in src for h in r['player_history']})
assert results['direct_history_games']==len({g for f in features for g in f['direct_games']})
for k in ('attempts','post','x'):assert results['ranges'][k]==[min(r[k] for r in rows),max(r[k] for r in rows)]
assert math.isclose(results['max_shift'],max(abs(r['plus']-r['p']) for r in rows),abs_tol=1e-15)
out={'status':'PASS','input_hashes':len(results['input_sha256']),'source_joins':len(src),'direct_history_games_checked':results['direct_history_games'],'eligible_sides':len(rows),'bootstrap_draws_per_pair':5000,'limits':'Does not authenticate ticket ask time/size, source identity, historical receipt times or current player availability.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
