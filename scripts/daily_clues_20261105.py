"""Read-only clue eligibility, caching identical event queries for this run."""
import os,sys,json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
os.environ['SCHEDULER']='0'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from models.lab import snapshots as s
original=s.rows
cache={}
def event_rows(c,table,r):
    key=(table,r['league'],str(r['event_id']),r['start_utc'])
    if key not in cache:cache[key]=original(c,table,r)
    return cache[key]
s.rows=event_rows
result=[]
for x in s.candidates():
    samples=x.pop('samples');dates=sorted({datetime.fromisoformat(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat() for r in samples})
    x.update(dates=dates,n_dates=len(dates),refit_eligible=x['n']>=s.MIN_N and len(dates)>=8)
    result.append(x)
doc=dict(status=s.status(),candidates=result,eligible=[x for x in result if x['refit_eligible']],automatic_promotion=False)
(ROOT/'data/iteration/signal_clues_2026-11-05.json').write_text(json.dumps(doc,indent=1)+'\n')
print(json.dumps(dict(status=doc['status'],eligible=doc['eligible'],groups=len(result),max_dates=max((x['n_dates'] for x in result),default=0)),indent=1))
