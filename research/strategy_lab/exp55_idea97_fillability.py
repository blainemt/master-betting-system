#!/usr/bin/env python3
"""Exp 55: IDEA-97 historical fillability (QUOTE-ONLY; no outcomes read). Nov 2026 KXNCAAMBGAME live-tier contracts, starts PT 11-01..11-27,
selected by LAST-candle YES ask in [0.93, 0.99] (no outcome-based selection). Share with spread <= 6c at the open (first listed hour),
t24, t6 and last horizons. Size is not in the candle parquet. Also the 2026-11-25 listing snapshot's size>=10 metric for NCAAB moneyline by age.
"""
import os, json, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
d = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'), columns=['ticker', 'series', 'tier', 'scheduled_start_utc', 'game_id', 'horizon', 'yes_bid', 'yes_ask', 'volume', 'candle_end_utc', 'market_open_utc'])
d = d[(d.series == 'KXNCAAMBGAME') & (d.tier == 'live')].copy()
d['day'] = pd.to_datetime(d.scheduled_start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.date.astype(str); d = d[(d.day >= '2026-11-01') & (d.day <= '2026-11-27')]
last = d[(d.horizon == 'last') & (d.yes_ask >= 0.93) & (d.yes_ask <= 0.99) & (d.yes_bid > 0)]; sel = set(last.ticker); x = d[d.ticker.isin(sel)].copy()
x['ok'] = (x.yes_bid > 0) & (x.yes_bid <= x.yes_ask) & (x.yes_ask < 1) & ((x.yes_ask - x.yes_bid) <= 0.06 + 1e-9); x['spread_c'] = (x.yes_ask - x.yes_bid) * 100
OUT = dict(n_contracts=len(sel), n_games=int(last.game_id.nunique()), date_min=last.day.min(), date_max=last.day.max(), n_days=int(last.day.nunique()), size_in_data=False,
           by_horizon={h: dict(n=int((x.horizon == h).sum()), share_spread_le_6c=round(float(x[x.horizon == h].ok.mean()), 3), median_spread_c=round(float(x[x.horizon == h].spread_c.median()), 1),
                               share_volume_pos=round(float((x[x.horizon == h].volume > 0).mean()), 3)) for h in ('open', 't24', 't6', 'last')})
a = json.load(open(os.path.join(R, 'research/listing_times/api_summary.json')))
def walk(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items(): yield from walk(v, f'{path}/{k}')
    else: yield path, o
OUT['listing_snapshot_ncaab_moneyline'] = {p: v for p, v in walk(a) if 'NCAAB' in p and 'moneyline' in p and ('size' in p or 'spread' in p)}
json.dump(OUT, open(os.path.join(H, 'exp55_idea97_fillability.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
