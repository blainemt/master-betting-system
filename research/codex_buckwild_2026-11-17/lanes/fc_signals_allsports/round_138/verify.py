#!/usr/bin/env python3
"""Verify receipt arithmetic and pre-registered capture files; no outcome access."""
import hashlib,json,datetime as dt
from pathlib import Path
P=Path(__file__).resolve().parent
j=json.loads((P/'capture_summary.json').read_text()); c=j['counts'];r=j['receipts']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
checks={
 'prereg_hash':j['prereg_sha256']==sha(P/'PREREG.md'),
 'code_hash':j['code_sha256']==sha(P/'capture.py'),
 'selector_hash':j['selector_sha256']==sha(P.parents[2]/'round_223'/'selector.py'),
 'three_successful_reads':len(r)==3 and all(x.get('http_status')==200 and len(x.get('sha256',''))==64 for x in r),
 'empty_candidate_list':j['selected']==[] and c.get('priced_candidates')==0,
 'exclusions_partition_shared_events':sum(v for k,v in c.items() if k.startswith('excluded_'))==c.get('shared_events'),
 'no_orderbook_requests':all('/orderbook' not in x['url'] for x in r),
 'timing_order':dt.datetime.fromisoformat(j['start_utc'])<=dt.datetime.fromisoformat(r[0]['start_utc'])<=dt.datetime.fromisoformat(r[-1]['end_utc'])<=dt.datetime.fromisoformat(j['end_utc']),
}
result={'checks':checks,'all_pass':all(checks.values()),'limitation':'Only hashes, not the full source responses, were retained. This checks internal arithmetic and provenance fields, not event identity, source completeness, independent reproduction of the selection, or execution.'}
with (P/'verification.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(result))
