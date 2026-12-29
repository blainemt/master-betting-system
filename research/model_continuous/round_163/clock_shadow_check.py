#!/usr/bin/env python3
"""Read shadow observation metadata only; no grades, settlements, or tickets."""
import collections, hashlib, json, math, sqlite3
from pathlib import Path
p=Path('data/live_snipe/shadow/wave16.sqlite3')
h=hashlib.sha256()
with p.open('rb') as f:
 for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
c=sqlite3.connect(f'file:{p}?mode=ro',uri=True)
counts=collections.Counter(); nights=set(); sources=collections.Counter()
for night, payload in c.execute('SELECT night,payload FROM shadow_runs'):
 counts['runs']+=1; nights.add(night); doc=json.loads(payload)
 for r in doc.get('observations',[]):
  counts['observations']+=1
  ts=r.get('source_timestamps') or {}
  present=lambda key:isinstance(ts.get(key),(int,float)) and not isinstance(ts.get(key),bool) and math.isfinite(ts[key])
  for key in ('scan_ts','quote_ts','model_ts'):
   counts[key+'_finite']+=present(key)
  for key in ('ask','period','clock','cur','pregame_pmf'):
   counts[key+'_present']+=r.get(key) is not None
  counts['all_timestamps_and_ask']+=all(present(k) for k in ('scan_ts','quote_ts','model_ts')) and r.get('ask') is not None
  sources[str(r.get('kind'))]+=1
c.close()
out={'source':str(p),'sha256':h.hexdigest(),'counts':dict(counts),'nights':sorted(nights),'kinds':dict(sources),'scope':'Stored observations in wave16 shadow runs; rows may repeat source scans. Metadata only; no grades or final results. Snapshot and quote timestamps must be established independently. Missing fields in this derived archive do not rule out other sources.'}
Path('research/model_continuous/round_163/clock_shadow_check.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
