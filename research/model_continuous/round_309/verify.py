#!/usr/bin/env python3
"""Independently reconstruct eligible joins, probabilities and bootstrap statistics."""
import collections, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_309'); SRC=Path('research/nightly_deep_2026-12-02/cbb_prereg_receipts.json.gz')
with gzip.open(SRC,'rt') as f: src=json.load(f)
out=[json.loads(line) for line in (D/'rows.jsonl').open()]; results=json.loads((D/'results.json').read_text()); qmap=collections.defaultdict(list)
for q in src['source_quote_rows']: qmap[q['ticker'],q['side']].append(q)
assert len({r['ticker'] for r in out})==len(out)
expected=[];ex=collections.Counter(); badtime=0; poststartsettle=0
parse=lambda t:dt.datetime.fromisoformat(t.replace('Z','+00:00'))
for g in src['graded']:
 if g['family'] not in ('spread','total'):ex['other_family']+=1;continue
 qs=qmap[(g['ticker'],'yes')]
 if len(qs)!=1:ex['missing_or_duplicate_quote']+=1;continue
 q=qs[0];p=g['model'];a=g['ask'];y=g['y'];b=q.get('yes_bid_size');s=q.get('yes_ask_size')
 if not (isinstance(p,(int,float)) and math.isfinite(p) and 0<p<1 and isinstance(a,(int,float)) and math.isfinite(a) and 0<a<1 and y in (0,1)):ex['invalid_p_ask_or_y']+=1;continue
 if not all(isinstance(z,(int,float)) and math.isfinite(z) and z>=0 for z in (b,s)) or b+s==0:ex['invalid_or_missing_size']+=1;continue
 m=src['native_markets'][g['ticker']];assert m['status'] in ('settled','finalized') and m['result'] in ('yes','no') and y==int(m['result']=='yes')
 assert q['model_p']==p and q['yes_ask']==a and str(q['game_id'])==g['game'] and q['family']==g['family']
 badtime+=not(parse(g['observed_at'])<parse(g['start_utc']))
 poststartsettle+=parse(g['settlement_ts'])>parse(g['start_utc'])
 v=(b-s)/(b+s); e=math.exp(.05*v); plus=p*e/(1-p+p*e); e2=1/e;minus=p*e2/(1-p+p*e2)
 expected.append((g['ticker'],g['game'],g['family'],g['date'],y,p,a,b,s,v,plus,minus))
assert dict(ex)==results['excluded'] and len(expected)==len(out)
for e,r in zip(expected,out):
 assert e[:9]==tuple(r[k] for k in ('ticker','game','family','date','y','p','ask','bid_size','ask_size'))
 for x,k in zip(e[9:],('imbalance','plus','minus')):assert abs(x-r[k])<1e-14
assert badtime==0 and poststartsettle==len(out)
for family in ('all','spread','total'):
 sub=[r for r in out if family=='all' or r['family']==family]; saved=results['results'][family];games=sorted({r['game'] for r in sub});assert len(sub)==saved['n'] and len(games)==saved['games'] and sum(r['y'] for r in sub)==saved['hits']
 def loss(p,y):
  c=min(.999,max(.001,p));return ((p-y)**2,-y*math.log(c)-(1-y)*math.log1p(-c))
 ls={name:np.array([loss(r[name],r['y']) for r in sub]) for name in ('p','ask','plus','minus')}
 for k in ls:
  assert np.allclose(ls[k].mean(axis=0),[saved['metrics'][k]['brier'],saved['metrics'][k]['logloss']],atol=1e-13)
 rng=np.random.default_rng(309);groups=[np.array([i for i,r in enumerate(sub) if r['game']==g]) for g in games]
 draws=[np.concatenate([groups[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)]
 for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
  d=ls[a]-ls[b]; v=saved['paired'][a+'-'+b];ci=np.quantile([d[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0)
  assert np.allclose(d.mean(axis=0),[v['brier'],v['logloss']],atol=1e-13)
  assert np.allclose(ci[:,0],v['brier_ci'],atol=1e-13) and np.allclose(ci[:,1],v['logloss_ci'],atol=1e-13)
assert hashlib.sha256(SRC.read_bytes()).hexdigest()==results['source_sha256']
assert hashlib.sha256((D/'PREREG.md').read_bytes()).hexdigest()==results['prereg_sha256']
r={'eligible_sides':len(out),'games':len({r['game'] for r in out}),'native_binary_settlement_matches':len(out),'recorded_observation_before_scheduled_start':len(out)-badtime,'settlement_after_scheduled_start':poststartsettle,'excluded':dict(ex),'families_recomputed':['all','spread','total'],'bootstrap_draws_each':5000,'source_sha256':results['source_sha256'],'rows_sha256':hashlib.sha256((D/'rows.jsonl').read_bytes()).hexdigest(),'results_sha256':hashlib.sha256((D/'results.json').read_bytes()).hexdigest()}
(D/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
