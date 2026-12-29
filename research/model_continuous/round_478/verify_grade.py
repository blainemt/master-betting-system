import datetime,gzip,hashlib,json,math
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_478');P=Path('research/model_continuous/round_440');result=json.loads((D/'grade_results.json').read_text());m=json.loads((D/'snapshot_manifest.json').read_text())
def load(d,name):
 b=gzip.decompress((d/(name+'.jsonl.gz')).read_bytes())
 if d==D:assert hashlib.sha256(b).hexdigest()==m[name]['sha256']
 return [json.loads(x) for x in b.splitlines() if x.strip()]
g,f,old,of=load(D,'grades'),load(D,'forecasts'),load(P,'grades'),load(P,'forecasts')
G={x['ticker']:x for x in g};F={x['ticker']:x for x in f};O={x['ticker']:x for x in old};OF={x['ticker']:x for x in of};assert len(G)==len(g) and len(F)==len(f) and all(G.get(k)==v for k,v in O.items()) and all(F.get(k)==v for k,v in OF.items())
new_all=sorted(G.keys()-O.keys()); new=[k for k in new_all if k in F and F[k].get('game_date_pt')=='2026-12-04']; r=[json.loads(x) for x in (D/'grade_delta.jsonl').read_text().splitlines()]; assert len(r)==len({(x['ticker'],x['side']) for x in r})==result['all']['n']
t=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00'));counts=Counter({'excluded_prior_date_tickers':len(new_all)-len(new)});eligible=set()
for ticker in new:
 if ticker not in F:counts['missing_forecast']+=1;continue
 x,z=F[ticker],G[ticker]
 if z.get('result') not in ('yes','no'):counts['nonbinary']+=1;continue
 try:
  assert x['event_id'] and x['event_id']==z['event_id']; assert x['native_market']['ticker']==ticker==z['native_market']['ticker']; assert x['native_market']['rules_primary']==z['native_market']['rules_primary']; assert z['native_market']['result']==z['result'];datetime.date.fromisoformat(x['game_date_pt']);assert t(x['issued_at'])<t(x['start_utc'])<t(z['graded_at']);assert t(z['native_market']['settlement_ts'])>t(x['start_utc']) and z['native_market']['status']=='finalized';assert x['source_pages'] and max(t(a['received']) for a in x['source_pages'])<=t(x['issued_at'])
 except (KeyError,ValueError,TypeError,AssertionError):counts['invalid_identity_or_time']+=1;continue
 counts['accepted_tickers']+=1
 for side in ('yes','no'):
  try:
   p=float(x[side+'_model_p']);a=float(x[side+'_ask']);assert a==float(x['native_market'][side+'_ask_dollars']);assert math.isfinite(p) and math.isfinite(a) and 0<=p<=1 and 0<=a<=1
  except (KeyError,ValueError,TypeError,AssertionError):counts['invalid_side']+=1;continue
  if p<=.05 or p>=.95 or any(x.get(k) is True for k in ('model_p_saturated','model_p_capped',side+'_model_p_saturated',side+'_model_p_capped')):counts['saturated_side']+=1;continue
  eligible.add((ticker,side))
assert dict(counts)==result['exclusions'] and eligible=={(x['ticker'],x['side']) for x in r}
for v in r:
 x,z=F[v['ticker']],G[v['ticker']]; assert v['p']==x[v['side']+'_model_p'] and v['ask']==x[v['side']+'_ask'] and v['y']==int(z['result']==v['side']) and v['game']==x['event_id'] and v['date']==x['game_date_pt'] and v['series']==x['series']
assert len({x['game'] for x in r})==result['all']['games'] and len({x['date'] for x in r})==result['all']['dates'] and sum(x['y'] for x in r)==result['all']['hits']
def loss(p,y):
 q=min(.999,max(.001,p));return (p-y)**2,-math.log(q if y else 1-q)
d=np.array([np.subtract(loss(x['p'],x['y']),loss(x['ask'],x['y'])) for x in r]);sc=result['scores'];assert np.allclose(d.mean(axis=0),[sc['brier'],sc['logloss']],atol=1e-12)
labels=sorted({x['game'] for x in r});groups=[[i for i,x in enumerate(r) if x['game']==g] for g in labels];sums=np.array([d[ix].sum(axis=0) for ix in groups]);sizes=np.array([len(ix) for ix in groups]);pick=np.random.default_rng(192).integers(len(labels),size=(10000,len(labels)));ci=np.quantile(sums[pick].sum(axis=1)/sizes[pick].sum(axis=1)[:,None],[.025,.975],axis=0).T;assert (sc['game_ci'] is None if len(labels)<2 else np.allclose(ci,sc['game_ci'],atol=1e-12)) and sc['date_ci'] is None
for k,(lo,hi) in {'0-10':(0,.1),'10-30':(.1,.3),'30-50':(.3,.5),'50-70':(.5,.7),'70-80':(.7,.8),'80-90':(.8,.9),'90-95':(.9,.95),'70-90':(.7,.9)}.items():
 a=[x for x in r if lo<=x['p']<hi];s=result['buckets'][k];assert len(a)==s['n'] and sum(x['y'] for x in a)==s['hits'] and (not a or (math.isclose(sum(x['p'] for x in a)/len(a),s['mean_p']) and math.isclose(sum(x['ask'] for x in a)/len(a),s['mean_ask'])))
for name,entry in result['series'].items():
 a=[x for x in r if x['series']==name]; e=entry['stats']; assert len(a)==e['n'] and len({x['game'] for x in a})==e['games'] and sum(x['y'] for x in a)==e['hits']
 diff=np.array([np.subtract(loss(x['p'],x['y']),loss(x['ask'],x['y'])) for x in a]); q=entry['scores']; assert np.allclose(diff.mean(axis=0),[q['brier'],q['logloss']],atol=1e-12)
 labs=sorted({x['game'] for x in a}); groups=[[i for i,x in enumerate(a) if x['game']==lab] for lab in labs]; sums=np.array([diff[ix].sum(axis=0) for ix in groups]); sizes=np.array([len(ix) for ix in groups]); picks=np.random.default_rng(192).integers(len(labs),size=(10000,len(labs))); ci=np.quantile(sums[picks].sum(axis=1)/sizes[picks].sum(axis=1)[:,None],[.025,.975],axis=0).T; assert (q['game_ci'] is None if len(labs)<2 else np.allclose(ci,q['game_ci'],atol=1e-12))
out={'verified':True,'new_tickers':len(G.keys()-O.keys()),'new_sides':len(r),'games':len({x['game'] for x in r}),'prior_grade_rows_unchanged':len(O),'bootstrap_draws':10000};(D/'grade_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
