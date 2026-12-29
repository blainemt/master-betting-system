#!/usr/bin/env python3
import collections, datetime, gzip, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_310'); P=Path('research/model_continuous/round_284')
M=json.loads((D/'source_manifest.json').read_text());R=json.loads((D/'results.json').read_text())
def load(base,name):
 raw=gzip.decompress((base/(name+'.jsonl.gz')).read_bytes())
 if base==D: assert hashlib.sha256(raw).hexdigest()==M[name]['sha256']==R['source_sha256'][name] and len(raw.splitlines())==M[name]['rows']
 return [json.loads(x) for x in raw.splitlines() if x]
f=load(D,'forecasts');g=load(D,'grades');old=load(P,'grades')
F={x['ticker']:x for x in f};G={x['ticker']:x for x in g};O={x['ticker']:x for x in old}; assert len(F)==len(f) and len(G)==len(g) and len(O)==len(old)
assert all(G.get(k)==v for k,v in O.items()); extra=set(G)-set(O)
prior=json.loads(gzip.decompress((P/'cohort.json.gz').read_bytes())); prior_by={(r['ticker'],r['side']):r for r in prior};assert len(prior_by)==len(prior)==R['prior_sides']==R['retained'] and not R['changed_prior'] and not R['missing_prior']
rows=[json.loads(x) for x in (D/'delta.jsonl').read_text().splitlines()]; assert len(rows)==len({(r['ticker'],r['side']) for r in rows})==R['new_all']['n']
t=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
for r in prior:
 a=F[r['ticker']]; b=G[r['ticker']]; side=r['side'];assert a[side+'_model_p']==r['p'] and a[side+'_ask']==r['ask'] and int(b['result']==side)==r['y']
for r in rows:
 a=F[r['ticker']];b=G[r['ticker']];side=r['side']; assert r['ticker'] in extra and (r['ticker'],side) not in prior_by
 assert a[side+'_model_p']==r['p'] and a[side+'_ask']==r['ask'] and b['result'] in ('yes','no') and r['y']==int(b['result']==side)
 assert r['game']==a['event_id']==b['event_id'] and r['date']==a['game_date_pt'] and t(a['issued_at'])<t(a['start_utc'])<t(b['graded_at']) and t(a['start_utc'])<t(b['native_market']['settlement_ts']) and b['native_market']['status']=='finalized' and max(t(x['received']) for x in a['source_pages'])<=t(a['issued_at'])
assert len(rows)==2*len(extra) and len(extra)==204
assert len({r['game'] for r in rows})==R['new_all']['games'] and len({r['date'] for r in rows})==R['new_all']['dates'] and sum(r['y'] for r in rows)==R['new_all']['hits']
assert len({r['game'] for r in prior if r['date']<='2026-11-27'})==R['train_games']==17 and R['w'] is None
for col,key in [('p','mean_p'),('ask','mean_ask'),('y','hit_rate')]:assert math.isclose(sum(r[col] for r in rows)/len(rows),R['new_all'][key],abs_tol=1e-12)
def loss(p,y):
 q=min(.999,max(.001,p));return (p-y)**2,-math.log(q if y else 1-q)
for k,col in [('raw','p'),('ask','ask')]:
 v=np.array([loss(r[col],r['y']) for r in rows]).mean(axis=0);assert np.allclose(v,[R['new_all_scores'][k]['brier'],R['new_all_scores'][k]['ll']],atol=1e-12)
d=np.array([np.subtract(loss(r['p'],r['y']),loss(r['ask'],r['y'])) for r in rows]); pair=R['new_all_scores']['raw_minus_ask']; assert np.allclose(d.mean(axis=0),[pair['brier'],pair['ll']],atol=1e-12)
labels=sorted({r['game'] for r in rows});sets=[[i for i,r in enumerate(rows) if r['game']==v] for v in labels];sums=np.array([d[s].sum(axis=0) for s in sets]);sizes=np.array([len(s) for s in sets]);picks=np.random.default_rng(192).integers(len(labels),size=(10000,len(labels)));ci=np.quantile(sums[picks].sum(axis=1)/sizes[picks].sum(axis=1)[:,None],[.025,.975],axis=0).T;assert np.allclose(ci,pair['game_ci'],atol=1e-12) and pair['date_ci'] is None
for label,lo,hi in [('0–10%',0,.1),('10–30%',.1,.3),('30–50%',.3,.5),('50–70%',.5,.7),('70–80%',.7,.8),('80–90%',.8,.9),('90–95%',.9,.95),('95–100%',.95,1.000001),('70–90%',.7,.9)]:
 a=[r for r in rows if lo<=r['p']<hi]; b=R['new_all_buckets'][label];assert len(a)==b['n'] and sum(r['y'] for r in a)==b['hits'] and len({r['game'] for r in a})==b['games']
 if a: assert math.isclose(sum(r['p'] for r in a)/len(a),b['mean_p'],abs_tol=1e-12) and math.isclose(sum(r['ask'] for r in a)/len(a),b['mean_ask'],abs_tol=1e-12)
out={'verified':True,'new_tickers':len(extra),'new_sides':len(rows),'games':len(labels),'prior_sides':len(prior),'bootstrap_draws':10000,'prior_training_games':17}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
