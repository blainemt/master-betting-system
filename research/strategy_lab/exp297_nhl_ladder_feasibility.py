"""Exp 297: V-334b / V-337a feasibility. Descriptive only, 0 cells. PAPER; snapshots.db mode=ro.
Counts distinct Kalshi rungs per ladder (series x kalshi_event x player_norm) for KXNHLPTS and KXNHLSPREAD, Nov 22 2026 on.
'quoted' = rung had a two-sided quote (0<yes_bid<yes_ask<1) in at least one snapshot. Distinct-ever lines, so this OVERSTATES
simultaneous rungs. A leave-one-out ladder fit needs >= 4 quoted rungs (hold one out, fit 2 params on >= 3)."""
import sqlite3, collections, json, sys
c=sqlite3.connect('file:data/snapshots.db?mode=ro',uri=True)
q="""select series, kalshi_event, player_norm, count(distinct line),
count(distinct case when yes_bid>0 and yes_ask<1 and yes_ask>yes_bid then line end)
from kalshi_ladder_snapshot where league='nhl' and series in ('KXNHLPTS','KXNHLSPREAD') and fetched_at>='2026-11-22'
group by series, kalshi_event, player_norm"""
d=collections.defaultdict(list)
for s,e,p,n,n2 in c.execute(q): d[s].append((n,n2))
out={}
for s,v in d.items():
    out[s]={'ladders':len(v),'lines_hist':dict(sorted(collections.Counter(a for a,b in v).items())),
            **{f'quoted_ge{k}':sum(1 for a,b in v if b>=k) for k in (2,3,4,5)}}
json.dump(out,open('research/strategy_lab/exp297_results.json','w'),indent=1)
print(json.dumps(out,indent=1))
