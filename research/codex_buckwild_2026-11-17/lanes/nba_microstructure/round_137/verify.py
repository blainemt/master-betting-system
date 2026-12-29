#!/usr/bin/env python3
"""Independent arithmetic and custody checks, not venue or settlement authentication."""
import datetime as dt,gzip,hashlib,json
from decimal import Decimal as D
from pathlib import Path
H=Path(__file__).resolve().parent
with gzip.open(H/'pass1.json.gz','rt') as f:a=json.load(f)
with gzip.open(H/'pass2.json.gz','rt') as f:b=json.load(f)
r=json.loads((H/'results.json').read_text()); s=r['summary']; checks=0

def check(x):
 global checks
 assert x
 checks+=1

def event_data(q):return {e['event_ticker']:e for req in q['reads'] if 'events?' in req['url'] for e in req['body']['events'] if '26DEC01' in e['event_ticker']}
def cost(p):p=D(str(p));return p+D('.07')*p*(1-p)
first=event_data(a);second=event_data(b)
check(not a['errors'] and not b['errors'])
check((dt.datetime.fromisoformat(b['reads'][0]['start_utc'])-dt.datetime.fromisoformat(a['completed_utc'])).total_seconds()>=60)
for p in ('pass1','pass2'):check(hashlib.sha256((H/(p+'.json.gz')).read_bytes()).hexdigest()==s['receipts'][p])
check(len(first)==8 and len(second)==8 and len(r['pairs'])==s['pairs']['paired_both_passes'])
marks={}
for eid in first:
 for phase,source in [('first',first),('second',second)]:
  for m in source[eid]['markets']:marks[(phase,m['ticker'])]=m
for pair in r['pairs']:
 for phase in ('first','second'):
  l=marks[(phase,pair['low'])];h=marks[(phase,pair['high'])]
  check(l['event_ticker']==h['event_ticker']==pair['event'])
  check(D(str(l['floor_strike']))<D(str(h['floor_strike'])))
  for direction,p,q in [('protective',l['yes_ask_dollars'],h['no_ask_dollars']),('reverse',h['yes_ask_dollars'],l['no_ask_dollars'])]:
   margin=1-cost(p)-cost(q)
   check(abs(float(margin)-pair[f'{direction}_{phase}'])<1e-12)
   pp=D(str(p))+D('.01');qq=D(str(q))+D('.01')
   expected=None if pp>=1 or qq>=1 else float(1-cost(pp)-cost(qq))
   actual=pair[f'{direction}_{phase}_stress']
   check((actual is None and expected is None) or (actual is not None and expected is not None and abs(actual-expected)<1e-12))
for name,v in s['directions'].items():
 direction,phase=name.split('_'); vals=[row[name] for row in r['pairs']]; stress=[row[name+'_stress'] for row in r['pairs'] if row[name+'_stress'] is not None]
 check(len(vals)==v['n'] and sum(x>0 for x in vals)==v['positive_margin'])
 check(len(stress)==v['stress_eligible'] and sum(x>0 for x in stress)==v['stress_positive_margin'])
 check(not vals or abs(sum(vals)/len(vals)-v['mean_margin'])<1e-12)
verification={'passed':True,'checks':checks,'scope':'receipt hashes, elapsed time, ticker identity, ordering, fee marks, stress and aggregate counts; no independent schedule, depth, selection completeness, settlement, source, CI, or execution authentication'}
(H/'verification.json').write_text(json.dumps(verification,indent=2)+'\n');print(json.dumps(verification))
