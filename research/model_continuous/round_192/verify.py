#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_192'); S=Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6')
R=json.loads((D/'results.json').read_text()); rows=json.loads((D/'cohort.json').read_text()); F={x['ticker']:x for x in map(json.loads,(S/'forecasts.jsonl').read_text().splitlines())}; G={x['ticker']:x for x in map(json.loads,(S/'grades.jsonl').read_text().splitlines())}
assert len(F)==R['source_rows']['forecasts'] and len(G)==R['source_rows']['grades']
for label,p in [('forecasts',S/'forecasts.jsonl'),('grades',S/'grades.jsonl')]: assert hashlib.sha256(p.read_bytes()).hexdigest()==R['source_sha256'][label]
assert len(rows)==6936 and len({(r['ticker'],r['side']) for r in rows})==len(rows)
for r in rows:
 f,g=F[r['ticker']],G[r['ticker']];side=r['side']
 assert r['p']==f[side+'_model_p'] and r['ask']==f[side+'_ask'] and r['y']==int(g['result']==side)
 assert r['game']==f['event_id']==g['event_id'] and r['date']==f['game_date_pt'] and r['issued_at']==f['issued_at'] and r['start_utc']==f['start_utc']
 assert r['cal'] is None
T=[r for r in rows if r['date']>='2026-11-28']; A=[r for r in rows if r['date']<='2026-11-27']
assert len({r['game'] for r in A})==17 and R['w'] is None
for group,name in [(A,'train'),(T,'test')]:
 s=R[name]; assert len(group)==s['n'] and len({r['game'] for r in group})==s['games'] and len({r['date'] for r in group})==s['dates'] and sum(r['y'] for r in group)==s['hits']
def loss(p,y):
 p=min(.999,max(.001,p));return -math.log(p if y else 1-p)
for group,sc in [(T,R['scores'])]+[([r for r in T if r['series']==s],v['scores']) for s,v in R['markets'].items()]:
 for key,col in [('raw','p'),('ask','ask')]:
  assert math.isclose(sum((r[col]-r['y'])**2 for r in group)/len(group),sc[key]['brier'],abs_tol=1e-12)
  assert math.isclose(sum(loss(r[col],r['y']) for r in group)/len(group),sc[key]['ll'],abs_tol=1e-12)
 for cluster in ['game','date']:
  labels=sorted(set(r[cluster] for r in group)); sums=[]; sizes=[]
  for label in labels:
   subset=[r for r in group if r[cluster]==label];sizes.append(len(subset));sums.append([sum((r['p']-r['y'])**2-(r['ask']-r['y'])**2 for r in subset),sum(loss(r['p'],r['y'])-loss(r['ask'],r['y']) for r in subset)])
  rng=np.random.default_rng(192); picks=rng.integers(len(labels),size=(10000,len(labels))); sums=np.array(sums);sizes=np.array(sizes);v=sums[picks].sum(axis=1)/sizes[picks].sum(axis=1)[:,None];ci=np.quantile(v,[.025,.975],axis=0).T
  assert np.allclose(ci,sc['raw_minus_ask'][cluster+'_ci'],atol=1e-12)
for name,lo,hi in [('0–10%',0,.1),('10–30%',.1,.3),('30–50%',.3,.5),('50–70%',.5,.7),('70–80%',.7,.8),('80–90%',.8,.9),('90–95%',.9,.95),('95–100%',.95,1.000001),('70–90%',.7,.9)]:
 a=[r for r in T if lo<=r['p']<hi]; s=R['buckets'][name]
 assert len(a)==s['n'] and sum(x['y'] for x in a)==s['hits'] and len(set(x['game'] for x in a))==s['games'] and len(set(x['date'] for x in a))==s['dates']
 assert math.isclose(sum(x['p'] for x in a)/len(a),s['mean_p'],abs_tol=1e-12) and math.isclose(sum(x['ask'] for x in a)/len(a),s['mean_ask'],abs_tol=1e-12)
print('Verified 6,936 exact sides against sources, both split counts, all test buckets, each score and independent game/date cluster intervals; candidate stopped at 17 training games.')
