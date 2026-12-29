#!/usr/bin/env python3
"""READ-ONLY: coverage of near-tip NBA game lines (ML/SPREAD/TOTAL) in the recorder's snapshots.db.
Opens snapshots.db with mode=ro&immutable=1 (WAL ignored => data up to last checkpoint). Writes nothing."""
import sqlite3, statistics, json, sys
from datetime import datetime, timezone
DB = "data/snapshots.db"
c = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
P = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc) if "+" in s or s.endswith("Z") else datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
ev = {}
for eid, st, fa in c.execute("select event_id,start_utc,fetched_at from event_snapshot where league='nba' order by fetched_at"):
    ev[eid] = P(st)   # latest tip wins
now = datetime.now(timezone.utc)
past = {e: t for e, t in ev.items() if t < now}
print(f"NBA events in event_snapshot: {len(ev)}; tip already passed: {len(past)}", file=sys.stderr)
res = {}
for i, (eid, tip) in enumerate(sorted(past.items(), key=lambda x: x[1])):
    tip_s = tip.strftime("%Y-%m-%dT%H:%M:%S")
    for src, mk, mx in c.execute(
        "select source,market,max(fetched_at) from line_snapshot where league='nba' and event_id=? "
        "and player='' and substr(fetched_at,1,19)<=? group by 1,2", (eid, tip_s)):
        res.setdefault((src, mk), {})[eid] = (tip - P(mx)).total_seconds() / 60
N = len(past)
out = []
for (src, mk), d in sorted(res.items()):
    v = sorted(d.values())
    out.append(dict(source=src, market=mk, events=len(v), of=N, median_min_before_tip=round(statistics.median(v), 1),
                    p25=round(v[len(v)//4], 1), p75=round(v[3*len(v)//4], 1),
                    within15=sum(x <= 15 for x in v), within30=sum(x <= 30 for x in v), within60=sum(x <= 60 for x in v)))
# all 3 markets within 30 / 60 per source
for src in sorted({s for s, _ in res}):
    ms = [res.get((src, m), {}) for m in ("ML", "SPREAD", "TOTAL")]
    common = set(ms[0]) & set(ms[1]) & set(ms[2]) if all(ms) else set()
    out.append(dict(source=src, market="ALL3", events=len(common), of=N,
                    within30=sum(max(m[e] for m in ms) <= 30 for e in common),
                    within60=sum(max(m[e] for m in ms) <= 60 for e in common)))
for r in out: print(json.dumps(r))
