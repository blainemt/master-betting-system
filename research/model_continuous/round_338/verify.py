import collections, datetime, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_338'); S=Path('research/model_continuous/round_313/rows.jsonl'); Q=Path('research/cbb_track_2026-11-30/shadow/quotes.jsonl')
source={r['ticker']:r for r in map(json.loads,S.open())}; out=list(map(json.loads,(D/'rows.jsonl').open())); result=json.loads((D/'results.json').read_text()); obs=collections.defaultdict(list)
for s in Q.open():
 q=json.loads(s)
 if q.get('ticker') in source:obs[q['ticker']].append(q)
for path,expected in result['sha256'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected
assert len(out)==len({r['ticker'] for r in out})==result['results']['all']['n']
assert len(source)-len(out)==result['exclusions']['fewer_than_three_snapshots']==3
assert all(len([q for q in obs[t] if q['observed_at']<=r['observed_at']])<3 for t,r in source.items() if t not in {v['ticker'] for v in out})
for v in out:
 r=source[v['ticker']]; a,b,c=v['snapshots']; relevant=sorted((q for q in obs[v['ticker']] if q['observed_at']<=r['observed_at']),key=lambda q:q['observed_at'])[-3:]; assert [a,b,c]==relevant
 assert all(v[k]==r[k] for k in ('ticker','game','date','family','p','ask','y'))
 for q in (a,b,c):
  assert str(q['game_id'])==r['game'] and q['ticker']==r['ticker'] and q['side']=='yes' and q['family']==r['family'] and q['market_status']=='active' and q['start_utc']==r['start_utc']
  assert 0<=q['yes_bid']<=q['yes_ask']<=1 and q['yes_bid_size']>=0 and q['yes_ask_size']>=0 and q['yes_bid_size']+q['yes_ask_size']>0
 assert a['observed_at']<b['observed_at']<c['observed_at']<r['start_utc']<r['settlement_ts'] and c['yes_ask']==r['ask'] and c['model_p']==r['p']
 def f(k):
  price='yes_'+k; size=price+'_size'
  return (c[size]-b[size])/(1+a[size]) if a[price]==b[price]==c[price] and a[size]>b[size] and c[size]>b[size] else 0
 br,ar=f('bid'),f('ask'); move=(c['yes_bid']+c['yes_ask']-a['yes_bid']-a['yes_ask'])/2; z=br-ar
 for k,x in [('bid_recovery',br),('ask_recovery',ar),('r',z),('d',move),('interaction',move*z)]: assert math.isclose(v[k],x,abs_tol=1e-12)
 x=math.log(r['p']/(1-r['p']))+.5*move+.05*z
 for k,xx in [('control',x),('plus',x+.5*move*z),('minus',x-.5*move*z)]:assert math.isclose(v[k],1/(1+math.exp(-xx)),abs_tol=1e-12)
for family in ('all','spread','total'):
 rows=[v for v in out if family=='all' or v['family']==family]; res=result['results'][family]; games=sorted({v['game'] for v in rows}); y=np.array([v['y'] for v in rows]); assert (len(rows),len(games),int(y.sum()))==(res['n'],res['games'],res['hits'])
 assert sum(v['bid_recovery']>0 for v in rows)==res['bid_recovery_n'] and sum(v['ask_recovery']>0 for v in rows)==res['ask_recovery_n'] and sum(v['interaction']!=0 for v in rows)==res['nonzero_interaction']
 losses={}
 for k in ('p','ask','control','plus','minus'):
  pp=np.array([v[k] for v in rows]); clipped=np.clip(pp,.001,.999); losses[k]=np.stack(((pp-y)**2,-y*np.log(clipped)-(1-y)*np.log1p(-clipped)),axis=1)
  for name,val in [('mean_p',np.mean(pp)),('brier',np.mean(losses[k][:,0])),('logloss',np.mean(losses[k][:,1]))]:assert math.isclose(res['metrics'][k][name],val,abs_tol=1e-12)
 groups=[np.array([i for i,v in enumerate(rows) if v['game']==g]) for g in games]; rng=np.random.default_rng(338); draws=[np.concatenate([groups[j] for j in rng.integers(len(games),size=len(games))]) for _ in range(5000)]
 for pair,value in res['paired'].items():
  a,b=pair.split('-'); dif=losses[a]-losses[b]; ci=np.quantile(np.array([np.mean(dif[ix],axis=0) for ix in draws]),[.025,.975],axis=0)
  assert np.allclose([value['brier'],value['logloss']],dif.mean(axis=0),atol=1e-12) and np.allclose(value['brier_ci'],ci[:,0],atol=1e-12) and np.allclose(value['logloss_ci'],ci[:,1],atol=1e-12)
(D/'verification.json').write_text(json.dumps({'status':'passed','source_sides':len(source),'scored_sides':len(out),'hashes_verified':len(result['sha256']),'game_bootstrap_draws':5000,'limitations':'Inherits original settlement verification; no independent execution, feed completeness, or prequote model issuance proof.'},indent=2)+'\n')
print('verification passed')
