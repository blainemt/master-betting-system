#!/usr/bin/env python3
"""Replay saved pregame response through the committed selector; no network or settlement."""
import base64, datetime as dt, gzip, json
from pathlib import Path
import capture
H=Path(__file__).resolve().parent
receipt=json.loads(gzip.decompress((H/'receipt.json.gz').read_bytes()))
cohort=json.loads((H/'cohort.json').read_text())
reads=receipt['reads']
responses=[json.loads(base64.b64decode(r['body_b64'])) for r in reads]
schedule=responses[0]['events']
groups={name:[] for name in capture.SERIES}
for req,body in zip(reads[1:],responses[1:]):
    for series in capture.SERIES:
        if 'series_ticker='+series in req['url']:
            groups[series].extend(body['events'])
            break
    else:
        raise ValueError('unidentified response')
cutoff=dt.datetime.fromisoformat(reads[-1]['end'])
selected,counts=capture.select(schedule,groups[capture.SERIES[0]],groups[capture.SERIES[1]],cutoff)
assert selected == cohort['selected'] and counts == cohort['counts']
print(json.dumps({'same_selected':True,'same_counts':True,'selected_games':len(selected),'limitations':'Uses same selector and source, not independent mapping, selection implementation, book semantics, venue settlement, or execution.'}))
