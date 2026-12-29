#!/usr/bin/env python3
"""Exp 52 = Ideas Bot IDEA-84 (favorite blowout-rest vs far favorite-cover alt spreads) + IDEA-85 (garbage-time vs far Over alt totals).
PAPER / READ-ONLY, no network. Reuses Exp 51's leg frame unchanged (pick_log Kalshi NBA SPREAD/TOTAL, last quote shown <= start-15m,
dollar ask in (0.03,0.97), window 2026-10-21..11-27 PT, outcomes game_results/events, fee ceil(7a(1-a))c + 1c, per-game ladder fit m,s).
MR overlap: alt_factors_2026-11-30 F3/F4c define the same features but have historical (training) results only and no Kalshi alt-tail
look; this is the signed far-tail cut the Ideas Bot asked for, not the F1-F4 bundle.

FEATURE HOLE (printed in output): factor store team_games.pkl ends 2026-10-20 (season 2026 = 4 rows); data/raw/nba_box missing
2026-10-21..11-10. Trailing features are NOT rolled through the hole. LEAK-FREE CHOICE: each team's t_pull_when_leading and t_garbage_game
are FROZEN at that team's last row dated <= 2026-10-20 (end of 2025-26 + opening night). Stale (roster/coach changes ignored), but uses
no 2026-27 outcome. Pregame blowout risk = |m| of the SPREAD ladder fit from pregame asks (not the realized margin).

PREREG (declared before any outcome of this file is computed; ONE look per idea):
 IDEA-84: legs = favorite-cover SPREAD rungs (event in the direction of the ladder favorite, sign(m)), signed distance from main >= 5 pts.
   Flag HH = favorite's frozen t_pull_when_leading >= median of the 30 frozen team values AND |m_spread| >= 7.
   Primary: fee-adjusted r(HH) - r(complement), game-clustered bootstrap B=2000 seed 84. Predicted sign: < 0 (far favorite covers overpriced
   when a pull-happy favorite is a big favorite). Opposite sign = loss for the idea.
 IDEA-85: legs = TOTAL Over rungs with signed distance from main total >= 10 pts.
   Flag HG = mean of the two teams' frozen t_garbage_game >= median of the 30 frozen team values AND |m_spread| >= 7.
   Primary: r(HG) - r(complement), seed 85. Predicted sign: < 0. Opposite sign = loss.
 (i) signal vs actual (separate from price): game-level realized minus ladder centre, favorite margin (84) / total (85), in points, HH/HG vs
   complement, clustered CI; and leg residual y - Gaussian-implied p.  (ii) vs the ask: r per cell and the delta. IDEA-56 labels on every cell.
 Nov 28-29 not in window. No rule is chosen from these numbers; report only.
"""
import os, io, json, contextlib, runpy, sqlite3, numpy as np, pandas as pd
from scipy.stats import norm
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
with contextlib.redirect_stdout(io.StringIO()): G = runpy.run_path(os.path.join(H, 'exp51_idea82_83_nba_alt_shape.py'))
L, fits, cell = G['L'], G['fits'], G['cell']
TG = pd.read_pickle(os.path.join(R, 'data/nba_factors/team_games.pkl')); TG = TG[pd.to_datetime(TG.date) <= '2026-10-20']
fr = TG.sort_values('date').groupby('team').tail(1).set_index('team')[['date', 't_pull_when_leading', 't_garbage_game']]
c = sqlite3.connect(f"file:{os.path.join(R, 'data/master.db')}?mode=ro", uri=True); c.execute('PRAGMA query_only=ON')
AB = pd.read_sql("SELECT event_id, home_abbr, away_abbr FROM events WHERE league='nba'", c).set_index('event_id')
OUT = dict(feature_hole=dict(team_games_max_date=str(TG.date.max()), frozen_rows_dates=sorted(set(map(str, fr.date))), nba_box_missing='2026-10-21..2026-11-10',
                             note='features frozen at last row <= 2026-10-20; no roll-forward'))
