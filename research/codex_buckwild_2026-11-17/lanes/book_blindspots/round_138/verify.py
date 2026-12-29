#!/usr/bin/env python3
"""Verify v1 raw response integrity and target availability; never read v2 raw."""
import base64, datetime as dt, gzip, hashlib, json
from pathlib import Path
P=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
r=json.load(gzip.open(P/'receipt.json.gz','rt')); result=json.load(open(P/'capture.json'))
checks={'protocol_hash':r['protocol_sha256']==sha((P/'PREREG.md').read_bytes()),'code_hash':r['code_sha256']==sha((P/'capture.py').read_bytes()),'receipt_hash':result['receipt_sha256']==sha((P/'receipt.json.gz').read_bytes())}
counts={};schedule=None
for read in r['reads']:
 raw=base64.b64decode(read['body_b64'],validate=True)
 if sha(raw)!=read['sha256'] or read['status']!=200:raise ValueError('receipt integrity')
 body=json.loads(raw)
 if 'series_ticker=' not in read['url']:
  schedule=body['events'];continue
 series=read['url'].split('series_ticker=')[1].split('&')[0]
 counts[series]={'all_open_events':len(body['events']),'target_prefix_count':sum(e.get('event_ticker','').startswith(series+'-26DEC02') for e in body['events']),'cursor':body.get('cursor') or '', 'start_utc':read['start'],'end_utc':read['end']}
checks['all_schedule_pregame']=all(e.get('status',{}).get('type',{}).get('state')=='pre' for e in schedule)
checks['target_spread_total_absent']=all(counts[s]['target_prefix_count']==0 and not counts[s]['cursor'] for s in ('KXNCAAMBSPREAD','KXNCAAMBTOTAL'))
checks['zero_pairs_consistent']=len(result['pairs'])==0 and result['counts']['pairs']==0
checks['all']=all(checks.values())
o={'checks':checks,'schedule_events':len(schedule),'series':counts,'note':'Independently checks response hashes, no cursor, event-prefix counts and pregame status; same source, not independent verification of the schedule or quote history.'}
with (P/'verification.json').open('x') as f:json.dump(o,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(o))
