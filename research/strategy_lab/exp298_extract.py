#!/usr/bin/env python3
"""Exp 298 extraction (data only, no analysis): ro scan of data/snapshots.db kalshi_ladder_snapshot (raw_json never selected) for placed-leg tickers, + forward_tracker/log.jsonl rows for the same legs. -> exp298_data/quotes_snap.json, quotes_trk.json (not committed)."""
import os, sys, json, sqlite3, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp298_lib as Lb
U = Lb.placed_universe(); need = {u['leg'] for u in U}; print('legs', len(U), 'unique leg tickers', len(need), flush=True)
c = sqlite3.connect('file:' + os.path.join(Lb.ROOT, 'data', 'snapshots.db') + '?mode=ro', uri=True)
ser = {r[0] for r in c.execute("select distinct series from kalshi_ladder_snapshot where id > 6000000")}
need_s = {t for t in need if t.split('-')[0] in ser}; print('series in snapshots', sorted(ser), 'leg tickers in those series', len(need_s), flush=True)
out = collections.defaultdict(list); t0 = time.time(); lo = 0; N = 6362584 + 200000; step = 250000
while lo < N:
    for tk, fa, su, yb, ya, nb, na in c.execute("select ticker,fetched_at,start_utc,yes_bid,yes_ask,no_bid,no_ask from kalshi_ladder_snapshot where id>? and id<=?", (lo, lo + step)):
        if tk in need_s: out[tk].append((fa, su, yb, ya, nb, na))
    lo += step; print(lo, len(out), round(time.time() - t0), flush=True)
json.dump(out, open(os.path.join(Lb.H, 'exp298_data', 'quotes_snap.json'), 'w'))
trk = collections.defaultdict(list)
for l in open(os.path.join(Lb.ROOT, 'research', 'forward_tracker', 'log.jsonl')):
    try: r = json.loads(l)
    except Exception: continue
    t = r.get('ticker')
    if t in need: trk[t].append((r.get('logged_at'), r.get('tip'), r.get('side'), r.get('ask'), r.get('bid'), r.get('src')))
json.dump(trk, open(os.path.join(Lb.H, 'exp298_data', 'quotes_trk.json'), 'w'))
print('done', len(out), len(trk))
