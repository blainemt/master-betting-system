"""Exp 218 shared helpers (spec exp218_SPEC.md). PAPER, read-only. Builds on exp217_lib (frozen). Game key = ticker segment 2 for every source."""
import os, sys, re, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
from statistics import NormalDist
import exp217_lib as L, exp217_retro as R
SIG = 11.25
BANDS3 = [('.50-.70', 0.50, 0.70), ('.70-.85', 0.70, 0.85), ('.85-.95', 0.85, 0.95)]   # [lo, hi) except last, which is [lo, hi]
HC_PTS = [(4, 0.98), (10, 0.77), (50, 0.50), (90, 0.43), (2000, 0.19)]          # PLAYBOOK C1.7 (fill share of posted multiple); 2000x+ 12-26% -> .19
def hc(M):
    if M <= 4: return 0.98
    if M >= 2000: return 0.19
    return float(np.interp(np.log(M), [np.log(m) for m, _ in HC_PTS], [h for _, h in HC_PTS]))
def gk(tk):
    p = str(tk).split('-'); return p[1] if len(p) > 1 else str(tk)
def band_mask(d, lo, hi, last=False):
    return (d.ask >= lo) & ((d.ask <= hi) if last else (d.ask < hi))
SPORT = {'ncaab': 'cbb'}
def cat_lg(r):
    s = SPORT.get(r.sport, r.sport); ser = str(r.series)
    if s == 'nhl' and ser == 'KXNHLPTS': return 'nhl_points'
    lines = any(k in ser for k in ('TOTAL', 'SPREAD', 'GAME', 'WINNER'))
    return f"{s}_{'lines' if lines else 'props'}"
def cat_tr(r):
    s = SPORT.get(r.sport, r.sport)
    if s == 'nhl' and r.fam == 'player_points': return 'nhl_points'
    return f"{s}_{'props' if str(r.fam).startswith('player') else 'lines'}"
def load_lg():
    d = L.lg_unique(L.lg_latest()); d = d[d.ask.notna()].copy(); d['sport'] = d.sport.map(lambda s: SPORT.get(s, s)); d['cat'] = [cat_lg(r) for r in d.itertuples()]
    d['game'] = [gk(t) for t in d.ticker]; d['model_picked'] = d.model_p.notna() | d.p_cal.notna(); d['src'] = 'LG'; return d
def load_tr(dmin, dmax, scout_dec8=False):
    d = L.tracker(dmin, dmax, include_scout_dec8=scout_dec8)
    if len(d) == 0: return d
    d['sport'] = d.sport.map(lambda s: SPORT.get(s, s)); d['cat'] = [cat_tr(r) for r in d.itertuples()]; d['game'] = [gk(t) for t in d.ticker]; d['src'] = 'TR'; return d
def stat_cell(d, col='e'):
    """single-cell mean of col with game-clustered CI95/CI90 and one-sided p(mean<=0)."""
    if len(d) == 0: return dict(n_legs=0)
    x = d.copy()
    if col == 'raw': x['e'] = x.y - x.ask
    pt, ci, bs = R.cellboot(x, ['A'] * len(x), lambda S: R.mE(S, 'A'))
    return dict(**L.idea56(x), hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.ask.mean()), 4), mean_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])],
                CI90_pp=[L.pp(np.percentile(bs, 5)), L.pp(np.percentile(bs, 95))], p_one_sided_gt0=round(float(max(np.mean(bs <= 0), 1 / (L.B + 1))), 4))
def gap(d, a, b, col='e'):
    a = np.asarray(a, bool); b = np.asarray(b, bool); x = d.copy()
    if col == 'raw': x['e'] = x.y - x.ask
    if a.sum() == 0 or b.sum() == 0: return dict(n_A=int(a.sum()), n_B=int(b.sum()), note='empty arm')
    cell = ['A' if i else ('B' if j else None) for i, j in zip(a, b)]
    pt, ci, bs = R.cellboot(x, cell, lambda S: R.mE(S, 'A') - R.mE(S, 'B'))
    xa, xb = d[a], d[b]
    return dict(n_A=int(a.sum()), n_B=int(b.sum()), games_A=int(xa.game.nunique()), games_B=int(xb.game.nunique()), dates_A=int(xa.legdate.nunique()), dates_B=int(xb.legdate.nunique()),
                mean_A_pp=L.pp(xa.e.mean() if col == 'e' else (xa.y - xa.ask).mean()), mean_B_pp=L.pp(xb.e.mean() if col == 'e' else (xb.y - xb.ask).mean()),
                gap_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided_gt0=round(float(max(np.mean(bs <= 0), 1 / (L.B + 1))), 4))
