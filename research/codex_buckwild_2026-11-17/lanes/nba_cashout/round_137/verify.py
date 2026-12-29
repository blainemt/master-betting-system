#!/usr/bin/env python3
"""Independently verify saved listing bytes, candidate sort, and family counts."""
import base64,gzip,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parent
with gzip.open(R/'listing_receipts.json.gz','rt') as f: listing=json.load(f)
manifest=json.loads((R/'candidate_roster.json').read_text())
checks=[]
def check(name,ok): checks.append({'check':name,'pass':bool(ok)})
check('listing compressed hash',hashlib.sha256((R/'listing_receipts.json.gz').read_bytes()).hexdigest()==manifest['listing_sha256'])
found={'NBA':{},'NFL':{}}; conflicts=set(); total=0; parse_ok=0
for receipt in listing['receipts']:
    raw=base64.b64decode(receipt.get('body_base64',''),validate=True)
    check('response body '+receipt['series']+' page '+str(receipt['page']),hashlib.sha256(raw).hexdigest()==receipt.get('sha256'))
    body=json.loads(raw); parse_ok+=1
    for m in body.get('markets',[]):
        total+=1; legs=m.get('mve_selected_legs'); ticker=m.get('ticker')
        if m.get('status') not in ('open','active') or not isinstance(ticker,str) or not ticker.startswith('KXMVE') or not isinstance(legs,list) or not 2<=len(legs)<=12: continue
        if not all(isinstance(a,dict) and isinstance(a.get('market_ticker'),str) and a.get('side') in ('yes','no') for a in legs): continue
        tt=[a['market_ticker'] for a in legs]
        if len(set(tt))!=len(tt):continue
        for sport,prefix,date in [('NBA','KXNBA','26DEC01'),('NFL','KXNFL','26DEC06')]:
            if not all(t.startswith(prefix) and date in t for t in tt):continue
            item={'ticker':ticker,'sport':sport,'legs':[{'ticker':a['market_ticker'],'side':a['side']} for a in legs]}
            old=found[sport].get(ticker)
            if old and old!=item:conflicts.add(ticker)
            else:found[sport][ticker]=item
for sport in found:
    chosen=[found[sport][t] for t in sorted(found[sport]) if t not in conflicts][:5]
    check(sport+' candidate count',len(found[sport])==manifest['candidate_counts'][sport])
    check(sport+' selected mapping and ordering',chosen==manifest['candidates'][sport])
check('listing row count',total==sum(v['rows'] for v in manifest['summary'].values()))
check('page count',parse_ok==sum(v['pages'] for v in manifest['summary'].values()))
result={'checks':checks,'passed':sum(c['pass'] for c in checks),'total':len(checks),'frame_rows':total,'limitations':'Not authentication of venue, clocks, source freshness, quote depth, official schedule or settlement.'}
with (R/'verification.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps({'passed':result['passed'],'total':result['total'],'rows':total}))
if result['passed']!=result['total']:raise SystemExit(1)
