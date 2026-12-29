#!/usr/bin/env python3
"""Verify receipt hashes, exact book arithmetic and pre-tip timings, no outcomes."""
import datetime as dt, gzip, hashlib, json, math
from pathlib import Path
P=Path(__file__).resolve().parent
D=json.loads((P/'capture_summary.json').read_text());errors=[];bodies={}
for r in D['receipts']:
 try:
  raw=gzip.decompress((P/r['file']).read_bytes())
  assert r['http_status']==200 and len(raw)==r['bytes'] and hashlib.sha256(raw).hexdigest()==r['sha256']
  bodies[r['file']]=json.loads(raw)
 except Exception as e:errors.append('receipt '+str(r.get('file'))+' '+repr(e))
for key,path in [('prereg_sha256',P/'PREREG.md'),('code_sha256',P/'capture.py')]:
 if hashlib.sha256(path.read_bytes()).hexdigest()!=D[key]:errors.append(key+' mismatch')
seen=set();screens=[0,0,0,0]
for x in D['selected']:
 try:
  assert x['game_id'] not in seen;seen.add(x['game_id'])
  start=dt.datetime.fromisoformat(x['start_utc']);end=dt.datetime.fromisoformat(x['book_end_utc']);assert (start-end).total_seconds()>=95*60
  b=bodies[x['book_receipt_file']]['orderbook_fp'];nb,ns=max((float(a),float(z)) for a,z in b['no_dollars']);yb,ys=max((float(a),float(z)) for a,z in b['yes_dollars'])
  assert ns>=1 and ys>=1 and abs(x['yes_ask']-(1-nb))<1e-9 and abs(x['no_ask']-(1-yb))<1e-9
  assert abs(x['yes_ask_size']-ns)<1e-9 and abs(x['no_ask_size']-ys)<1e-9
  a=x['yes_ask'];n=x['no_ask'];q=a/(a+n);f=lambda v:1/(1+math.exp(-(math.log(q/(1-q))+v)));fee=lambda v:.07*v*(1-v)
  assert abs(q-x['market_q'])<1e-12 and abs(f(.1)-x['scenario_plus'])<1e-12 and abs(f(-.1)-x['scenario_minus'])<1e-12
  flags=[f(.1)>a+fee(a),1-f(-.1)>n+fee(n),f(.1)>a+.01+fee(a+.01),1-f(-.1)>n+.01+fee(n+.01)]
  assert flags==[x[k] for k in ['yes_screen','no_screen','yes_stress','no_stress']]
  screens=[a+int(b) for a,b in zip(screens,flags)]
 except Exception as e:errors.append('game '+x.get('game_id','?')+' '+repr(e))
c=D['counts'];assert c['shared_events']==sum(v for k,v in c.items() if k.startswith('excluded_'))+len(D['selected']);assert screens==[c[k] for k in ['yes_fee_screens','no_fee_screens','yes_stress_screens','no_stress_screens']]
out={'checks_ok':not errors,'receipts_verified':len(bodies),'games_verified':len(seen),'screen_counts':screens,'errors':errors,'limitations':'Arithmetic and source-byte integrity only; not an independent identity, source completeness, freshness, settlement, or fill audit.'}
with (P/'verification.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
print(json.dumps(out))
