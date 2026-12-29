"""Hunt B step 1: last pregame Kalshi quote per ladder ticker (read-only single scan of kalshi_ladder_snapshot)."""
import sqlite3, json
c = sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro', uri=True)
last = {}; first = {}
cur = c.execute("select ticker,league,event_id,start_utc,series,market,player_norm,line,yes_bid,yes_ask,no_bid,no_ask,yes_ask_size,no_ask_size,fetched_at,raw_json is not null from kalshi_ladder_snapshot")
n = 0
for r in cur:
    n += 1
    t, lg, eid, start, ser, mk, pn, line, yb, ya, nb, na, yas, nas, fa, _ = r
    if not start or fa >= start: continue
    if t not in last or fa > last[t][14]: last[t] = r[:15]
    if n % 500000 == 0: print(n, len(last), flush=True)
json.dump(list(last.values()), open('/tmp/hunt_b_last.json', 'w'))
print('rows', n, 'tickers', len(last))
