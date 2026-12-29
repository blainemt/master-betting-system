#!/usr/bin/env python3
"""Replay the excluded pilot receipt without opening outcomes."""
import base64,datetime as dt,gzip,hashlib,importlib.util,json
from pathlib import Path
from urllib.parse import urlparse,parse_qs
h=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('cap',h/'capture.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
day='2026-12-01';data=json.loads((h/f'cohort_pilot_{day}.json').read_text());rp=h/f'receipt_pilot_{day}.json.gz'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(rp.read_bytes())==data['receipt_sha256']
r=json.loads(gzip.decompress(rp.read_bytes()))
for path,key in ((h/'PREREG.md','protocol_sha256'),(h/'capture.py','code_sha256'),(h.parent/'round_223'/'selector.py','selector_sha256')):assert sha(path.read_bytes())==r[key]
for z in r['reads']:
 assert z['status']==200
 assert sha(base64.b64decode(z['body_b64'],validate=True))==z['sha256']
 assert dt.datetime.fromisoformat(z['start'])<=dt.datetime.fromisoformat(z['end'])
inv={k:[] for k in c.SERIES};schedule=c.s.body(r['reads'][0])['events']
for z in r['reads'][1:]:inv[parse_qs(urlparse(z['url']).query)['series_ticker'][0]].extend(c.s.body(z)['events'])
out,cnt=c.select(schedule,inv[c.SERIES[0]],inv[c.SERIES[1]],dt.datetime.fromisoformat(r['reads'][-1]['end']),dt.date.fromisoformat(day))
assert out==data['selected'] and cnt==data['counts'] and data['pilot_excluded']
for x in out:
 assert x['neutral_site'] and x['p1_yes']<x['p0_yes']
 assert abs(x['ask_no']-(1-x['half']['bid']))<1e-12
 assert (dt.datetime.fromisoformat(x['start'])-dt.datetime.fromisoformat(r['reads'][-1]['end'])).total_seconds()>=5700
print(json.dumps({'verification':'PASS','reads':len(r['reads']),'start_utc':r['reads'][0]['start'],'end_utc':r['reads'][-1]['end'],'selected_games':len(out),'note':'same selector used; identity, exhaustiveness, rule semantics, freshness and depth not independently authenticated'}))
