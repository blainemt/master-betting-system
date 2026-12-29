"""Walk-forward empirical NFL margin/total distributions conditioned on the line (PREREG_ALT_DIST §1-2).

prob(market, selection, line, anchor, asof) -> P(selection wins at that strike); no pushes at half points,
integer strikes return P(win) (push excluded from the numerator, i.e. unconditional win probability).
  market 'SPREAD': anchor = home expected margin (+ = home favoured); selection 'home'/'away', line = signed
                   handicap of the selection (home -6.5 -> P(home margin > 6.5)).
  market 'TOTAL':  anchor = total line; selection 'over'/'under', line = strike.
"""
import functools
import math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / 'data' / 'raw' / 'nfl_games.csv'
VERSION = 'alt_dist-v1 (spread R0 residual-empirical, total Normal)'
# Frozen by PREREG_ALT_DIST §2 + A1 (research/nfl_factors/alt_select.json, 2015-24 mean strike log loss):
#   SPREAD N .5159 / R0 .51478 / R .51472 / K .5178 / K8 .5261 / B .5177 -> R0 (tie rule, simpler)
#   TOTAL  N .53180 / R0 .53158 / R .53163 / K .5366 / K8 .5454 / B .5347 -> N  (tie rule, simpler)
# Known limitation: residual engines put ~4% mass on margin == line for 3-point lines vs 11.6% realized.
ENGINE = {'SPREAD': 'R0', 'TOTAL': 'N'}
SUPPORT = np.arange(-80, 81)
TSUPPORT = np.arange(0, 131)


@functools.lru_cache(maxsize=1)
def games(path=str(CSV)):
    import pandas as pd
    g = pd.read_csv(path, low_memory=False, usecols=['season', 'gameday', 'spread_line', 'total_line', 'result', 'total'])
    return g.dropna(subset=['result', 'total']).reset_index(drop=True)


def window(asof, seasons=8):
    """Completed games before `asof` (ISO date): 8 prior seasons + current season to date."""
    g = games()
    season = int(asof[:4]) - (1 if int(asof[5:7]) < 3 else 0)
    return g[(g.gameday < asof) & (g.season >= season - seasons)]


def _ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _norm_pmf(mu, sd, support):
    c = np.array([_ncdf((k + .5 - mu) / sd) - _ncdf((k - .5 - mu) / sd) for k in support])
    return c / c.sum()


def kernel_pmf(lines, outcomes, x0, support, sd_tail, h=1.0, neff=400, tail=.03):
    lines = np.asarray(lines, float); outcomes = np.asarray(outcomes).round().astype(int)
    while True:
        w = np.exp(-(lines - x0) ** 2 / (2 * h * h))
        if w.sum() > 0 and w.sum() ** 2 / (w ** 2).sum() >= neff or h > 64: break
        h *= 2
    idx = outcomes - support[0]; ok = (idx >= 0) & (idx < len(support))
    pmf = np.bincount(idx[ok], weights=w[ok], minlength=len(support))
    pmf = pmf / pmf.sum()
    return (1 - tail) * pmf + tail * _norm_pmf(x0, sd_tail, support)


@functools.lru_cache(maxsize=4096)
def pmf(market, anchor, asof):
    """Discrete pmf over SUPPORT (home margin) or TSUPPORT (total) for engine ENGINE[market]."""
    w = window(asof)
    if market == 'SPREAD':
        s = w.spread_line.dropna(); m = w.result[s.index]
        return kernel_pmf(np.r_[s, -s], np.r_[m, -m], float(anchor), SUPPORT, 12.5)
    t = w.total_line.dropna(); y = w.total[t.index]
    return kernel_pmf(t, y, float(anchor), TSUPPORT, 13.0)


@functools.lru_cache(maxsize=64)
def residuals(market, asof):
    w = window(asof)
    if market == 'SPREAD':
        s = w.spread_line.dropna(); m = w.result[s.index]
        return np.sort(np.r_[m - s, s - m])
    t = w.total_line.dropna(); return np.sort((w.total[t.index] - t).values)


def _ecdf_gt(r, x): return 1 - np.searchsorted(r, x, side='right') / len(r)


def gt(market, anchor, x, asof, engine=None):
    """P(outcome > x) under the frozen engine (R0: residual ecdf; R: +-0.5 smoothed; N: Normal; K: kernel pmf)."""
    engine = engine or ENGINE[market]; anchor = float(anchor); x = float(x)
    if engine == 'K':
        sup = SUPPORT if market == 'SPREAD' else TSUPPORT
        return float(pmf(market, round(anchor * 2) / 2, asof)[sup > x].sum())
    r = residuals(market, asof)
    if engine == 'R':
        return float((_ecdf_gt(r, x - anchor - .5) + _ecdf_gt(r, x - anchor + .5)) / 2)
    if engine == 'R0':
        return float(_ecdf_gt(r, x - anchor))
    return 1 - _ncdf((x - anchor) / float(r.std()))


def prob(market, selection, line, anchor, asof, engine=None):
    """Win probability of `selection` at `line` (half-point strikes; integer strikes give the smoothed estimate)."""
    market = market.upper(); line = float(line)
    if market == 'SPREAD':
        if selection == 'home': return gt('SPREAD', anchor, -line, asof, engine)   # m + line > 0
        return 1 - gt('SPREAD', anchor, line, asof, engine)                         # m < line (half points)
    if market == 'TOTAL':
        p = gt('TOTAL', anchor, line, asof, engine)
        return p if selection == 'over' else 1 - p
    raise ValueError(market)


def sd(market, asof):
    return float(residuals(market, asof).std())


def implied_sd(strikes, probs, lo=.03, hi=.97, min_n=4):
    """Fit P(X > x) = 1 - Phi((x - mu)/sigma) by OLS of z = Phi^-1(1-p) on x. Returns (mu, sigma, n) or None."""
    from scipy.stats import norm
    x = np.asarray(strikes, float); p = np.asarray(probs, float)
    ok = (p >= lo) & (p <= hi)
    if ok.sum() < min_n: return None
    z = norm.ppf(1 - p[ok]); b, a = np.polyfit(x[ok], z, 1)
    if b <= 0: return None
    return float(-a / b), float(1 / b), int(ok.sum())
