#!/usr/bin/env python3
"""Top-of-book depth available to a NO buyer (= yes_bid_size at no_ask) on NFL/NBA/NHL player-prop ladders,
last pregame snapshot <=6h before start. READ-ONLY sqlite (mode=ro). Output depth_measured.json."""
import sqlite3, json, os, statistics as st, datetime as dt, collections
HERE = os.path.dirname(os.path.abspath(__file__))
s = sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro', uri=True)
out = {}
for lg in ('nfl', 'nba', 'nhl'):
    q = """select k.market,k.no_ask,k.yes_bid_size,k.start_utc,k.fetched_at,k.kalshi_event from kalshi_ladder_snapshot k join (
             select ticker t, max(fetched_at) f from kalshi_ladder_snapshot
             where league=? and market like 'PROP:%' and start_utc is not null and fetched_at < start_utc group by ticker) m
           on k.ticker=m.t and k.fetched_at=m.f where k.league=?"""
    rows = []
    for mk, na, ybs, stt, fa, ev in s.execute(q, (lg, lg)):
        if na is None or ybs is None: continue
        try: mins = (dt.datetime.fromisoformat(stt) - dt.datetime.fromisoformat(fa)).total_seconds() / 60
        except Exception: continue
        if mins > 360: continue
        rows.append((mk, na, ybs, ev))
    for lo, hi, tag in ((0.15, 0.60, 'NO_15_60'), (0.90, 0.98, 'NO_90_98')):
        sz = sorted(r[2] for r in rows if lo <= r[1] <= hi)
        usd = sorted(r[2] * r[1] for r in rows if lo <= r[1] <= hi)
        if not sz: continue
        per_ev = collections.Counter(r[3] for r in rows if lo <= r[1] <= hi)
        q_ = lambda a, p: round(a[int(p * (len(a) - 1))], 2)
        out[f'{lg}_{tag}'] = {'n_rungs': len(sz), 'contracts_p10': q_(sz, .1), 'contracts_p25': q_(sz, .25), 'contracts_median': q_(sz, .5), 'contracts_p75': q_(sz, .75),
                              'usd_p10': q_(usd, .1), 'usd_p25': q_(usd, .25), 'usd_median': q_(usd, .5), 'usd_p75': q_(usd, .75),
                              'share_zero_depth': round(sum(1 for x in sz if x <= 0) / len(sz), 3)}
    print(lg, {k: v for k, v in out.items() if k.startswith(lg)}, flush=True)
json.dump(out, open(os.path.join(HERE, 'depth_measured.json'), 'w'), indent=1)
