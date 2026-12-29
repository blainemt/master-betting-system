#!/usr/bin/env python3
"""Exp 95 (LARGE_PARLAY_EDGE E3+E4): NCAAB (+CFB) game/spread/total contracts, REAL Kalshi pregame candles (t24/t6/last horizon) with settled results.
Per-contract realized hit vs executable ask on BOTH sides (YES at ask, NO at 1-bid), by ask band, market, alt-vs-main distance, season.
EV per $ staked = (y - a - 0.07a(1-a)) / (a + 0.07a(1-a)).  Game-clustered bootstrap.  Read-only; reads research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet."""
import os, sys, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
d = pd.read_parquet(os.path.join(ROOT, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
d = d[d.horizon.isin(['t24', 't6', 'last']) & d.result.isin(['yes', 'no'])].copy()
d = d[(d.yes_bid > 0) & (d.yes_ask < 1) & (d.yes_ask >= d.yes_bid)]
d['spread'] = d.yes_ask - d.yes_bid
d['start'] = d.scheduled_start_utc.str[:10]
d['mkt'] = d.series.str.replace('KXNCAAMB', 'CBB_').str.replace('KXNCAAF', 'CFB_')
# main line per event/series = strike whose mid is closest to 0.5 at same horizon
d['mid'] = (d.yes_ask + d.yes_bid) / 2
def tag_main(g):
    if g.floor_strike.notna().any():
        i = (g.mid - 0.5).abs().idxmin(); g['main_strike'] = g.loc[i, 'floor_strike']
    else: g['main_strike'] = np.nan
    return g
d = d.sort_values(['event_ticker', 'horizon'])
parts = []
for (hz, ev), g in d.groupby(['horizon', 'event_ticker'], sort=False):
    parts.append(tag_main(g.copy()))
d = pd.concat(parts)
d['dist'] = (d.floor_strike - d.main_strike).abs()
Y = d[['ticker', 'game_id', 'start', 'mkt', 'horizon', 'spread', 'dist', 'tier']].copy(); Y['side'] = 'yes'; Y['a'] = d.yes_ask; Y['y'] = (d.result == 'yes').astype(int)
N = d[['ticker', 'game_id', 'start', 'mkt', 'horizon', 'spread', 'dist', 'tier']].copy(); N['side'] = 'no'; N['a'] = 1 - d.yes_bid; N['y'] = (d.result == 'no').astype(int)
A = pd.concat([Y, N]); A = A[(A.a > 0.01) & (A.a < 0.995)]
A['fee'] = 0.07 * A.a * (1 - A.a); A['ret'] = A.y - A.a - A.fee
def per(s):
    s = pd.Timestamp(s)
    return s
def window(r):
    if r.start >= '2026-11-28': return 'barred_nov28'
    if r.mkt.startswith('CFB'): return 'cfb_2026_season'
    return 'holdout_cbb_2026_27' if r.start >= '2026-10-25' else 'dev_cbb_2025_26'
A['win'] = [window(r) for r in A.itertuples()]
bands = [(0.80, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 0.99), (0.93, 0.995)]
def summ(sub):
    if len(sub) < 30: return dict(n=len(sub))
    games = sub.game_id.values
    vals = list(zip(sub.ret.values, (sub.a + sub.fee).values, sub.y.values, sub.a.values))
    ev = sub.ret.sum() / (sub.a + sub.fee).sum()
    ci = boot_cluster(vals, games, lambda s: sum(x[0] for x in s) / sum(x[1] for x in s), B=600)
    hit_minus_ask = (sub.y - sub.a).mean()
    hci = boot_cluster(vals, games, lambda s: np.mean([x[2] - x[3] for x in s]), B=600)
    return dict(n=int(len(sub)), n_games=int(sub.game_id.nunique()), hit=round(float(sub.y.mean()), 4), ask=round(float(sub.a.mean()), 4), hit_minus_ask=round(float(hit_minus_ask), 4),
                hma_ci95=[round(hci[0], 4), round(hci[1], 4)], ev_per_dollar=round(float(ev), 4), ev_ci95=[round(ci[0], 4), round(ci[1], 4)],
                required_hit_incl_fee=round(float((sub.a + sub.fee).mean()), 4),
                **{k: v for k, v in holdout_line(list(sub.start), None, '').items() if k not in ('label', 'n_games')})
OUT = {}
for hz in ('t6', 'last'):
    for w in ('dev_cbb_2025_26', 'holdout_cbb_2026_27', 'cfb_2026_season', 'barred_nov28'):
        for mk in ('CBB_GAME', 'CBB_SPREAD', 'CBB_TOTAL', 'CBB_ALL', 'CFB_ALL'):
            for (lo, hi) in bands:
                sub = A[(A.horizon == hz) & (A.win == w) & (A.spread <= 0.06) & (A.a >= lo) & (A.a < hi)]
                sub = sub[sub.mkt.str.startswith(mk[:3])] if mk.endswith('ALL') else sub[sub.mkt == mk]
                if mk == 'CBB_ALL' and w == 'cfb_2026_season': continue
                if mk == 'CFB_ALL' and w != 'cfb_2026_season' and w != 'barred_nov28': continue
                if len(sub) >= 30: OUT[f'{hz}|{w}|{mk}|ask{lo}-{hi}'] = summ(sub)
# side split and alt-distance for the key band 0.93-0.995, CBB, pooled dev+holdout
sub0 = A[(A.horizon == 'last') & (A.spread <= 0.06) & A.win.isin(['dev_cbb_2025_26', 'holdout_cbb_2026_27']) & (A.a >= 0.93) & (A.a < 0.995) & A.mkt.str.startswith('CBB')]
for side in ('yes', 'no'):
    for mk in ('CBB_GAME', 'CBB_SPREAD', 'CBB_TOTAL'):
        s = sub0[(sub0.side == side) & (sub0.mkt == mk)]
        if len(s) >= 30: OUT[f'last|pooled_dev+holdout|{mk}|side={side}|ask0.93-0.995'] = summ(s)
for lo, hi in ((0, 3), (3, 6), (6, 10), (10, 99)):
    s = sub0[(sub0.mkt != 'CBB_GAME') & (sub0.dist >= lo) & (sub0.dist < hi)]
    if len(s) >= 30: OUT[f'last|pooled|spread+total|dist_from_main {lo}-{hi}|ask0.93-0.995'] = summ(s)
# alt vs main calibration (all asks 0.05-0.95), per market, holdout vs dev
for w in ('dev_cbb_2025_26', 'holdout_cbb_2026_27'):
    for mk in ('CBB_SPREAD', 'CBB_TOTAL', 'CBB_GAME'):
        for (lo, hi) in ((0.05, 0.3), (0.3, 0.7), (0.7, 0.8), (0.8, 0.9)):
            s = A[(A.horizon == 'last') & (A.spread <= 0.06) & (A.win == w) & (A.mkt == mk) & (A.a >= lo) & (A.a < hi)]
            if len(s) >= 30: OUT[f'CAL|last|{w}|{mk}|ask{lo}-{hi}'] = summ(s)
json.dump(OUT, open(os.path.join(os.path.dirname(__file__), 'exp95_cbb_favorites_results.json'), 'w'), indent=1)
A.to_parquet('/tmp/lpe_cbb_sides.parquet')
for k, v in OUT.items():
    if 'ask0.93-0.96' in k or 'ask0.96' in k or 'side=' in k or 'dist' in k or ('last|holdout' in k and 'ask0.93-0.995' in k): print(k, json.dumps(v))
