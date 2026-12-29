#!/usr/bin/env python3
"""Inspect same-event Kalshi player-quote availability; never read outcomes."""
import csv, gzip, hashlib, json, sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

root=Path(__file__).resolve().parents[3]
source=root/'research/model_continuous/live_clock_pmf_fill_2026-11-29/live_clock_pmf_rows.csv.gz'
out=Path(__file__).with_name('price_source_check.json')
def time(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
windows={}
with gzip.open(source,'rt',newline='') as f:
    for r in csv.DictReader(f):
        w,e=time(r['wallclock']),time(r['game_end_wallclock'])
        if w and e and w<e:
            gid=r['gid']; prev=windows.get(gid)
            windows[gid]=(min(w,prev[0]) if prev else w,max(e,prev[1]) if prev else e)
db=sqlite3.connect(f'file:{root}/data/master.db?mode=ro',uri=True)
db.execute('pragma query_only=on')
counts=Counter(); games=Counter(); asks=Counter()
for gid,(start,end) in sorted(windows.items()):
    seen=set()
    for market,ask,at in db.execute("select market,ask,fetched_at from quotes where event_id=? and book='Kalshi' and pregame=0",(gid,)):
        t=time(at)
        if t and start<=t<end:
            counts[market]+=1; seen.add(market)
            if ask is not None: asks[market]+=1
    games.update(seen)
result={'source':str(source.relative_to(root)), 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(), 'eligible_game_windows':len(windows), 'price_source':'data/master.db quotes, query_only and mode=ro', 'filter':'same event, Kalshi, pregame=0, fetched_at between first saved player snapshot and game end; broad source availability only, not an exact-side synchronization test', 'rows_by_market':dict(sorted(counts.items())), 'games_by_market':dict(sorted(games.items())), 'rows_with_ask_by_market':dict(sorted(asks.items())), 'caveat':'Market labels alone do not authenticate exact ticker, YES side, quote validity, contemporaneous player state, or fills. No outcome fields read.'}
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
