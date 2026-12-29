#!/usr/bin/env python3
"""Exp 83 — Scout #123 (scout-2026-12-01-123): beta-transformed linear pool (BLP; Gneiting & Ranjan 2011,
arXiv 1106.1638) of p_model and devigged p_mkt vs logit blend vs market-only vs raw model.
PAPER ONLY. Read-only on data files. No network. (Named Exp 83 because exp82_idea118_* already exists, SL-2.)

FROZEN SPEC (written 2026-12-01 ~12:16 PT, before any OOS outcome was read for this experiment)
-----------------------------------------------------------------------------------------------
Data: identical to Exp 80 (exp80_scout113_selection_calib.load(): paper-trial leg_grades_*.json.gz, voids
dropped, joined to candidates for yes/no asks + event_id; p = model_p, m = ask/(yes_ask+no_ask), both clipped
[0.001,0.999]; cluster = game). Same chronological split: first round(0.6*n_days) graded days = TRAIN, rest OOS.
Methods (all parameters fit on TRAIN only by maximum likelihood, then frozen for OOS):
  RAW    q = p
  MKT    q = m                                   (market-only, no fitting; the edge benchmark)
  LOGIT  logit q = a + b1 logit p + b2 logit m    (logit blend / logistic stacking with intercept)
  LP     q = w p + (1-w) m, w in [0,1]           (linear pool, descriptive)
  BLP    q = BetaCDF(w p + (1-w) m; alpha, beta)  (Gneiting-Ranjan BLP)
  MKTCAL q = BetaCDF(m; alpha, beta)             (BLP with w=0: recalibrated market, NO model info; control that
                                                 separates "model adds info" from "market has a fixable bias")
Metrics on OOS: mean log loss, Brier, ECE (10 equal-width bins on q, weighted |mean y - mean q|), and tail
  reliability: legs with m < 0.15 and m > 0.85 (bins defined on p_mkt so every method is scored on the same legs);
  per bin: mean log loss per method, mean(y) - mean(q), and LL differences.
CIs: game-clustered percentile bootstrap, 2000 reps, seed 83 (resample OOS games with replacement).
Differences reported (negative = first method better): BLP-LOGIT, BLP-MKT, BLP-MKTCAL, LOGIT-MKT, BLP-RAW, MKTCAL-MKT.
By league (NBA/NHL/NFL): same global-fit params, OOS metrics and BLP-LOGIT / BLP-MKT diffs with CIs.
Mirror sensitivity: keep one side per (day, ticker) — the 'yes' side if present, else the single side present —
  refit all params on deduped TRAIN, re-evaluate on deduped OOS; same diffs.
FROZEN VERDICT RULE (primary = full sample, global fit):
  gain = LL(LOGIT) - LL(BLP) on OOS (positive = BLP better). tail_gain = in either tail bin, BLP-LOGIT LL diff
  CI upper < 0.
  KILL          iff (gain < 0.001 OR BLP-LOGIT CI covers 0) AND NOT tail_gain.
  LEAD          iff gain >= 0.001 AND BLP-LOGIT CI upper < 0.
  INCONCLUSIVE  otherwise (tail-only gain).
  Edge question (reported, not part of verdict): BLP-MKT CI upper < 0? and BLP-MKTCAL CI upper < 0 (model info
  beyond a recalibrated market)? If BLP beats MKT but not MKTCAL, the gain is market recalibration, not the model.
Known caveats in advance: ~19 days, one Nov window, props-heavy; Exp 80 already found p_model carries ~no info
beyond p_mkt (k~0.01), so the prior is that BLP ~ MKTCAL ~ MKT.
"""
import os, sys, json, math, hashlib, importlib.util
import numpy as np
from scipy.optimize import minimize
from scipy.stats import beta as Beta
from scipy.special import expit, logit

H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(H, 'exp83_scout123_results.json')
B, SEED = 2000, 83
spec = importlib.util.spec_from_file_location('exp80', os.path.join(H, 'exp80_scout113_selection_calib.py'))
e80 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e80)
EPS = 1e-6


def cl(q): return np.clip(q, EPS, 1 - EPS)
def llv(y, q): q = cl(q); return -(y * np.log(q) + (1 - y) * np.log(1 - q))


