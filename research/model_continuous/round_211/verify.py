#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_211'); res=json.loads((D/'results.json').read_text()); rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; src={(r['ticker'],r['side']):r for r in map(json.loads,Path('research/model_continuous/round_210/rows.jsonl').read_text().splitlines())}; base={(r['ticker'],r['side']):r for r in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines())}
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
gids={g for r in rows for g in r['prior_games']}; p=pd.read_pickle('data/nba_factors/player_features.pkl'); p=p[p.gid.astype(str).isin(gids)]; rosters=collections.defaultdict(set)
for g,player,t in zip(p.gid,p.pid,p.team):rosters[str(g)].add((str(player),team(t)))
# Build an independent list of validated assist events, then query each target.
events=collections.defaultdict(list)
for gid in gids:
 j=json.loads(Path('data/nba_factors/summary_slim',gid+'.json').read_text()); tm={str(c['id']):team(c['abbr']) for c in j['competitors']}
 for e in j['plays']:
  typ=str(e.get('t') or '').lower(); txt=str(e.get('x') or '').lower(); a=[str(x) for x in e.get('ath') or []]; t=tm.get(str(e.get('tm')))
  if not t or len(a)<2 or 'free throw' in txt or ' makes ' not in txt or ' assists)' not in txt:continue
  if not any(v in typ for v in ('shot','jumper','layup','dunk','hook')):continue
  if (a[0],t) in rosters[gid] and (a[1],t) in rosters[gid]:events[gid].append((t,a[0],a[1]))
assert len(rows)==res['n']==len(src) and len(set((r['ticker'],r['side']) for r in rows))==len(rows)
for r in rows:
 k=(r['ticker'],r['side']); original=src[k]; hist=base[k]['player_history']; assert all(day<r['game_date'] for day,*_ in hist);assert r['prior_games']==[str(h[1]) for h in hist]
 for f in ('p','ask','hit','game','game_date','player_id','team','qualifying_out'):assert r[f]==original[f]
 es=[(s,a) for gid in r['prior_games'] for t,s,a in events[gid] if t==r['team']]; providers={a for s,a in es if s==r['player_id']}; absent=set(r['qualifying_out'].values()); n=sum(s in absent and a in providers for s,a in es); a=sum(s in absent for s,_ in es)
 assert len(es)==r['den'] and n==r['numerator'] and a==r['absent_assisted'] and sorted(providers)==r['shared_provider_ids'] and math.isclose(n/len(es),r['x'],abs_tol=1e-14)
 for name,sgn in [('plus',1),('minus',-1)]:assert math.isclose(r[name],min(.999,max(.001,r['p']+sgn*(1 if r['side']=='yes' else -1)*.05*r['x'])),abs_tol=1e-14)
for path,h in res['input_sha256'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
assert res['games']==len({r['game'] for r in rows}) and res['dates']==len({r['game_date'] for r in rows}) and res['hits']==sum(r['hit'] for r in rows)
assert res['nonzero']==sum(r['x']>0 for r in rows) and res['zero']==sum(r['x']==0 for r in rows)
loss={}
for k in ('p','ask','plus','minus'):
 def ll(r):
  v=min(.999,max(.001,r[k]));return -math.log(v if r['hit'] else 1-v)
 loss[k]=[(r[k]-r['hit'])**2 for r in rows], [ll(r) for r in rows]
 for i,n in enumerate(('brier','logloss')):assert math.isclose(sum(loss[k][i])/len(rows),res['metrics'][k][n],abs_tol=1e-14)
 assert math.isclose(sum(r[k] for r in rows)/len(rows),res['metrics'][k]['mean'],abs_tol=1e-14)
games=sorted({r['game'] for r in rows}); draw=np.random.default_rng(211).integers(0,len(games),size=(5000,len(games)))
for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
 for i,n in enumerate(('brier','logloss')):
  diff=[x-y for x,y in zip(loss[a][i],loss[b][i])];record=res['paired'][a+'-'+b+'-'+n];assert math.isclose(sum(diff)/len(diff),record['mean'],abs_tol=1e-14)
  sums=np.array([sum(diff[i] for i,r in enumerate(rows) if r['game']==g) for g in games]); counts=np.array([sum(r['game']==g for r in rows) for g in games]);ci=np.percentile(sums[draw].sum(axis=1)/counts[draw].sum(axis=1),[2.5,97.5]);assert np.allclose(ci,record['ci95'],atol=1e-14)
out={'verified_rows':len(rows),'verified_prior_games':len(gids),'verified_hashes':len(res['input_sha256']),'bootstrap_draws':len(draw),'passed':True}; (D/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out))
