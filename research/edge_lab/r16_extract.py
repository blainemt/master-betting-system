"""R16 step 1 (read-only): last pregame Kalshi prop quotes + book over/under pairs at same fetch. Zero network."""
import sqlite3, json, re, unicodedata, collections
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"[.'`]", '', s); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return re.sub(r'[^a-z ]', ' ', s).split() and ' '.join(re.sub(r'[^a-z ]', ' ', s).split())
c = sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro', uri=True)
K = {}
for t, lg, eid, start, mk, pn, line, th, yb, ya, fa in c.execute(
        "select ticker,league,event_id,start_utc,market,player_norm,line,threshold,yes_bid,yes_ask,fetched_at from kalshi_ladder_snapshot "
        "where league in ('nba','nhl') and market like 'PROP:%'"):
    if not start or fa >= start.replace('Z', '+00:00') and fa >= start or yb is None or ya is None or line is None or th is None: continue
    if abs(line - (th - .5)) > 1e-9: continue
    d = K.get(t)
    if d is None or fa > d[8]: K[t] = [lg, eid, start, mk, norm(pn), line, yb, ya, fa]
print('kalshi tickers', len(K), flush=True)
keys = {(v[1], v[3], v[4], v[5]) for v in K.values()}
B = collections.defaultdict(dict)  # key -> {(book, fa): {sel: price}}
for src, eid, mk, pl, sel, line, pr, fa in c.execute(
        "select source,event_id,market,player,selection,line,price,fetched_at from line_snapshot where league in ('nba','nhl') "
        "and market like 'PROP:%' and source in ('Pinnacle','FanDuel','Bovada')"):
    k = (eid, mk, norm(pl), line)
    if k not in keys or sel not in ('over', 'under') or pr is None: continue
    B[k].setdefault(src + '|' + fa, {})[sel] = pr
out = {'K': K, 'B': {'\t'.join(map(str, k)): v for k, v in B.items()}}
json.dump(out, open('/tmp/r16_data.json', 'w'))
print('book keys matched', len(B), 'of', len(keys))
