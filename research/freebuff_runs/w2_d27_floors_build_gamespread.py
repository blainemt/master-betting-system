#!/usr/bin/env python3
"""W2-D27: Build pregame spread magnitude table from real Kalshi spread quotes (all sports, <=2026-12-26)."""
import duckdb, pandas as pd, numpy as np
from pathlib import Path
ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w2_d27_floors_work'
QTL = str(ROOT/'research/model_continuous/quote_time_log/log/*.parquet')
con = duckdb.connect(); con.execute("SET memory_limit='320MB'; SET threads=1;")
qs = f"""
WITH raw AS (
  SELECT snapshot_id, snapshot_ts_utc, sport, series, game_key, ticker, line, bid, ask,
         game_date_pt, game_start_utc, minutes_to_tip, yes_sub_title
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0 AND side = 'yes'
    AND series IN ('KXNBASPREAD','KXNFLSPREAD','KXNHLSPREAD')
),
best_snap AS (
  SELECT game_key, snapshot_id, MIN(minutes_to_tip) AS mt
  FROM raw GROUP BY 1,2
  QUALIFY ROW_NUMBER() OVER (PARTITION BY game_key ORDER BY mt ASC, snapshot_id DESC) = 1
)
SELECT r.game_key, r.sport, r.line, r.bid, r.ask, r.yes_sub_title, r.game_start_utc
FROM raw r JOIN best_snap b ON r.game_key = b.game_key AND r.snapshot_id = b.snapshot_id
"""
sp = con.execute(qs).fetchdf(); con.close()
sp['slate_date'] = pd.to_datetime(sp['game_start_utc'], utc=True).dt.tz_convert('America/New_York').dt.date.astype(str)
sp = sp[sp['slate_date'] <= '2026-12-26'].copy()
sp['team'] = sp['yes_sub_title'].astype(str).str.extract(r'^(.+?) wins by')[0]
sp['mid'] = ((pd.to_numeric(sp['bid'], errors='coerce') + pd.to_numeric(sp['ask'], errors='coerce')) / 2).clip(0, 1)
sp['line_f'] = pd.to_numeric(sp['line'], errors='coerce')
out = []
for gk, g in sp.groupby('game_key'):
    est = []
    for team, tg in g.groupby('team'):
        tg = tg.dropna(subset=['line_f', 'mid']).sort_values('line_f')
        if len(tg) == 0: continue
        ls = tg['line_f'].values; ms = tg['mid'].values
        val = None
        for i in range(len(ls) - 1):
            if ms[i] >= 0.5 and ms[i + 1] <= 0.5 and ms[i] != ms[i + 1]:
                val = ls[i] + (ms[i] - 0.5) / (ms[i] - ms[i + 1]) * (ls[i + 1] - ls[i]); break
        if val is None:
            val = float(ls[np.argmin(np.abs(ms - 0.5))])
        est.append(val)
    sport = str(g['sport'].iloc[0]).upper()
    sd = str(g['slate_date'].iloc[0])
    out.append({'game_key': gk, 'sport': sport, 'slate_date': sd, 'game_spread_abs': float(max(est)) if est else np.nan})
res = pd.DataFrame(out)
res.to_csv(WORK/'game_spread_kalshi_full.csv', index=False)
print('saved game_spread_kalshi_full rows', len(res), res.groupby('sport').size().to_dict())
print(res.groupby('slate_date').size().tail(8).to_string())
