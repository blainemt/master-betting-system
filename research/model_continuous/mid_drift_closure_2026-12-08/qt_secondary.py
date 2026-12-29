#!/usr/bin/env python3
"""S4 (PREREG): quote-time snapshots, model_p target (no cal_p logged there). Descriptive."""
import sys, glob, json
import pandas as pd
sys.path.insert(0, '.')
from closure import run_block
fs = sorted(glob.glob('research/model_continuous/quote_time_log/log/snap_*.parquet'))
cols = ['snapshot_ts_utc', 'sport', 'market_type', 'game_key', 'ticker', 'side', 'minutes_to_tip', 'bid', 'ask', 'model_p', 'model_generated_utc']
d = pd.concat([pd.read_parquet(f, columns=cols) for f in fs], ignore_index=True)
d = d[d.model_p.notna() & (d.minutes_to_tip > 0) & d.bid.notna() & d.ask.notna()]
d['ts'] = pd.to_datetime(d.snapshot_ts_utc, utc=True)
d = d.sort_values('ts')
key = ['ticker', 'side', 'model_generated_utc']
agg = d.groupby(key).agg(n=('ts', 'size'), t0=('ts', 'first'), t1=('ts', 'last'),
            b0=('bid', 'first'), a0=('ask', 'first'), b1=('bid', 'last'), a1=('ask', 'last'),
            mp=('model_p', 'first'), sport=('sport', 'first'), game=('game_key', 'first'), mt=('market_type', 'first'))
agg = agg[agg.n >= 2].reset_index()
agg['span'] = (agg.t1 - agg.t0).dt.total_seconds() / 3600
agg = agg.sort_values('span').groupby(['ticker', 'side']).tail(1)
agg = agg[(agg.b0 > 0) & (agg.a0 < 1) & (agg.b1 > 0) & (agg.a1 < 1)]
rows = [dict(sport=r.sport.lower(), game=f'{r.sport.lower()}|{r.game}', market=r.mt, side=r.side,
             m0=(r.b0 + r.a0) / 2, m1=(r.b1 + r.a1) / 2, spr0=r.a0 - r.b0, spr1=r.a1 - r.b1,
             cal=r.mp, mp=r.mp, span=r.span, day=r.t0.tz_convert('America/Los_Angeles').date().isoformat())
        for r in agg.itertuples()]
res = run_block('S4_quote_time_model_p', rows, 'mp')
res += run_block('S4b_quote_time_model_p_clean_book', [r for r in rows if r['spr0'] <= 0.10 and r['spr1'] <= 0.10], 'mp')
json.dump(res, open(__file__.rsplit('/',1)[0] + '/results_qt_S4.json', 'w'), indent=1)
for o in res: print(json.dumps(o))
