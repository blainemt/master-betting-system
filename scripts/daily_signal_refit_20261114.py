"""Earlier-Pacific-slate snapshot clue refits; exploratory and never auto-live."""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ['SCHEDULER']='0'
from models.lab import snapshots as s


def main():
    original=s.rows
    cache={}
    def rows(c,table,r):
        key=(table,r['league'],str(r['event_id']),r['start_utc'])
        if key not in cache:cache[key]=original(c,table,r)
        return cache[key]
    s.rows=rows
    candidates=[]; inventory=[]
    for candidate in s.candidates():
        for row in candidate['samples']:
            row['start_utc']=datetime.fromisoformat(row['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).isoformat()
        dates={r['start_utc'][:10] for r in candidate['samples']}
        eligible=candidate['n']>=s.MIN_N and len(dates)>=8
        inventory.append(dict((k,v) for k,v in candidate.items() if k!='samples') | dict(dates=sorted(dates),n_dates=len(dates),refit_eligible=eligible))
        if eligible:candidates.append(candidate)
    (ROOT/'data/iteration/signal_clues_2026-11-14.json').write_text(json.dumps(dict(status=s.status(),candidates=inventory,eligible=[r for r in inventory if r['refit_eligible']],automatic_promotion=False),indent=2)+'\n')
    s.candidates=lambda:candidates
    results,pending=s.evaluate()
    # Diagnostic family only. Shipping still requires the full lab family,
    # independent later confirmation, real lines and incumbent superiority.
    ordered=sorted(range(len(results)),key=lambda i:results[i]['p_value'])
    threshold=0
    for rank,i in enumerate(ordered,1):
        if results[i]['p_value']<=.1*rank/len(results):threshold=rank
    for rank,i in enumerate(ordered,1):
        r=results[i]
        r['diagnostic_bh_survivor']=rank<=threshold
        a,b=r['confirmation']['before'],r['confirmation']['after']
        r['all_confirmation_metrics_better']=all(b[k]<a[k] for k in ('mae','rmse','logloss','brier','ece'))
        r['deployed']=False
    doc=dict(date='2026-11-14',eligible=len(candidates),evaluated=len(results),results=results,pending=pending,
             promoted=False,method='Expanding prior-Pacific-slate-only residual fits using captured real strikes; final date fold held out. Diagnostic Gaussian calibration, not executable value/ROI.',
             decision='No runtime promotion; diagnostic BH is not the complete global research family. Require later independent confirmation and current-incumbent/executable-price gates.')
    (ROOT/'data/iteration/signal_refits_2026-11-14.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(doc,indent=2))


if __name__=='__main__':main()
