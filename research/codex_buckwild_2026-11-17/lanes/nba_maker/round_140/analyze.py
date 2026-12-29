#!/usr/bin/env python3
"""Summarize and independently check stored prospective quote receipt; no outcomes."""
import base64,collections,gzip,hashlib,json,statistics
from pathlib import Path
P=Path(__file__).resolve().parent
with gzip.open(P/'receipt.json.gz','rt') as f:d=json.load(f)
out=d['result'];rows=out['intentions'];errors=[]
for i,r in enumerate(d['receipts']):
 if 'raw_b64' in r:
  raw=base64.b64decode(r['raw_b64'],validate=True)
  if hashlib.sha256(raw).hexdigest()!=r['sha256']:errors.append('receipt hash '+str(i))
for i,x in enumerate(rows):
 if not (x['bid_cents']<x['ask_cents'] and 1<=x['paper_bid_cents']<x['ask_cents'] and x['paper_bid_cents']<=x['mid_cents']):errors.append('invalid bid '+str(i))
 expected=next((a['seconds'] for a in x['path'] if a['ask_cents']<x['paper_bid_cents']),None)
 if (expected is not None)!=x['through'] or expected!=x['first_through_seconds']:errors.append('crossing '+str(i))
 prev=0
 for a in x['path']:
  if a['seconds']-prev>45.000001 or a['seconds']<=prev:errors.append('gap '+str(i))
  prev=a['seconds']
 if abs(x['saving']-(x['ask_cents']-x['paper_bid_cents'])/100)>1e-9:errors.append('saving '+str(i))
 price=x['paper_bid_cents']/100
 if abs(x['fee_stress_saving']-(x['saving']-.07*price*(1-price)))>1e-9:errors.append('fee '+str(i))
summary=[]
for side in ['yes','no']:
 for rule in ['mid','mid-1','mid-2','bid+1']:
  for depth in ['small','large']:
   sub=[x for x in rows if (x['side'],x['rule'],x['depth_bucket'])==(side,rule,depth)]
   cross=[x for x in sub if x['through']]
   summary.append({'side':side,'rule':rule,'depth':depth,'n':len(sub),'games':len({x['game'] for x in sub}),'through':len(cross),'median_observed_seconds':statistics.median([x['first_through_seconds'] for x in cross]) if cross else None,'mean_saving_cents':100*statistics.mean(x['saving'] for x in sub) if sub else None,'mean_fee_stress_cents':100*statistics.mean(x['fee_stress_saving'] for x in sub) if sub else None,'plus1_eligible':sum(x['plus1_saving'] is not None for x in sub),'mean_plus1_stress_cents':100*statistics.mean(x['plus1_saving'] for x in sub if x['plus1_saving'] is not None) if any(x['plus1_saving'] is not None for x in sub) else None})
result={'source_counts':out['counts'],'source_errors':out['errors'],'receipt_count':len(d['receipts']),'verification_errors':errors,'games':len({x['game'] for x in rows}),'tickers':len({x['ticker'] for x in rows}),'rows':len(rows),'unique_sides':len({(x['ticker'],x['side']) for x in rows}),'path_lengths':dict(collections.Counter(len(x['path']) for x in rows)),'censor_reasons':dict(collections.Counter(x['censor'] for x in rows)),'summary':summary,'outcomes_accessed':out['outcomes_accessed']}
(P/'summary.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps(result,indent=2))
if errors:raise SystemExit(1)
