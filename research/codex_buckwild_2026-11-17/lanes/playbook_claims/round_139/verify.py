import base64,datetime as dt,gzip,hashlib,json
from decimal import Decimal as D
from pathlib import Path
p=Path(__file__).resolve().parent
capture=p/'capture_v3_2026-12-01.json.gz'; cohort=p/'frozen_cohort_v3_2026-12-01.json'
src=json.load(gzip.open(capture,'rt'));data=json.loads(cohort.read_text());assert data['source_sha256']==hashlib.sha256(capture.read_bytes()).hexdigest()
bodies=[];checked=0
for r in src['receipts']:
 if 'raw_base64' not in r:bodies.append({});continue
 b=base64.b64decode(r['raw_base64'],validate=True);assert hashlib.sha256(b).hexdigest()==r['sha256'];checked+=1;bodies.append(json.loads(b))
used=set();mins=[];durations=[];bounds=[]
for pair in data['rows']:
 lo,hi=pair['lower'],pair['upper'];assert lo['game']==hi['game']==pair['game'] and lo['event']==hi['event']==pair['event'];assert lo['ticker'] not in used and hi['ticker'] not in used;used.update((lo['ticker'],hi['ticker']))
 assert D(lo['strike'])<D(hi['strike']) and lo['receipt']==hi['receipt']
 assert lo['rules_primary'].count(lo['strike'])==hi['rules_primary'].count(hi['strike'])==1
 assert lo['rules_primary'].replace(lo['strike'],'<STRIKE>')==hi['rules_primary'].replace(hi['strike'],'<STRIKE>') and lo['rules_secondary']==hi['rules_secondary']
 i=lo['receipt'];rec=src['receipts'][i];assert rec['sha256']==lo['book_sha256']==hi['book_sha256'];duration=(rec['end_mono_ns']-rec['start_mono_ns'])/1e9;durations.append(duration);assert duration<=5
 start=dt.datetime.fromisoformat(lo['start'].replace('Z','+00:00'));end=dt.datetime.fromisoformat(rec['end_utc']);ahead=(start-end).total_seconds()/60;mins.append(ahead);assert ahead>=60
 books={x['ticker']:x for x in bodies[i]['orderbooks']}
 def best(t,side):
  arr=[(D(str(a)),D(str(n))) for a,n in books[t]['orderbook_fp'][side+'_dollars'] if D(str(n))>0 and 0<D(str(a))<1]
  px=max(a for a,n in arr);return px,sum(n for a,n in arr if a==px)
 for row in (lo,hi):
  for side in ('yes','no'):
   px,size=best(row['ticker'],side);assert px==D(row[side+'_bid']) and size==D(row[side+'_size']) and size>=1
 a=1-D(lo['no_bid']);b=1-D(hi['yes_bid']);fee=lambda x:D('.07')*x*(1-x);v=1-a-b-fee(a)-fee(b);assert a==D(pair['yes_ask']) and b==D(pair['no_ask']) and v==D(pair['bound']);bounds.append(v)
 if pair['stress'] is not None:assert 1-(a+D('.01'))-(b+D('.01'))-fee(a+D('.01'))-fee(b+D('.01'))==D(pair['stress'])
assert len(data['rows'])==data['counts']['selected_pairs'] and sum(x>0 for x in bounds)==data['counts']['positive_bound']
summary={'cohort_sha256':hashlib.sha256(cohort.read_bytes()).hexdigest(),'receipts_rehashed':checked,'selected_pairs_checked':len(bounds),'ticker_uniqueness':True,'minimum_minutes_before_scheduled_start':min(mins) if mins else None,'max_response_seconds':max(durations) if durations else None,'price_and_bound_recomputed':True,'limitations':'Does not independently reconstruct selection completeness, event identities, actual contract rules, settlement, exchange clock or execution.'}
with (p/'verification.json').open('x') as f:json.dump(summary,f,indent=2);f.write('\n')
print(json.dumps(summary))
