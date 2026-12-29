#!/usr/bin/env python3
"""Offline receipt and selector check; never requests or reads outcomes."""
import base64, datetime as dt, gzip, hashlib, importlib.util, json, sys
from pathlib import Path
sys.dont_write_bytecode=True
h=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('capture',h/'capture.py');c=importlib.util.module_from_spec(sp);sp.loader.exec_module(c)
sha=lambda b:hashlib.sha256(b).hexdigest()
r=json.load(gzip.open(h/'receipt.json.gz','rt')); saved=json.loads((h/'cohort.json').read_text());claim=json.loads((h/'claim.json').read_text())
assert sha((h/'receipt.json.gz').read_bytes())==saved['receipt_sha256']
assert sha((h/'PREREG.md').read_bytes())==r['prereg_sha256']==claim['prereg_sha256']
assert sha((h/'capture.py').read_bytes())==r['capture_sha256']==claim['capture_sha256']
assert sha((c.ROOT/'round_790'/'capture.py').read_bytes())==r['r790_sha256']
assert sha((c.ROOT/'round_223'/'selector.py').read_bytes())==r['selector_sha256']
for z in r['reads']:
 raw=base64.b64decode(z['body_b64'],validate=True); assert sha(raw)==z['sha256'] and len(raw)==z['bytes'] and z['status']==200
assert len(r['reads'])==5
schedule=[c.s.body(z)['events'] for z in r['reads'][:3]]
spreads=c.s.body(r['reads'][3])['events']; games=c.s.body(r['reads'][4])['events']
assert not c.s.body(r['reads'][3]).get('cursor') and not c.s.body(r['reads'][4]).get('cursor')
cutoff=dt.datetime.fromisoformat(r['reads'][-1]['end']); counts={}
for day,sch in zip(c.DATES,schedule):
 c.r.DATE=day; rows,ct=c.r.select(sch,spreads,games,cutoff)
 assert rows==[] and saved['cohorts'][str(day)]['games']==[]
 assert all(saved['cohorts'][str(day)]['counts'][k]==v for k,v in ct.items())
 counts[str(day)]=ct
out={'response_hashes_verified':len(r['reads']),'capture_prereg_and_import_hashes_verified':True,'selector_zero_game_counts_recomputed':counts,'limitations':'Same selector code, response source, date mapping and schedule cannot independently prove exchange time, identity, completeness or executability.'}
with (h/'verification.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(out,sort_keys=True))
