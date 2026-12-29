import collections, datetime, gzip, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_478');S=Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6');P=Path('research/model_continuous/round_440')
raw=gzip.decompress((D/'grades.jsonl.gz').read_bytes());fore=gzip.decompress((D/'forecasts.jsonl.gz').read_bytes()); inventory=json.loads((D/'grade_inventory.json').read_text()); assert hashlib.sha256(raw).hexdigest()==inventory['grades_sha256'] and hashlib.sha256(fore).hexdigest()==inventory['forecasts_sha256']
def parse(raw):return [json.loads(s) for s in raw.splitlines() if s.strip()]
g,f,old,oldf=map(parse,(raw,fore,gzip.decompress((P/'grades.jsonl.gz').read_bytes()),gzip.decompress((P/'forecasts.jsonl.gz').read_bytes())))
def unique(a):
 c=collections.Counter(x.get('ticker') for x in a);assert all(v==1 for v in c.values());return {x['ticker']:x for x in a}
G,F,O,OF=map(unique,(g,f,old,oldf));assert all(G.get(k)==v for k,v in O.items()) and all(F.get(k)==v for k,v in OF.items())
new_all=sorted(G.keys()-O.keys()); assert len(new_all)==inventory['new_tickers']; new=[t for t in new_all if t in F and F[t].get('game_date_pt')=='2026-12-04']; counts=collections.Counter({'excluded_prior_date_tickers':len(new_all)-len(new)}); rows=[]
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
for t in new:
 if t not in F:counts['missing_forecast']+=1;continue
 x,z=F[t],G[t]
 if z.get('result') not in ('yes','no'):counts['nonbinary']+=1;continue
 try:
  assert dt(x['issued_at'])<dt(x['start_utc']);assert x['event_id']==z['event_id'] and x['event_id']; date=datetime.date.fromisoformat(x['game_date_pt']); assert z['native_market']['status']=='finalized';assert dt(z['graded_at'])>dt(x['start_utc']) and dt(z['native_market']['settlement_ts'])>dt(x['start_utc']);qr=max((r.get('received','') for r in x.get('source_pages',[])),default='');assert qr and dt(qr)<=dt(x['issued_at'])
 except (KeyError,ValueError,TypeError,AssertionError):counts['invalid_identity_or_time']+=1;continue
 counts['accepted_tickers']+=1
 for side in ('yes','no'):
  try:
   p=float(x[side+'_model_p']);a=float(x[side+'_ask']);assert math.isfinite(p) and math.isfinite(a) and 0<=p<=1 and 0<=a<=1
  except (KeyError,ValueError,TypeError,AssertionError):counts['invalid_side']+=1;continue
  if p<=.05 or p>=.95 or any(x.get(k) is True for k in ('model_p_saturated','model_p_capped',side+'_model_p_saturated',side+'_model_p_capped')):counts['saturated_side']+=1;continue
  rows.append(dict(ticker=t,game=x['event_id'],date=str(date),series=x['series'],side=side,p=p,ask=a,y=int(z['result']==side)))
def stats(a):
 return {'n':len(a),'games':len({r['game'] for r in a}),'dates':len({r['date'] for r in a}),'date_values':sorted({r['date'] for r in a}),'hits':sum(r['y'] for r in a),'mean_p':float(np.mean([r['p'] for r in a])) if a else None,'mean_ask':float(np.mean([r['ask'] for r in a])) if a else None}
def score(a):
 if not a:return None
 y=np.array([r['y'] for r in a]);p=np.array([r['p'] for r in a]);q=np.array([r['ask'] for r in a]); log=lambda v: -(y*np.log(np.clip(v,.001,.999))+(1-y)*np.log1p(-np.clip(v,.001,.999)))
 delta=np.stack([(p-y)**2-(q-y)**2,log(p)-log(q)],axis=1); result={'brier':float(delta[:,0].mean()),'logloss':float(delta[:,1].mean())}
 for col in ('game','date'):
  labs=sorted({r[col] for r in a})
  if len(labs)<2:result[col+'_ci']=None;continue
  idx={x:i for i,x in enumerate(labs)};sums=np.zeros((len(labs),2));sizes=np.zeros(len(labs))
  for i,r in enumerate(a):j=idx[r[col]];sums[j]+=delta[i];sizes[j]+=1
  rng=np.random.default_rng(192);pick=rng.integers(0,len(labs),size=(10000,len(labs)));result[col+'_ci']=np.quantile(sums[pick].sum(axis=1)/sizes[pick].sum(axis=1)[:,None],[.025,.975],axis=0).T.tolist()
 return result
buckets=[('0-10',0,.1),('10-30',.1,.3),('30-50',.3,.5),('50-70',.5,.7),('70-80',.7,.8),('80-90',.8,.9),('90-95',.9,.95),('70-90',.7,.9)]
result={'inventory':inventory,'exclusions':dict(counts),'all':stats(rows),'scores':score(rows),'buckets':{n:stats([r for r in rows if lo<=r['p']<hi]) for n,lo,hi in buckets},'series':{s:{'stats':stats(a),'scores':score(a)} for s in sorted({r['series'] for r in rows}) if (a:=[r for r in rows if r['series']==s])},'new_train_sides':sum(r['date']<='2026-11-27' for r in rows)}
assert hashlib.sha256(gzip.decompress((D/'grades.jsonl.gz').read_bytes())).hexdigest()==inventory['grades_sha256'] and hashlib.sha256(gzip.decompress((D/'forecasts.jsonl.gz').read_bytes())).hexdigest()==inventory['forecasts_sha256']
(D/'grade_delta.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'grade_results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