def fit(tr):
    y, p, m = tr['y'], tr['p'], tr['m']
    lp, lm = logit(p), logit(m)
    r = minimize(lambda t: llv(y, expit(t[0] + t[1] * lp + t[2] * lm)).mean(), [0, 0.5, 0.5], method='Nelder-Mead',
                 options=dict(xatol=1e-7, fatol=1e-10, maxiter=20000))
    lg = r.x
    r = minimize(lambda t: llv(y, expit(t[0]) * p + (1 - expit(t[0])) * m).mean(), [0.0], method='Nelder-Mead',
                 options=dict(xatol=1e-8, fatol=1e-12))
    w_lp = float(expit(r.x[0]))
    def blp_q(t, p, m):
        w = expit(t[0]); a, b = math.exp(t[1]), math.exp(t[2])
        return Beta.cdf(cl(w * p + (1 - w) * m), a, b)
    r = minimize(lambda t: llv(y, blp_q(t, p, m)).mean(), [0.0, 0.0, 0.0], method='Nelder-Mead',
                 options=dict(xatol=1e-7, fatol=1e-10, maxiter=20000))
    tb = r.x
    r = minimize(lambda t: llv(y, Beta.cdf(m, math.exp(t[0]), math.exp(t[1]))).mean(), [0.0, 0.0], method='Nelder-Mead',
                 options=dict(xatol=1e-7, fatol=1e-10, maxiter=20000))
    tc = r.x
    params = dict(logit=dict(a=float(lg[0]), b_model=float(lg[1]), b_mkt=float(lg[2])), lp=dict(w_model=w_lp),
                  blp=dict(w_model=float(expit(tb[0])), alpha=math.exp(tb[1]), beta=math.exp(tb[2])),
                  mktcal=dict(alpha=math.exp(tc[0]), beta=math.exp(tc[1])))
    def predict(d):
        p, m = d['p'], d['m']
        return dict(RAW=p, MKT=m, LOGIT=expit(lg[0] + lg[1] * logit(p) + lg[2] * logit(m)),
                    LP=w_lp * p + (1 - w_lp) * m, BLP=blp_q(tb, p, m),
                    MKTCAL=Beta.cdf(m, math.exp(tc[0]), math.exp(tc[1])))
    return params, predict


def ece(y, q, nb=10):
    b = np.minimum((q * nb).astype(int), nb - 1); s = 0.0
    for k in range(nb):
        i = b == k
        if i.any(): s += i.sum() * abs(y[i].mean() - q[i].mean())
    return s / len(y)


DIFFS = [('BLP', 'LOGIT'), ('BLP', 'MKT'), ('BLP', 'MKTCAL'), ('LOGIT', 'MKT'), ('BLP', 'RAW'), ('MKTCAL', 'MKT'), ('LP', 'MKT')]


def evaluate(d, Q, rng, mask=None):
    """LL/Brier/ECE per method + clustered-bootstrap CIs on LL diffs (and Brier diff BLP-LOGIT, BLP-MKT)."""
    if mask is None: mask = np.ones(len(d['y']), bool)
    y = d['y'][mask]; g = d['g'][mask]
    if len(y) == 0: return dict(n_legs=0)
    ug, gi = np.unique(g, return_inverse=True); G = len(ug)
    W = rng.multinomial(G, np.ones(G) / G, size=B).astype(float)  # B x G game weights
    cnt = np.bincount(gi, minlength=G).astype(float); wn = W @ cnt
    out = dict(n_legs=int(len(y)), n_games=int(G), mean_y=round(float(y.mean()), 5), methods={}, diffs={})
    L, Br = {}, {}
    for k, q in Q.items():
        q = q[mask]; L[k] = llv(y, q); Br[k] = (y - q) ** 2
        out['methods'][k] = dict(ll=round(float(L[k].mean()), 5), brier=round(float(Br[k].mean()), 5),
                                 ece=round(ece(y, q), 5), mean_q=round(float(q.mean()), 5),
                                 y_minus_q=round(float(y.mean() - q.mean()), 5))
    def ci(v):
        pt = v.mean(); s = W @ np.bincount(gi, weights=v, minlength=G) / wn
        lo, hi = np.percentile(s, [2.5, 97.5])
        return dict(point=round(float(pt), 6), lo=round(float(lo), 6), hi=round(float(hi), 6))
    for a, b in DIFFS:
        out['diffs'][f'll_{a}-{b}'] = ci(L[a] - L[b])
    out['diffs']['brier_BLP-LOGIT'] = ci(Br['BLP'] - Br['LOGIT']); out['diffs']['brier_BLP-MKT'] = ci(Br['BLP'] - Br['MKT'])
    return out


def arr(rows):
    return dict(y=np.array([r['y'] for r in rows], float), p=np.array([r['p'] for r in rows]),
                m=np.array([r['m'] for r in rows]), g=np.array([r['game'] for r in rows]),
                lg=np.array([str(r['league']) for r in rows]))


