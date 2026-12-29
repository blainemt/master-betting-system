"""Stream research/forward_tracker/log.jsonl (read-only), keep legs whose tip is on Dec 9 2026 PT.
Per leg keep first and last pre-tip snapshot. Writes dec09_legs.json. Low memory."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
LOG='/workspace/master-betting/research/forward_tracker/log.jsonl'
lo=datetime(2026,12,9,0,0,tzinfo=PT); hi=datetime(2026,12,10,0,0,tzinfo=PT)
legs={}; nread=0
with open(LOG) as fh:
    for ln in fh:
        nread+=1
        if '"tip":"2026-12-09' not in ln and '"tip":"2026-12-10T0' not in ln: continue
        try: r=json.loads(ln)
        except ValueError: continue
        try:
            tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        except Exception: continue
        if not (lo<=tip<hi): continue
        if la>=tip: continue   # pre-tip only
        k=r['leg']; d=legs.get(k)
        if d is None: legs[k]={'first':r,'last':r,'n_snaps':1}
        else:
            d['n_snaps']+=1
            if r['logged_at']<d['first']['logged_at']: d['first']=r
            if r['logged_at']>=d['last']['logged_at']: d['last']=r
json.dump({'rows_read':nread,'n_legs':len(legs),'legs':legs},open('dec09_legs.json','w'))
print(nread,len(legs))
