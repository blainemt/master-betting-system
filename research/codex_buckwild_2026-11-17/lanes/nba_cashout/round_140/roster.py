#!/usr/bin/env python3
import base64,gzip,hashlib,json,re
from pathlib import Path
R=Path(__file__).resolve().parent
source=R.parent/'round_138/listing_receipts.json.gz'
out=R/'roster.json'
if out.exists(): raise SystemExit('roster exists')
d=json.load(gzip.open(source,'rt')); found={}; conflicts=set(); invalid=0
for receipt in d['receipts']:
    if receipt.get('http_status')!=200 or 'body_base64' not in receipt: continue
    raw=base64.b64decode(receipt['body_base64'])
    if hashlib.sha256(raw).hexdigest()!=receipt.get('sha256'): raise SystemExit('receipt hash mismatch')
    body=json.loads(raw)
    for m in body.get('markets',[]):
        t=m.get('ticker'); legs=m.get('mve_selected_legs')
        if not isinstance(t,str) or not t.startswith('KXMVE') or m.get('status') not in ('active','open') or not isinstance(legs,list) or not 2<=len(legs)<=8: continue
        parsed=[]
        for x in legs:
            if not isinstance(x,dict): break
            lt=x.get('market_ticker'); side=x.get('side')
            if not isinstance(lt,str) or not re.fullmatch(r'KXNBA[A-Z0-9]+-26DEC01[A-Z]{6}-[A-Z0-9]+',lt) or side not in ('yes','no'): break
            game=lt.split('-')[1]
            parsed.append({'ticker':lt,'side':side,'game':game})
        if len(parsed)!=len(legs) or len({p['ticker'] for p in parsed})!=len(parsed) or len({p['game'] for p in parsed})<2: continue
        parsed.sort(key=lambda p:(p['ticker'],p['side']))
        candidate={'ticker':t,'legs':parsed}
        if t in found and found[t]!=candidate: conflicts.add(t)
        else: found[t]=candidate
roster=[found[t] for t in sorted(found) if t not in conflicts][:30]
manifest={'source':'../round_138/listing_receipts.json.gz','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'prereg_commit':'efbc67567','valid_candidates':len(found)-len(conflicts),'conflicts':sorted(conflicts),'roster':roster,'source_summary':d.get('summary'),'note':'listing is exposed capped convenience sample; no books read'}
with out.open('x') as f: json.dump(manifest,f,indent=2,sort_keys=True); f.write('\n')
print(json.dumps({'eligible':manifest['valid_candidates'],'selected':len(roster),'conflicts':len(conflicts),'source_sha256':manifest['source_sha256']}))
