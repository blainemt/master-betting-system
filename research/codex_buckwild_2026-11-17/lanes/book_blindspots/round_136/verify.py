#!/usr/bin/env python3
import base64,datetime as dt,gzip,hashlib,json,math
from pathlib import Path
H=Path(__file__).resolve().parent
cohort=json.loads((H/'capture_dec2.json').read_text())
compressed=(H/'receipt_dec2.json.gz').read_bytes()
receipt=json.loads(gzip.decompress(compressed)); assert hashlib.sha256(compressed).hexdigest()==cohort['receipt_sha256']
raw=[]
for r in receipt['reads']:
 b=base64.b64decode(r['body_b64']);assert hashlib.sha256(b).hexdigest()==r['sha256'];raw.append(json.loads(b))
assert receipt['protocol_sha256']==hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest()
assert receipt['code_sha256']==hashlib.sha256((H/'capture_dec2.py').read_bytes()).hexdigest()
assert not cohort['errors']
assert all(e.get('status',{}).get('type',{}).get('state')=='pre' for e in raw[0]['events'])
end=dt.datetime.fromisoformat(receipt['reads'][-1]['end']); markets={}
for page in raw[1:]:
 for ev in page['events']:
  for market in ev.get('markets',[]):markets[market['ticker']]=market
seen=set()
for row in cohort['selected']:
 assert row['schedule_id'] not in seen;seen.add(row['schedule_id'])
 assert (dt.datetime.fromisoformat(row['scheduled_start'])-end).total_seconds()>=95*60
 for side in ['favorite','underdog']:
  x=row[side];m=markets[x['ticker']]
  ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
  bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
  assert x['ask']==ask and x['bid']==bid and 0<bid<=ask<1
 a=row['favorite']['ask'];b=row['underdog']['ask'];margin=a+b-1;assert a>=b
 p=a/(a+b);z=math.log(p/(1-p));sig=lambda x:1/(1+math.exp(-x))
 for key,val in [('baseline',p),('plus',sig(z+.5*margin)),('minus',sig(z-.5*margin))]: assert abs(row['forecasts'][key]-val)<1e-12
assert len(seen)==cohort['counts']['selected']
result={'receipt_hashes':'pass','code_protocol_hashes':'pass','all_schedule_pregame':'pass','selected_unique':len(seen),'selected_prices_and_scenarios':'pass','min_lead_minutes':round(min((dt.datetime.fromisoformat(r['scheduled_start'])-end).total_seconds()/60 for r in cohort['selected']),2) if seen else None,'limits':'Does not independently validate complete selection, team identity, settlement rules, market depth or execution.'}
with (H/'verification.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(result))
