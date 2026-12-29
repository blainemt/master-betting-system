"""R15 step 1: one read-only scan of kalshi_ladder_snapshot -> per ticker first/ref/last pregame quotes."""
import sqlite3, json
from datetime import datetime, timedelta
def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
c = sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro', uri=True)
D = {}; n = 0
for t, lg, eid, start, mk, pn, line, yb, ya, fa in c.execute(
        "select ticker,league,event_id,start_utc,market,player_norm,line,yes_bid,yes_ask,fetched_at from kalshi_ladder_snapshot"):
    n += 1
    if not start or fa >= start or lg not in ('nba', 'nhl') or mk == 'COMBO' or yb is None or ya is None: continue
    st, f = ts(start), ts(fa); h = (st - f).total_seconds() / 3600
    d = D.get(t)
    if d is None: d = D[t] = {'meta': [lg, eid, start, mk, pn, line], 'first': None, 'last': None, 'ref': None}
    q = [fa, yb, ya, h]
    if d['first'] is None or fa < d['first'][0]: d['first'] = q
    if d['last'] is None or fa > d['last'][0]: d['last'] = q
    if 2 <= h <= 6 and (d['ref'] is None or abs(h - 3) < abs(d['ref'][3] - 3)): d['ref'] = q
    if n % 2000000 == 0: print(n, len(D), flush=True)
json.dump(D, open('/tmp/r15_quotes.json', 'w'))
print('rows', n, 'tickers', len(D))
