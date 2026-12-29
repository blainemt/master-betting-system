"""Exp 228: extract near-tip (<=3h) last snapshots from kalshi_ladder_snapshot (read-only) for start_utc < 2026-12-03T00:00Z."""
import sqlite3, json, datetime, os
H=os.path.dirname(os.path.abspath(__file__))
c=sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro',uri=True,timeout=10)
T=lambda s: datetime.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
last={}; n=0
q="select ticker,league,series,kalshi_event,event_id,start_utc,yes_bid,yes_ask,no_bid,no_ask,fetched_at from kalshi_ladder_snapshot where start_utc < '2026-12-03T00:00' and start_utc >= '2026-10-21'"
for tk,lg,se,ke,ev,st,yb,ya,nb,na,fa in c.execute(q):
    n+=1
    if not st or not fa: continue
    lead=(T(st)-T(fa))/3600
    if lead<=0 or lead>3: continue
    if tk not in last or fa>last[tk]['fetched_at']:
        last[tk]=dict(ticker=tk,league=lg,series=se,kalshi_event=ke,event_id=ev,start_utc=st,yes_bid=yb,yes_ask=ya,no_bid=nb,no_ask=na,fetched_at=fa,lead_h=lead)
json.dump(dict(rows_scanned=n,legs=list(last.values())),open(os.path.join(H,'exp228_data','neartip_snapshots.json'),'w'))
print(n,len(last))
