#!/usr/bin/env python3
"""Validate frozen receipt and replay selection, without accessing outcomes."""
import base64,datetime as dt,gzip,hashlib,importlib.util,json,math
from pathlib import Path
from urllib.parse import urlparse,parse_qs
h=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('cap',h/'capture.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
day='2026-12-01';d=json.loads((h/f'cohort_pilot_{day}.json').read_text());rp=h/f'receipt_pilot_{day}.json.gz'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(rp.read_bytes())==d['receipt_sha256']
r=json.loads(gzip.decompress(rp.read_bytes()))
for path,key in ((h/'PREREG.md','protocol_sha256'),(h/'capture.py','code_sha256'),(h.parent/'round_223'/'selector.py','selector_sha256')):assert sha(path.read_bytes())==r[key]
for z in r['reads']:
 assert z['status']==200 and sha(base64.b64decode(z['body_b64'],validate=True))==z['sha256']
 assert dt.datetime.fromisoformat(z['start'])<=dt.datetime.fromisoformat(z['end'])
inv={k:[] for k in c.SERIES};schedule=c.s.body(r['reads'][0])['events']
for z in r['reads'][1:]:inv[parse_qs(urlparse(z['url']).query)['series_ticker'][0]].extend(c.s.body(z)['events'])
out,cnt=c.select(schedule,inv[c.SERIES[0]],inv[c.SERIES[1]],dt.datetime.fromisoformat(r['reads'][-1]['end']),dt.date.fromisoformat(day))
assert out==d['selected'] and cnt==d['counts'] and d['pilot_excluded']
ids=set()
for x in out:
 assert x['schedule_id'] not in ids;ids.add(x['schedule_id'])
 event=next(e for e in schedule if str(e['id'])==x['schedule_id']);comp=event['competitions'][0]
 assert comp['neutralSite'] is False
 homes=[z for z in comp['competitors'] if z.get('homeAway')=='home'];assert len(homes)==1
 aliases={c.s.norm(homes[0]['team'].get(k,'')) for k in ('displayName','shortDisplayName','location','name')}
 assert x['team_key'] in aliases
 m=(x['half']['bid']+x['half']['ask'])/2
 assert abs(x['p1_yes']-(1/(1+math.exp(-(math.log(m/(1-m))+.12)))))<1e-12
 assert abs(x['ask_no']-(1-x['half']['bid']))<1e-12
 assert (dt.datetime.fromisoformat(x['start'])-dt.datetime.fromisoformat(r['reads'][-1]['end'])).total_seconds()>=5700
print(json.dumps({'verification':'PASS','reads':len(r['reads']),'start_utc':r['reads'][0]['start'],'end_utc':r['reads'][-1]['end'],'selected_games':len(out),'note':'same selector used for replay; identity exhaustiveness, native rules, depth, freshness and execution not independently authenticated'}))
