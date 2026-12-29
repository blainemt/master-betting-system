#!/usr/bin/env python3
"""Check saved pilot receipts without fetching, settlement, or the study selector."""
import base64,datetime as dt,gzip,hashlib,json,math
from pathlib import Path
H=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
p=H/'pilot.receipt.json.gz';stored=json.loads((H/'pilot.cohort.json').read_text());assert sha(p.read_bytes())==stored['receipt_sha256']
r=json.loads(gzip.decompress(p.read_bytes()));documents=[]
for x in r['reads']:
 b=base64.b64decode(x['body_b64'],validate=True);assert sha(b)==x['sha256'] and x['status']==200;documents.append(json.loads(b))
assert len(documents)==3
markets={}
for doc in documents[1:]:
 for e in doc['events']:
  for m in e.get('markets',[]):markets[m['ticker']]=m
schedules={str(e['id']):e for e in documents[0]['events']}
end=dt.datetime.fromisoformat(r['reads'][-1]['end']); seen=set();count=0
for pair in stored['selected']:
 assert pair['schedule_id'] not in seen;seen.add(pair['schedule_id'])
 e=schedules[pair['schedule_id']]; assert e['status']['type']['state']=='pre'
 start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'));assert (start-end).total_seconds()>=95*60
 a=pair['first_half']; b=pair['full_game']
 for side in [a,b]:
  m=markets[side['ticker']];assert m['status'] in ('active','open')
  ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
  bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
  assert abs(ask-side['ask'])<1e-12 and abs(bid-side['bid'])<1e-12 and 0<bid<=ask<1 and .4<=ask<=.9
 assert abs(pair['forecasts']['independence']-a['ask']*b['ask'])<1e-12
 for label,t in [('theta_minus_0_5',-.5),('theta_plus_0_5',.5),('theta_plus_1_0',1.)]:
  x=pair['forecasts'][label];aa=a['ask'];bb=b['ask'];assert max(0,aa+bb-1)<=x<=min(aa,bb)
  assert abs(x*(1-aa-bb+x)-math.exp(t)*(aa-x)*(bb-x))<1e-10
 count+=1
assert count==stored['counts']['selected_pairs']==10
out={'receipt_hashes_verified':len(r['reads']),'selected_quote_and_time_checks':count,'distinct_games':len(seen),'all_checks_passed':True,'limitations':'Does not reconstruct completeness, team identity, schedule provenance, native rules, book depth, quote persistence or execution.'}
(H/'pilot.verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
