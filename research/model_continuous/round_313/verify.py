import collections,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_313')
rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()]; receipts=[json.loads(x) for x in (D/'quote_receipts.jsonl').read_text().splitlines()]; prior={r['ticker']:r for r in map(json.loads,Path('research/model_continuous/round_312/rows.jsonl').read_text().splitlines())}; result=json.loads((D/'results.json').read_text()); assert len(rows)==len(receipts)==len(prior)==result['source_sides'] and not result['exclusions']
for r,z in zip(rows,receipts):
 s=prior[r['ticker']];a=z['prior'];b=z['current'];assert r['ticker']==z['ticker']==a['ticker']==b['ticker'];assert r['y']==s['y'] and r['p']==s['p'] and r['ask']==s['ask'];assert a['observed_at']==s['prior_at'] and b['observed_at']==s['observed_at'];assert a['yes_bid']==s['prior_bid'] and a['yes_ask']==s['prior_ask'] and b['yes_bid']==s['current_bid'] and b['yes_ask']==s['ask']
 i=[]
 for q in (a,b):
  x,y=q['yes_bid_size'],q['yes_ask_size']; assert x>=0 and y>=0 and x+y>0;i.append((x-y)/(x+y))
 delta=(b['yes_bid']+b['yes_ask']-a['yes_bid']-a['yes_ask'])/2
 persist=(1 if i[0]>0 else -1)*min(abs(i[0]),abs(i[1])) if i[0]*i[1]>0 else 0
 assert math.isclose(delta,r['delta'],abs_tol=1e-14) and math.isclose(persist,r['persistence'],abs_tol=1e-14)
 logit=math.log(s['p']/(1-s['p']))+.5*delta+.05*i[1]
 for k,v in [('additive',logit),('qplus',logit+.5*delta*persist),('qminus',logit-.5*delta*persist)]:assert math.isclose(r[k],1/(1+math.exp(-v)),abs_tol=1e-14)
for fam in ('all','spread','total'):
 sub=[r for r in rows if fam=='all' or r['family']==fam]; out=result['results'][fam]; games=sorted({r['game'] for r in sub});assert out['n']==len(sub) and out['games']==len(games) and out['hits']==sum(r['y'] for r in sub) and out['nonzero_interaction']==sum(r['interaction']!=0 for r in sub)
 loss={}
 for k in ('p','ask','additive','qplus','qminus'):
  values=[]
  for r in sub:
   p=r[k]; y=r['y']; q=min(.999,max(.001,p));values.append(((p-y)**2,-math.log(q if y else 1-q)))
  loss[k]=np.array(values);m=loss[k].mean(axis=0); assert np.allclose(m,[out['metrics'][k]['brier'],out['metrics'][k]['logloss']],rtol=0,atol=1e-13)
 # Replay bootstrap using game loss sums and counts; independently avoids side-index resampling.
 groupidx={g:np.array([i for i,r in enumerate(sub) if r['game']==g]) for g in games};rng=np.random.default_rng(313); selections=rng.integers(0,len(games),(5000,len(games))); counts=np.array([len(groupidx[g]) for g in games]); den=counts[selections].sum(axis=1)
 for name,pair in out['paired'].items():
  a,b=name.split('-');v=loss[a]-loss[b]; sums=np.array([v[groupidx[g]].sum(axis=0) for g in games]);boots=sums[selections].sum(axis=1)/den[:,None];ci=np.quantile(boots,[.025,.975],axis=0);assert np.allclose(v.mean(axis=0),[pair['brier'],pair['logloss']],atol=1e-13) and np.allclose(ci[:,0],pair['brier_ci'],atol=1e-13) and np.allclose(ci[:,1],pair['logloss_ci'],atol=1e-13)
print(json.dumps({'rows_verified':len(rows),'families_verified':3,'bootstrap_draws_per_family':5000,'note':'Settlement provenance inherited from round 309; source receipt or fill custody is not established.'},indent=2))
