#!/usr/bin/env python3
"""Verify recorded pilot hashes, selected native top-book levels and odds identity."""
import base64,datetime as dt,gzip,hashlib,json,math
from pathlib import Path
h=Path(__file__).resolve().parent;root=h.parent
sha=lambda b:hashlib.sha256(b).hexdigest()
result=json.loads((h/'pilot_2026-11-24_results.json').read_text());raw=(h/'pilot_2026-11-24_receipts.json.gz').read_bytes();assert sha(raw)==result['receipt_sha256']
receipt=json.loads(gzip.decompress(raw));assert receipt['result']['selection']==result['selection']
for name,digest in result['hashes'].items():assert sha((root/name).read_bytes())==digest
books={};n=0
for rec in receipt['reads']:
 if 'body' not in rec:continue
 body=base64.b64decode(rec['body'],validate=True);assert sha(body)==rec['sha256'];n+=1
 obj=json.loads(body)
 if 'orderbooks' in obj:
  for b in obj['orderbooks']:
   assert b['ticker'] not in books;books[b['ticker']]=b
checks=[]
for pair in result['selection']:
 legs=pair['legs'];assert len(legs)==2 and [x['side'] for x in legs]==['yes','no']
 assert legs[0]['player_token']!=legs[1]['player_token']
 for leg in legs:
  b=books[leg['ticker']]['orderbook_fp']; key='no_dollars' if leg['side']=='yes' else 'yes_dollars';p,size=map(float,b[key][-1]);assert abs((1-p)-leg['ask'])<1e-9 and abs(size-leg['size'])<1e-9 and size>=1
 a,b=[x['ask'] for x in legs]
 assert abs(pair['forecasts']['independence']-a*b)<1e-12
 for name,theta in [('negative',-.5),('positive',.5)]:
  x=pair['forecasts'][name];assert max(0,a+b-1)<=x<=min(a,b);assert abs(x*(1-a-b+x)-math.exp(theta)*(a-x)*(b-x))<1e-10
 end=dt.datetime.fromisoformat(pair['book_end']);tip=dt.datetime.fromisoformat(pair['start']);assert end<tip
 checks.append({'game':pair['game'],'legs_checked':len(legs),'native_price_size_match':True,'odds_equation_match':True,'book_before_scheduled_start':True})
out={'receipt_sha256':result['receipt_sha256'],'response_hashes_verified':n,'frozen_source_hashes_verified':len(result['hashes']),'selected_pairs':checks,'limitations':'Does not independently establish matching completeness, venue clock, eligibility, rules, price persistence, execution, or outcome.'}
(h/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out))
