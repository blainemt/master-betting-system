import hashlib,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_339')
with (D/'results.json').open() as f: result=json.load(f)
for name,h in result['sha256'].items():
 with open(name,'rb') as f: assert hashlib.sha256(f.read()).hexdigest()==h
with open('research/model_continuous/round_338/rows.jsonl') as f: src={x['ticker']:x for x in map(json.loads,f)}
with open('research/model_continuous/round_313/rows.jsonl') as f: originals={x['ticker']:x for x in map(json.loads,f)}
with (D/'rows.jsonl').open() as f: rows=list(map(json.loads,f))
assert len(rows)==len(src)==result['source_sides']==result['scored_sides'] and len({r['ticker'] for r in rows})==len(rows)
for out in rows:
 inp=src[out['ticker']]; orig=originals[out['ticker']]; qs=inp['snapshots']
 assert all(inp[k]==orig[k]==out[k] for k in ('ticker','game','date','family','p','ask','y'))
 assert qs[-1]['observed_at']==orig['observed_at'] and qs[-1]['yes_ask']==out['ask'] and qs[-1]['model_p']==out['p']
 mids=np.array([(z['yes_bid']+z['yes_ask'])/2 for z in qs]); imb=np.array([(z['yes_bid_size']-z['yes_ask_size'])/(z['yes_bid_size']+z['yes_ask_size']) for z in qs]); steps=np.diff(mids); d=mids[-1]-mids[0]
 v=steps[0] if steps[0]*steps[1]<0 else 0.; s=np.sign(imb[0])*min(abs(imb)) if (np.all(imb>0) or np.all(imb<0)) else 0.
 logits=math.log(out['p'])-math.log1p(-out['p'])+.5*d+.05*imb[2]+.5*v
 probs=1/(1+np.exp(-np.array([logits,logits+.5*v*s,logits-.5*v*s])))
 for actual, expected in zip((out['d'],out['v'],out['s'],out['interaction'],out['control'],out['plus'],out['minus']),(d,v,s,v*s,*probs)): assert abs(actual-expected)<1e-12
 assert np.allclose(out['midpoints'],mids,rtol=0,atol=1e-14) and np.allclose(out['imbalances'],imb,rtol=0,atol=1e-14)
for family in ('all','spread','total'):
 sub=[x for x in rows if family=='all' or x['family']==family]; calc=result['results'][family]; games=sorted({x['game'] for x in sub}); y=np.array([x['y'] for x in sub]); ng=len(games)
 assert (len(sub),ng,len({x['date'] for x in sub}),int(sum(y)))==(calc['n'],calc['games'],calc['dates'],calc['hits'])
 for name,key in [('reversal_n','v'),('persistent_n','s'),('interaction_n','interaction')]: assert sum(x[key]!=0 for x in sub)==calc[name]
 loss={}
 for key in ('p','ask','control','plus','minus'):
  p=np.array([x[key] for x in sub]); clip=np.clip(p,.001,.999); loss[key]=np.array([(p-y)**2,-np.log(np.where(y==1,clip,1-clip))]).T
  for name,actual in [('mean_p',p.mean()),('brier',loss[key][:,0].mean()),('logloss',loss[key][:,1].mean())]: assert abs(actual-calc['metrics'][key][name])<1e-12
 group=np.array([games.index(x['game']) for x in sub]); sizes=np.bincount(group,minlength=ng); rng=np.random.default_rng(339); choices=rng.integers(0,ng,(5000,ng)); weights=np.array([np.bincount(c,minlength=ng) for c in choices]); denom=weights@sizes
 for pair,reported in calc['paired'].items():
  a,b=pair.split('-'); delta=loss[a]-loss[b]; sums=np.array([[delta[group==i,j].sum() for j in range(2)] for i in range(ng)]); boots=(weights@sums)/denom[:,None]; ci=np.quantile(boots,[.025,.975],axis=0)
  assert abs(delta[:,0].mean()-reported['brier'])<1e-12 and abs(delta[:,1].mean()-reported['logloss'])<1e-12
  assert np.allclose(ci[:,0],reported['brier_ci'],rtol=0,atol=1e-12) and np.allclose(ci[:,1],reported['logloss_ci'],rtol=0,atol=1e-12)
(D/'verification.json').write_text(json.dumps({'status':'passed','rows_verified':len(rows),'source_hashes_verified':len(result['sha256']),'families_verified':3,'bootstrap_draws_per_family':5000,'limitations':'Inherits previous native settlement validation; no independent verification of quote feed completeness, model issuance or executable fills.'},indent=2)+'\n')
print('verification passed')
