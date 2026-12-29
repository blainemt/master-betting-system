#!/usr/bin/env python3
"""Audit recorded fields/arithmetic without fetching or opening any outcomes."""
import base64,datetime as dt,gzip,hashlib,json,math,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
raw=(H/'receipt.json.gz').read_bytes();data=json.loads(gzip.decompress(raw));co=json.loads((H/'cohort.json').read_text());claim=json.loads((H/'claim.json').read_text())
assert hashlib.sha256(raw).hexdigest()==co['receipt_sha256']
for n,h in data['hashes'].items():assert hashlib.sha256((H/n).read_bytes()).hexdigest()==h==claim['hashes'][n]
commit=subprocess.check_output(['git','show','-s','--format=%cI','2f42f1794'],text=True).strip()
assert dt.datetime.fromisoformat(commit)<=dt.datetime.fromisoformat(claim['at_utc'])
reads=data['reads'];responses=[]
for r in reads:
 body=base64.b64decode(r['body_b64']);assert hashlib.sha256(body).hexdigest()==r['sha256'] and r['status']==200
 assert dt.datetime.fromisoformat(r['start'])>=dt.datetime.fromisoformat(claim['at_utc'])
 responses.append(json.loads(body))
markets={}
for response in responses[1:]:
 for e in response['events']:
  for m in e['markets']:markets[m['ticker']]=m
fee=lambda p:.07*p*(1-p)
assert len({x['schedule_id'] for x in co['selected']})==len(co['selected'])==co['counts']['selected_games']
for x in co['selected']:
 assert (dt.datetime.fromisoformat(x['start'])-dt.datetime.fromisoformat(x['cutoff'])).total_seconds()>=95*60
 for side in ('winner','spread'):
  m=markets[x[side+'_ticker']];q=x[side+'_quote']
  for a,b in [('yes_bid_dollars','bid'),('yes_ask_dollars','ask'),('no_ask_dollars','no_ask'),('yes_ask_size_fp','yes_ask_size'),('yes_bid_size_fp','no_ask_inferred_size_from_yes_bid')]:assert abs(float(m[a])-q[b])<1e-9
  assert q['yes_ask_size']>0 and q['no_ask_inferred_size_from_yes_bid']>0 and abs(q['no_ask']-(1-q['bid']))<1e-8
  for a in ('primary','secondary'):assert m['rules_'+a]==x[side+'_rules_'+a]
 for label,p,q in [('floor_pair',x['winner_quote']['ask'],x['spread_quote']['no_ask']),('reverse_pair',x['winner_quote']['no_ask'],x['spread_quote']['ask'])]:
  assert abs(x[label]['conditional_1_minus_cost']-(1-p-q-fee(p)-fee(q)))<1e-9
  if x[label]['stress_1_minus_cost'] is not None:assert abs(x[label]['stress_1_minus_cost']-(1-(p+.01)-(q+.01)-fee(p+.01)-fee(q+.01)))<1e-9
summary={'rows_verified':len(co['selected']),'receipt_sha256':co['receipt_sha256'],'commit':commit,'claim':claim['at_utc'],'response_end':reads[-1]['end'],'checked':'stored hashes, request chronology, individual saved price/size/rules and fee math, pregame buffer; not exhaustive selector, independent mapping, native rule interpretation, synchronized book or execution'}
with (H/'verification.json').open('x') as f:json.dump(summary,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(summary))
