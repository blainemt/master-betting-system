#!/usr/bin/env python3
"""Exp 49 = Ideas Bot IDEA-81: Kalshi-ask arm of Exp 32 (scout #73 CBB low-information residual variance). PAPER / READ-ONLY, no network.
Overlap note: MR's cbb_track does not test information tiers vs Kalshi; this does not reopen the Exp 32 book test.
Sources (read-only): research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (KXNCAAMBGAME, horizon 'last'),
data/cbb/games.parquet (team names, conference ids, season), data/cbb/closing_lines.parquet (explicit closes, lowest priority per game as Exp 32).

PREREG (declared before computing; ONE look; Exp 32's tier definition and sign reused, nothing retuned on Kalshi y):
 Tier: power ids {2 ACC, 4 Big East, 7 Big Ten, 8 Big 12, 23 SEC} (+21 Pac-12 only for season <= 2024): HIGH both, MID one, LOW neither.
 Exp 32 market claim: LOW-tier heavy favourites (close |spread| >= 10) hit BELOW price; HIGH-tier do not.
 PRIMARY (declared holdout = season 2026 = 2025-26, Kalshi historical + live tier GAME): games with an explicit close spread and |spread| >= 10;
   favourite = team with negative spread; row = YES on the favourite's KXNCAAMBGAME market at its last pregame yes_ask (valid 0<bid<=ask<1).
   r = (y - a - fee)*100, fee = ceil(7a(1-a)) cents (rounded taker fee, 1 contract); unrounded as sensitivity.
   Statistic: mean r by tier and Delta = r(LOW) - r(HIGH), game-cluster bootstrap B=2000 seed 81, 95% CI.
   SUPPORTED if Delta CI upper < 0 (LOW heavy favs worse vs ask than HIGH); REVERSED if CI lower > 0; else NOT CONFIRMED. IDEA-56 labels per cell.
 SECONDARY (same sign, descriptive): (s1) Kalshi-defined heavy favourite (favourite yes_ask >= 0.85, no book needed), season 2026;
   (s2) same as s1 on season 2027 (2026-11-01..11-28; exposed in Nov 28 work; no closes, so s1 definition only).
 Not tested: the z^2 residual-variance metric on Kalshi-implied margins (needs full spread ladders; historical SPREAD candles are a thin sample).
"""
import os, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
P = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
P = P[(P.series == 'KXNCAAMBGAME') & (P.horizon == 'last') & P.result.isin(['yes', 'no']) & (P.yes_bid > 0) & (P.yes_bid <= P.yes_ask) & (P.yes_ask < 1)].copy()
P['game_id'] = P.game_id.astype(int)
G = pd.read_parquet(os.path.join(R, 'data/cbb/games.parquet'))[['game_id', 'season', 'home_name', 'away_name', 'home_conference', 'away_conference']]
C = pd.read_parquet(os.path.join(R, 'data/cbb/closing_lines.parquet')); C = C[C.home_spread.notna()].sort_values(['game_id', 'priority']).drop_duplicates('game_id')[['game_id', 'home_spread']]
P = P.merge(G, on='game_id', how='inner').merge(C, on='game_id', how='left')
def pw(c, s): return (c in (2, 4, 7, 8, 23)) or (c == 21 and s <= 2024)
P['tier'] = [['LOW', 'MID', 'HIGH'][int(pw(h, s)) + int(pw(a, s))] for h, a, s in zip(P.home_conference, P.away_conference, P.season)]
P['team'] = np.where(P.yes_sub_title.str.strip() == P.home_name, 'home', np.where(P.yes_sub_title.str.strip() == P.away_name, 'away', None))
P['a'] = P.yes_ask.round(4); P['y'] = (P.result == 'yes').astype(float)
P['fee_r'] = [math.ceil(round(7 * a * (1 - a), 6)) / 100 for a in P.a]; P['r'] = (P.y - P.a - P.fee_r) * 100; P['ru'] = (P.y - P.a - 0.07 * P.a * (1 - P.a)) * 100
P['day'] = pd.to_datetime(P.scheduled_start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
def cell(x):
    if len(x) < 2: return dict(n=len(x))
    g = x.groupby('game_id').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(81)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(n=len(x), n_games=int(x.game_id.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), fee_adj_pts=round(float(x.r.mean()), 2),
                ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2), unrounded_pts=round(float(x.ru.mean()), 2),
                date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
def delta(lo, hi):
    a = lo.groupby('game_id').r.agg(['sum', 'count']); b = hi.groupby('game_id').r.agg(['sum', 'count']); ids = sorted(set(a.index) | set(b.index))
    A = a.reindex(ids).fillna(0).values; Bm = b.reindex(ids).fillna(0).values; rng = np.random.default_rng(81); o = []
    for _ in range(2000):
        i = rng.integers(0, len(ids), len(ids)); sa, sb = A[i].sum(0), Bm[i].sum(0)
        if sa[1] and sb[1]: o.append(sa[0] / sa[1] - sb[0] / sb[1])
    l, h = np.percentile(o, [2.5, 97.5]); return dict(delta_pts=round(float(lo.r.mean() - hi.r.mean()), 2), ci95=[round(float(l), 2), round(float(h), 2)],
                                                     verdict='SUPPORTED' if h < 0 else 'REVERSED' if l > 0 else 'NOT CONFIRMED')
OUT = dict(n_rows=len(P), team_mapped=int(P.team.notna().sum()))
s26 = P[(P.season == 2026) & P.team.notna() & P.home_spread.notna()].copy()
s26['fav'] = np.where(s26.home_spread < 0, 'home', np.where(s26.home_spread > 0, 'away', None))
prim = s26[(s26.home_spread.abs() >= 10) & (s26.team == s26.fav)]
OUT['primary_by_tier'] = {t: cell(prim[prim.tier == t]) for t in ('HIGH', 'MID', 'LOW')}; OUT['primary_all'] = cell(prim)
OUT['primary_delta_LOW_minus_HIGH'] = delta(prim[prim.tier == 'LOW'], prim[prim.tier == 'HIGH'])
OUT['coverage_2026'] = dict(kalshi_game_rows=int((P.season == 2026).sum()), with_close=int(len(s26)), heavy_fav_rows=len(prim))
for nm, ss in (('s1_season2026', 2026), ('s2_season2027', 2027)):
    x = P[(P.season == ss) & (P.a >= 0.85)]
    OUT[nm] = {t: cell(x[x.tier == t]) for t in ('HIGH', 'MID', 'LOW')}; OUT[nm]['delta_LOW_minus_HIGH'] = delta(x[x.tier == 'LOW'], x[x.tier == 'HIGH'])
json.dump(OUT, open(os.path.join(H, 'exp49_idea81_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
