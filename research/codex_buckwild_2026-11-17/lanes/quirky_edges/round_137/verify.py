#!/usr/bin/env python3
"""Independently check the empty target-date cohort without viewing other prices or outcomes."""
import base64, datetime as dt, gzip, hashlib, json
from pathlib import Path
from zoneinfo import ZoneInfo
h=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
c=json.loads((h/'dec10.cohort.json').read_text()); raw=(h/'dec10.receipt.json.gz').read_bytes(); r=json.loads(gzip.decompress(raw))
assert sha(raw)==c['receipt_sha256']
for name,key in [('PREREG.md','prereg_sha256'),('PREREG_v2.md','amendment_sha256'),('PREREG_v3.md','amendment3_sha256'),('capture.py','code_sha256')]:assert sha((h/name).read_bytes())==r[key]
assert len(r['reads'])>=2 and all(x['status']==200 for x in r['reads'])
pages=[]
for x in r['reads']:
 b=base64.b64decode(x['body_b64'],validate=True);assert sha(b)==x['sha256'];pages.append(json.loads(b))
assert all(not d.get('cursor') for d in pages[1:-1]) or len(pages)==2 # if multipage, full chain needs separate audit
assert not pages[-1].get('cursor')
assert all('series_ticker=KXNCAAMBTOTAL' in x['url'] for x in r['reads'][1:])
target=[e.get('event_ticker','') for d in pages[1:] for e in d['events'] if e.get('event_ticker','').startswith('KXNCAAMBTOTAL-26DEC10')]
assert not target and not c['selected'] and not c['errors']
et=ZoneInfo('America/New_York');date=dt.date(2026,12,10)
n=sum(e.get('status',{}).get('type',{}).get('state')=='pre' and dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(et).date()==date for e in pages[0]['events'])
assert n==c['counts']['schedule_pregame']
out={'receipt_sha256':sha(raw),'hashes_match':True,'read_count':len(pages),'market_event_count':sum(len(d['events']) for d in pages[1:]),'target_market_event_count':len(target),'schedule_pregame_count':n,'target_selected_count':len(c['selected']),'no_errors':True,'scope':'ticker prefixes and schedule status only; not a price, settlement, or source completeness audit'}
(h/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,sort_keys=True))
