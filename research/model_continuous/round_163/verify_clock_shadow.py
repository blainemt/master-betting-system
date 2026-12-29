#!/usr/bin/env python3
"""Independent SQLite JSON aggregate of saved observation field availability."""
import json, sqlite3
from pathlib import Path
p='data/live_snipe/shadow/wave16.sqlite3'; c=sqlite3.connect('file:'+p+'?mode=ro',uri=True)
q='''SELECT count(*),
 sum(json_extract(j.value,'$.source_timestamps.scan_ts') IS NOT NULL),
 sum(json_extract(j.value,'$.source_timestamps.quote_ts') IS NOT NULL),
 sum(json_extract(j.value,'$.source_timestamps.model_ts') IS NOT NULL),
 sum(json_extract(j.value,'$.ask') IS NOT NULL),
 sum(json_extract(j.value,'$.period') IS NOT NULL),
 sum(json_extract(j.value,'$.clock') IS NOT NULL),
 sum(json_extract(j.value,'$.cur') IS NOT NULL),
 sum(json_extract(j.value,'$.pregame_pmf') IS NOT NULL)
 FROM shadow_runs s, json_each(s.payload,'$.observations') j'''
v=c.execute(q).fetchone(); runs=c.execute('SELECT count(*) FROM shadow_runs').fetchone()[0]; nights=[x[0] for x in c.execute('SELECT DISTINCT night FROM shadow_runs ORDER BY night')]; c.close()
keys=('observations','scan_ts_finite','quote_ts_finite','model_ts_finite','ask_present','period_present','clock_present','cur_present','pregame_pmf_present')
x=json.loads(Path('research/model_continuous/round_163/clock_shadow_check.json').read_text())
for k,num in zip(keys,v): assert x['counts'][k]==num,(k,num,x['counts'][k])
assert runs==x['counts']['runs'] and nights==x['nights']
out={'method':'SQLite JSON aggregate over observations, independently checking non-null field counts, runs and nights; equality to finite-value Python counts verified','runs':runs,'nights':nights,'counts':dict(zip(keys,v)),'matched':True}
Path('research/model_continuous/round_163/clock_shadow_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
