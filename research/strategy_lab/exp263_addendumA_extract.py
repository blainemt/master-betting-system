#!/usr/bin/env python3
"""Exp 263 addendum A extract (no outcomes): per NBA/NHL prop ticker, latest snapshot with 0<lead<=3h and the immediately previous stored row. snapshots.db mode=ro."""
import os, sys, json, sqlite3, datetime
H = os.path.dirname(os.path.abspath(__file__)); DB = 'file:/workspace/master-betting/data/snapshots.db?mode=ro'
def T(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
c = sqlite3.connect(DB, uri=True, timeout=60); rows = {}; n = 0; ts = {}
for lg, ser in (('nba', "('KXNBA3PT','KXNBAPTS','KXNBAREB','KXNBAAST')"), ('nhl', "('KXNHLPTS')")):
    q = f"select ticker,start_utc,yes_ask,no_ask,fetched_at from kalshi_ladder_snapshot where league='{lg}' and series in {ser} and start_utc >= '2026-10-21' and start_utc < '2026-12-03T00:00'"
    for tk, st, ya, na, fa in c.execute(q):
        n += 1
        if not st or not fa: continue
        if st not in ts: ts[st] = T(st)
        f = T(fa)
        if f >= ts[st]: continue
        rows.setdefault(tk, []).append((f, ya, na, fa))
out = {}
for tk, L in rows.items():
    L.sort(); st = None
    # latest row with lead<=3h is simply the last pre-tip row if its lead<=3h
    last = L[-1]
    prev = L[-2] if len(L) > 1 else None
    out[tk] = dict(last_fa=last[3], last_ya=last[1], last_na=last[2], prev_fa=prev[3] if prev else None, prev_ya=prev[1] if prev else None, prev_na=prev[2] if prev else None, gap_min=round((last[0] - prev[0]) / 60, 2) if prev else None, n_pre=len(L))
json.dump(dict(rows_scanned=n, n_tickers=len(out), t=out), open(os.path.join(H, 'exp263A_data', 'prev_rows.json'), 'w')); print('rows', n, 'tickers', len(out))
