"""NCAAB market-anchored leg probability (promoted 2026-12-08 after OOS pass; PREREG 04dd07f8e).

Why: the CBB shadow model's game-line means carry ~no information beyond the market line (fit weight on model mean: totals 0.10, spreads 0.00 on 2024-26),
and its p ran too high on deep rungs (Dec 8: Bucknell@UMBC overs model .96-.97, p_cal .988; market-anchored .88-.91). This caps p_cal at the market-anchored p.

p_anchor(side) uses a normal centred on  line + w*(model_mean - line)  with fitted sd. p_cal := min(p_cal, p_anchor). It can only LOWER p_cal, never raise it.
Line = Kalshi-implied median from the same game's ladder mids (tested live, Dec 3-8) else the sportsbook line attached by cbbpool (DK; tested as closing lines historically).
Kill switch: env NCAAB_MKT_ANCHOR=0 disables (default on). Params: research/cbb/market_anchor_params.json.
Evidence: research/model_continuous/ncaab_miss_fixes_2026-12-08/REPORT.md.
"""
import json, math, os
from pathlib import Path
import numpy as np
from scipy.stats import norm

ENV = 'NCAAB_MKT_ANCHOR'
_PARAMS = json.load(open(Path(__file__).with_name('market_anchor_params.json')))


def enabled():
    return os.environ.get(ENV, '1') != '0'


def _gt(mean, sd, X, ties=False):
    b = math.floor(X) + .5
    p = float(norm.sf((b - mean) / sd))
    if ties:
        z = float(norm.cdf((.5 - mean) / sd) - norm.cdf((-.5 - mean) / sd))
        p = (p - z * (b < 0)) / (1 - z)
    return min(max(p, 1e-6), 1 - 1e-6)


def _mid(c):
    yb, ya = c.get('yes_bid'), c.get('yes_ask')
    if yb is None or ya is None or not (0 < yb <= ya < 1):
        return None
    return (yb + ya) / 2.0


def _cross(pts):
    """x where P(>x) crosses .5, from (x, p) points (p decreasing in x)."""
    pts = sorted(pts)
    for i in range(len(pts) - 1):
        (x0, p0), (x1, p1) = pts[i], pts[i + 1]
        if p0 >= .5 >= p1 and p0 > p1:
            return x0 + (p0 - .5) / (p0 - p1) * (x1 - x0)
    return None


def implied_lines(C):
    """{game: dict(total, home_margin, src_total, src_margin)} from pool legs C (list of cbbpool dicts)."""
    by = {}
    for c in C:
        if c.get('bet_side') != 'yes':
            continue
        g = str(c['game']); d = by.setdefault(g, dict(tot=[], mar=[], book_total=None, book_home_spread=None))
        d['book_total'] = c.get('book_total') if c.get('book_total') is not None else d['book_total']
        d['book_home_spread'] = c.get('book_home_spread') if c.get('book_home_spread') is not None else d['book_home_spread']
        m = _mid(c)
        if m is None or c.get('X') is None and c.get('mkt') != 'ML':
            continue
        if c.get('mkt') == 'TOTAL':
            d['tot'].append((float(c['X']), m))
        elif c.get('mkt') == 'SPREAD':
            d['mar'].append((float(c['X']), m) if c.get('side') == 'home' else (-float(c['X']), 1 - m))
        elif c.get('mkt') == 'ML':
            d['mar'].append((0.0, m if c.get('side') == 'home' else 1 - m))
    out = {}
    for g, d in by.items():
        t = _cross(d['tot']) if len(d['tot']) >= 2 else None; ts = 'kalshi_implied'
        if t is None and d['book_total'] is not None:
            t, ts = float(d['book_total']), 'book'
        mm = _cross(d['mar']) if len(d['mar']) >= 2 else None; ms = 'kalshi_implied'
        if mm is None and d['book_home_spread'] is not None:
            mm, ms = -float(d['book_home_spread']), 'book'
        out[g] = dict(total=t, home_margin=mm, src_total=ts if t is not None else None, src_margin=ms if mm is not None else None)
    return out


def anchored_side_p(mkt, X, side, bet_side, line_total=None, line_home_margin=None, model_p=None):
    """p of the bet side under the market-anchored distribution, or None if no line. side: 'over' or 'home'/'away'."""
    P = _PARAMS
    if mkt == 'TOTAL':
        if line_total is None:
            return None
        w, sd = P['total']['w'], P['total']['sd']
        mean_model = line_total
        if model_p is not None and w > 0:
            py = model_p if bet_side == 'yes' else 1 - model_p
            py = min(max(py, 1e-3), 1 - 1e-3)
            mean_model = (math.floor(float(X)) + .5) - P['total']['model_sd_assumed'] * norm.ppf(1 - py)
        mu = line_total + w * (mean_model - line_total)
        py = _gt(mu, sd, float(X), False)
    elif mkt == 'SPREAD':
        if line_home_margin is None:
            return None
        w, sd = P['spread']['w'], P['spread']['sd']
        line = line_home_margin if side == 'home' else -line_home_margin
        mean_model = line
        if model_p is not None and w > 0:
            py = model_p if bet_side == 'yes' else 1 - model_p
            py = min(max(py, 1e-3), 1 - 1e-3)
            mean_model = (math.floor(float(X)) + .5) - P['spread']['model_sd_assumed'] * norm.ppf(1 - py)
        mu = line + w * (mean_model - line)
        py = _gt(mu, sd, float(X), True)
    else:
        return None
    return py if bet_side == 'yes' else 1 - py


def apply(C):
    """In place: p_cal := min(p_cal, anchored p) for TOTAL/SPREAD legs. Returns stats. No-op when NCAAB_MKT_ANCHOR=0."""
    st = dict(enabled=enabled(), legs=len(C), anchored=0, lowered=0, no_line=0)
    if not enabled():
        return st
    L = implied_lines(C)
    for c in C:
        if c.get('mkt') not in ('TOTAL', 'SPREAD') or c.get('p_cal') is None:
            continue
        ln = L.get(str(c['game']), {})
        pa = anchored_side_p(c['mkt'], c.get('X'), c.get('side'), c.get('bet_side'), ln.get('total'), ln.get('home_margin'), c.get('model_p'))
        if pa is None:
            st['no_line'] += 1
            continue
        c['p_cal_preanchor'] = c['p_cal']; c['p_mkt_anchor'] = pa
        c['mkt_anchor_src'] = ln.get('src_total') if c['mkt'] == 'TOTAL' else ln.get('src_margin')
        st['anchored'] += 1
        if pa < c['p_cal']:
            c['p_cal'] = pa; c['p_cal_use_anchor'] = True; st['lowered'] += 1
    return st
