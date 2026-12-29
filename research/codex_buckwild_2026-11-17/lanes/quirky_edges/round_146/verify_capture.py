#!/usr/bin/env python3
"""Verify pregame custody and quote arithmetic only; never request or read results."""
import base64, datetime as dt, gzip, hashlib, json
from pathlib import Path
import capture
H=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
cohort=json.loads((H/'2026-12-01.cohort.json').read_text())
raw=(H/'2026-12-01.receipt.json.gz').read_bytes();receipt=json.loads(gzip.decompress(raw));reads=receipt['reads']
checks={'receipt':sha(raw)==cohort['receipt_sha256'],'prereg':sha((H/'PREREG.md').read_bytes())==receipt['prereg_sha256'],'code':sha((H/'capture.py').read_bytes())==receipt['code_sha256'],'helpers':sha((H/'capture_helpers.py').read_bytes())==receipt['helper_sha256'],'response_hashes':all(sha(base64.b64decode(x['body_b64']))==x['sha256'] for x in reads)}
schedule=capture.r.body(reads[0])['events'];events=[]
for read in reads[1:]:events.extend(capture.r.body(read)['events'])
selected,counts=capture.select(schedule,events,dt.date(2026,12,1),dt.datetime.fromisoformat(reads[-1]['end']))
checks['same_selection']=selected==cohort['selected'] and counts==cohort['counts']
results={}
for key in ('plus_015','minus_015'):
    for stress in (0,.01):
        margins=[]
        for row in selected:
            p=row['forecasts'][key]; sides=[]
            for prob,side in ((p,'home'),(1-p,'away')):
                ask=row[side]['yes_ask']+stress
                if ask<1:sides.append(prob-ask-.07*ask*(1-ask))
            if sides:margins.append(max(sides))
        results[f'{key}_{stress:.2f}']={'positive_scenarios':sum(x>0 for x in margins),'n':len(margins),'min_margin':min(margins) if margins else None,'max_margin':max(margins) if margins else None}
sizes=[row[side]['yes_ask_size'] for row in selected for side in ('home','away')]
summary={'checks':checks,'results':results,'positive_size_fields':sum(float(x)>0 for x in sizes if x is not None),'n_size_fields':len(sizes),'started_at_utc':reads[0]['start'],'ended_at_utc':reads[-1]['end'],'selected_games':len(selected),'status':'pass' if all(checks.values()) else 'FAIL'}
(H/'verification.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print(json.dumps(summary,sort_keys=True))