def run(tr_rows, oo_rows, rng, by_league=True):
    tr, oo = arr(tr_rows), arr(oo_rows)
    params, predict = fit(tr)
    Q = predict(oo); Qtr = predict(tr)
    res = dict(n_train=len(tr_rows), n_oos=len(oo_rows), params=params,
               train_ll={k: round(float(llv(tr['y'], v).mean()), 5) for k, v in Qtr.items()},
               oos_all=evaluate(oo, Q, rng),
               oos_tail_lo=evaluate(oo, Q, rng, oo['m'] < 0.15), oos_tail_hi=evaluate(oo, Q, rng, oo['m'] > 0.85))
    if by_league:
        res['oos_by_league'] = {L: evaluate(oo, Q, rng, oo['lg'] == L) for L in sorted(set(oo['lg']))}
    return res


def dedup(rows):
    keep = {}
    for r in rows:
        k = (r['day'], r['ticker'])
        if k not in keep or (r['side'] == 'yes' and keep[k]['side'] != 'yes'): keep[k] = r
    return list(keep.values())


def main():
    me = open(__file__, 'rb').read()
    # need ticker/side for mirror dedup: wrap exp80 row builder by re-reading (load() drops them) -> patch dict()
    rows, src = load_with_ids()
    days = sorted({r['day'] for r in rows}); ntr = round(0.6 * len(days))
    trd = set(days[:ntr]); tr = [r for r in rows if r['day'] in trd]; oo = [r for r in rows if r['day'] not in trd]
    rng = np.random.default_rng(SEED)
    res = dict(experiment='Exp 83', hypothesis='scout-2026-12-01-123', script_sha256=hashlib.sha256(me).hexdigest(),
               n_legs=len(rows), n_days=len(days), train_days=sorted(trd), oos_days=sorted(set(days) - trd), source=src)
    res['primary'] = run(tr, oo, rng)
    trd_, ood_ = dedup(tr), dedup(oo)
    res['mirror_dedup'] = run(trd_, ood_, rng, by_league=True)
    P = res['primary']; d = P['oos_all']['diffs']['ll_BLP-LOGIT']
    gain = -d['point']; covers = d['lo'] <= 0 <= d['hi']
    tail = any(P[t].get('diffs', {}).get('ll_BLP-LOGIT', {}).get('hi', 1) < 0 for t in ('oos_tail_lo', 'oos_tail_hi'))
    if (gain < 0.001 or covers) and not tail: v = 'KILL'
    elif gain >= 0.001 and d['hi'] < 0: v = 'LEAD'
    else: v = 'INCONCLUSIVE'
    D = P['oos_all']['diffs']
    res['verdict'] = dict(gain_blp_vs_logit=round(gain, 6), ci_covers_0=covers, tail_gain=tail, verdict=v,
                          edge_blp_beats_mkt=D['ll_BLP-MKT']['hi'] < 0, edge_blp_beats_mktcal=D['ll_BLP-MKTCAL']['hi'] < 0,
                          logit_beats_mkt=D['ll_LOGIT-MKT']['hi'] < 0, mktcal_beats_mkt=D['ll_MKTCAL-MKT']['hi'] < 0)
    json.dump(res, open(OUT, 'w'), indent=1, default=str)
    s = {k: res[k] for k in ('n_legs', 'n_days', 'train_days', 'oos_days', 'script_sha256', 'verdict')}
    print(json.dumps(s, indent=1))


def load_with_ids():
    # exp80.load builds dict(day=..., ...) per row without ticker/side; re-implement minimal join for ids
    import glob, gzip, re
    rows, src = [], {}
    for d in sorted(os.listdir(e80.DAYS)):
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', d): continue
        lg = sorted(glob.glob(os.path.join(e80.DAYS, d, 'leg_grades_*.json.gz')))
        if not lg: continue
        cpath = os.path.join(e80.DAYS, d, 'candidates.json.gz')
        if not os.path.exists(cpath): cpath = os.path.join(e80.DAYS, d, 'candidates.json')
        cand = {(c['ticker'], c['side']): c for c in e80.load_json(cpath).get('candidates_included', [])}
        g = e80.load_json(lg[-1]); n = 0
        for r in g:
            if r.get('grade') not in ('win', 'loss') or r.get('model_p') is None or r.get('ask') is None: continue
            c = cand.get((r['ticker'], r['side'])); ask = float(r['ask']); pm = ask; ev = None
            if c:
                ya, na = c.get('yes_ask'), c.get('no_ask')
                if ya is not None and na is not None and (ya + na) > 0: pm = ask / (ya + na)
                ev = c.get('event_id')
            seg = r['ticker'].split('-')[1] if '-' in r['ticker'] else r['ticker']
            rows.append(dict(day=d, game=f"{d}|{ev if ev else seg}", y=1 if r['grade'] == 'win' else 0,
                             p=e80.clip(float(r['model_p'])), m=e80.clip(pm), league=r.get('league'),
                             ticker=r['ticker'], side=r['side'])); n += 1
        src[d] = dict(file=os.path.relpath(lg[-1], e80.ROOT), n=n)
    return rows, src


if __name__ == '__main__':
    main()
