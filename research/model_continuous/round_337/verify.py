import collections, datetime, hashlib, json, math
from pathlib import Path
import numpy as np
P=Path('research/model_continuous'); D=P/'round_337'
def get(p): return [json.loads(s) for s in p.read_text().splitlines()]
source=get(P/'round_313/rows.jsonl'); receipts=get(P/'round_313/quote_receipts.jsonl'); actual=get(D/'rows.jsonl'); result=json.loads((D/'results.json').read_text()); by={q['ticker']:q for q in receipts}; assert len(by)==len(receipts)==len(source)==len(actual)==result['source_sides'] and not result['exclusions']
for filename, digest in result['sha256'].items():
 assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==digest
for r,s in zip(actual,source):
 q=by[s['ticker']]; a,b=q['prior'],q['current']; assert r['ticker']==s['ticker'] and r['game']==s['game'] and r['y']==s['y'] and r['p']==s['p'] and r['ask']==s['ask']; assert a['observed_at']==s['prior_at'] and b['observed_at']==s['observed_at'] and a['yes_bid']==s['prior_bid'] and a['yes_ask']==s['prior_ask'] and b['yes_bid']==s['current_bid'] and b['yes_ask']==s['ask'] and b['model_p']==s['p']; assert a['market_status']==b['market_status']=='active'; assert str(a['game_id'])==str(b['game_id'])==s['game']; dt=lambda x:datetime.datetime.fromisoformat(x.replace('Z','+00:00')); assert dt(a['observed_at'])<dt(b['observed_at'])<dt(s['start_utc'])<dt(s['settlement_ts']); assert b['volume']>=a['volume']>=0
 v=b['volume']>a['volume']; g=0.
 for side,sgn in [('bid',-1),('ask',1)]:
  av=a['yes_'+side+'_size']; bv=b['yes_'+side+'_size']; assert math.isfinite(av) and math.isfinite(bv) and av>=0 and bv>=0
  if v and a['yes_'+side]==b['yes_'+side]: g+=sgn*max(0,av-bv)/(1+bv+av)
  expected=max(0,av-bv)/(1+bv+av) if v and a['yes_'+side]==b['yes_'+side] else 0
  assert abs(expected-r[side+'_depletion'])<1e-12
 d=(b['yes_bid']+b['yes_ask'])/2-(a['yes_bid']+a['yes_ask'])/2
 assert abs(g-r['g'])<1e-12 and abs(d-r['d'])<1e-12 and v==r['volume_positive']; base=math.log(s['p']/(1-s['p']))+.5*d+.05*g
 for k,scale in [('control',0),('plus',.5),('minus',-.5)]: assert abs(r[k]-1/(1+math.exp(-(base+scale*d*g))))<1e-12
for fam in ('all','spread','total'):
 sub=[x for x in actual if fam=='all' or x['family']==fam]; out=result['results'][fam]; games=sorted({x['game'] for x in sub}); assert out['n']==len(sub) and out['games']==len(games) and out['dates']==len({x['date'] for x in sub}) and out['hits']==sum(x['y'] for x in sub) and out['volume_positive']==sum(x['volume_positive'] for x in sub) and out['bid_depletion_n']==sum(x['bid_depletion']>0 for x in sub) and out['ask_depletion_n']==sum(x['ask_depletion']>0 for x in sub) and out['nonzero_g']==sum(x['g']!=0 for x in sub) and out['nonzero_interaction']==sum(x['interaction']!=0 for x in sub)
 losses={}
 for k in ('p','ask','control','plus','minus'):
  ll=[]
  for x in sub:
   p=x[k]; y=x['y']; z=min(.999,max(.001,p)); ll.append(((p-y)**2,-y*math.log(z)-(1-y)*math.log(1-z)))
  losses[k]=np.array(ll); assert abs(np.mean([x[k] for x in sub])-out['metrics'][k]['mean_p'])<1e-12
  for i,metric in enumerate(('brier','logloss')): assert abs(np.mean(losses[k][:,i])-out['metrics'][k][metric])<1e-12
 game_idx={g:i for i,g in enumerate(games)}; ids=np.array([game_idx[x['game']] for x in sub]); rng=np.random.default_rng(337); sampled=rng.integers(0,len(games),size=(5000,len(games))); counts=np.array([(ids==i).sum() for i in range(len(games))]); denom=counts[sampled].sum(axis=1)
 for key,metrics in out['paired'].items():
  a,b=key.split('-'); diff=losses[a]-losses[b]; per=np.array([diff[ids==i].sum(axis=0) for i in range(len(games))]); means=per[sampled].sum(axis=1)/denom[:,None]
  for j,m in enumerate(('brier','logloss')):
   assert abs(diff[:,j].mean()-metrics[m])<1e-12 and np.allclose(np.quantile(means[:,j],[.025,.975]),metrics[m+'_ci'],rtol=0,atol=1e-12)
(D/'verification.json').write_text(json.dumps({'status':'pass','source_rows':len(source),'checks':'Unique saved receipt joins, ordered times, feature and probability reconstruction, all score counts, losses, paired differences and game-bootstrap intervals. Inherits prior settlement validation and cannot establish issuance, update sequence or fills.'},indent=2)+'\n'); print((D/'verification.json').read_text())