med_pull, med_gar = float(fr.t_pull_when_leading.median()), float(fr.t_garbage_game.median()); OUT['medians'] = dict(pull=med_pull, garbage=med_gar)
L = L[L.m.notna()].copy(); L = L.join(AB, on='event_id')
msp = {e: v[0] for (e, k), v in fits.items() if k == 'SPREAD'}; mto = {e: v[0] for (e, k), v in fits.items() if k == 'TOTAL'}
L['msp'] = L.event_id.map(msp); L = L[L.msp.notna()]
miss = sorted((set(L.home_abbr) | set(L.away_abbr)) - set(fr.index)); OUT['unmapped_abbr'] = miss
L['fav'] = np.where(L.msp > 0, L.home_abbr, L.away_abbr)
L['pull_fav'] = L.fav.map(fr.t_pull_when_leading); L['gar'] = (L.home_abbr.map(fr.t_garbage_game) + L.away_abbr.map(fr.t_garbage_game)) / 2
L['risk'] = L.msp.abs(); L['gp'] = norm.sf(L.dist / L.s); L['res'] = (L.y - L.gp) * 100
def dlt(a_, b_, seed, col='r'):
    A = a_.groupby('event_id')[col].agg(['sum', 'count']); B = b_.groupby('event_id')[col].agg(['sum', 'count']); ids = sorted(set(A.index) | set(B.index))
    Am, Bm = A.reindex(ids).fillna(0).values, B.reindex(ids).fillna(0).values; rng = np.random.default_rng(seed); o = []
    for _ in range(2000):
        i = rng.integers(0, len(ids), len(ids)); sa, sb = Am[i].sum(0), Bm[i].sum(0)
        if sa[1] and sb[1]: o.append(sa[0] / sa[1] - sb[0] / sb[1])
    lo, hi = np.percentile(o, [2.5, 97.5]); return dict(delta=round(float(a_[col].mean() - b_[col].mean()), 2), ci95=[round(float(lo), 2), round(float(hi), 2)])
def gamelvl(flag_by_game, val_by_game, seed):
    d = pd.DataFrame(dict(f=flag_by_game, v=val_by_game)).dropna(); a, b = d[d.f].v.values, d[~d.f].v.values; rng = np.random.default_rng(seed)
    o = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(2000)]
    return dict(n_flag=len(a), n_rest=len(b), mean_flag=round(float(a.mean()), 2), mean_rest=round(float(b.mean()), 2), delta=round(float(a.mean() - b.mean()), 2),
                ci95=[round(float(np.percentile(o, 2.5)), 2), round(float(np.percentile(o, 97.5)), 2)])
def verdict(d): return 'SUPPORTED (predicted sign)' if d['ci95'][1] < 0 else 'SIGN FLIP = LOSS' if d['ci95'][0] > 0 else 'NOT CONFIRMED'
# IDEA-84
S = L[L.market == 'SPREAD']; favdir = np.where(S.msp > 0, S.isgt.astype(bool), ~S.isgt.astype(bool)); X84 = S[favdir & (S.dist >= 5)].copy()
X84['HH'] = (X84.pull_fav >= med_pull) & (X84.risk >= 7)
g = S.drop_duplicates('event_id').set_index('event_id'); gflag = ((g.fav.map(fr.t_pull_when_leading) >= med_pull) & (g.risk >= 7))
favmar = np.sign(g.msp) * (g.out - g.msp)
d84 = dlt(X84[X84.HH], X84[~X84.HH], 84)
OUT['idea84'] = dict(HH=cell(X84[X84.HH]), complement=cell(X84[~X84.HH]), primary_delta_r=d84 | dict(verdict=verdict(d84)),
                     signal_leg_resid_y_minus_gauss=dlt(X84[X84.HH], X84[~X84.HH], 841, 'res'),
                     signal_game_fav_margin_minus_main_pts=gamelvl(gflag.values, favmar.values, 842))
# IDEA-85
T = L[(L.market == 'TOTAL')]; X85 = T[T.isgt.astype(bool) & (T.dist >= 10)].copy(); X85['HG'] = (X85.gar >= med_gar) & (X85.risk >= 7)
gt = T.drop_duplicates('event_id').set_index('event_id'); gfl = ((gt.gar >= med_gar) & (gt.risk >= 7)); tres = gt.out - gt.event_id.map(mto) if 'event_id' in gt else gt.out - pd.Series(gt.index.map(mto), index=gt.index)
d85 = dlt(X85[X85.HG], X85[~X85.HG], 85)
OUT['idea85'] = dict(HG=cell(X85[X85.HG]), complement=cell(X85[~X85.HG]), primary_delta_r=d85 | dict(verdict=verdict(d85)),
                     signal_leg_resid_y_minus_gauss=dlt(X85[X85.HG], X85[~X85.HG], 851, 'res'),
                     signal_game_total_minus_main_pts=gamelvl(gfl.values, tres.values, 852))
json.dump(OUT, open(os.path.join(H, 'exp52_idea84_85_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
