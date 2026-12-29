#!/usr/bin/env python3
"""Strategy Lab Exp 17 (IDEA-2026-11-29-36): train on MARKET ERROR. RESEARCH / PAPER ONLY (engine, live model, daemons untouched).
Frozen before scoring (2026-11-29 cycle 7):
Universe = Exp 10/11/13 favourite-side two-sided props (exp11_idea32_under.load), paper-trial leg_grades Nov 6-27, build-snapshot asks.
Model: p = sigmoid(logit(p_dv) [fixed offset] + c + X_block @ w). Baseline 'offset-only' = intercept c only.
Train <= 2026-11-20, test 2026-11-21..27; late half = 2026-11-24..27.
Blocks (only features known at the build snapshot; external blocks needing collection are NOT tested here):
  B1 model    : logit(model_p) - logit(p_dv)  (rows with model_p; check, prior ~0)
  B2 rung     : is_alt, |logit(yes_dv rung) - logit(yes_dv main rung of same ladder)| (0 + no_main flag if ladder lacks main)
  B3 vig      : overround - 1
  B4 side     : is_under (chosen side = 'Less'/NO)
  B5 market   : one-hot market (categories with < 150 train rows pooled)
Sports: ALL (with sport dummies in the baseline), nba, nhl, nfl.
Pass (per IDEA-36): test LL(block) - LL(offset-only) CI < 0 (game-clustered bootstrap) AND legs flagged (fitted p - ask >= 0.01)
  have hit - ask >= +1 pt. Kill a block if its late-half LL CI crosses 0. 4 sports x 5 blocks = 20 tests: no multiplicity correction
  is applied, so a single marginal pass is a lead only."""
import json, os, sys
import numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, SL)
from exp11_idea32_under import load
EPS = 1e-4
clip = lambda p: np.clip(np.asarray(p, float), EPS, 1 - EPS)
logit = lambda p: np.log(clip(p) / (1 - clip(p)))
sig = lambda z: 1 / (1 + np.exp(-z))
def fit(X, y, off, ridge=1e-6, iters=200):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = sig(off + X @ w); W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1]); g = X.T @ (y - p) - ridge * w
        s = np.linalg.solve(H, g); w += s
        if np.max(np.abs(s)) < 1e-10: break
    return w
def llr(p, y): p = clip(p); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def boot(d, cl, B=2000, seed=17):
    df = pd.DataFrame(dict(d=d, c=cl)).groupby('c')['d'].agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values
    if len(S) < 3: return None
    r = np.random.default_rng(seed); o = np.sort([S[i].sum() / N[i].sum() for i in (r.integers(0, len(S), len(S)) for _ in range(B))])
    return [round(float(o[int(.025 * B)]), 5), round(float(o[int(.975 * B)]), 5)]
K, _ = load()
K['is_under'] = (K.side == 'no').astype(float)
K['is_alt'] = (K.mtype == 'alt').astype(float)
K['ladder'] = K.date + '|' + K.ticker.str.rsplit('-', n=1).str[0]
K['yes_dv'] = K.yes_ask / (K.yes_ask + K.no_ask)
main = K[K.mtype == 'main'].groupby('ladder').yes_dv.first()
K['main_dv'] = K.ladder.map(main)
K['no_main'] = K.main_dv.isna().astype(float)
K['rung_dist'] = np.where(K.no_main == 1, 0.0, np.abs(logit(K.yes_dv.values) - logit(K.main_dv.fillna(.5).values)))
K['vig'] = K.overround - 1
K['mdis'] = np.where(K.model.notna(), logit(K.model.fillna(.5).astype(float).values) - logit(K.p_dv.values), np.nan)
TR_END, LATE = '2026-11-20', '2026-11-24'
def block_cols(name, tr, D):
    if name == 'B1_model': return ['mdis']
    if name == 'B2_rung': return ['is_alt', 'rung_dist', 'no_main']
    if name == 'B3_vig': return ['vig']
    if name == 'B4_side': return ['is_under']
    if name == 'B5_market':
        vc = tr.market.value_counts(); keep = [m for m in vc.index if vc[m] >= 150][1:]  # drop most common as reference
        cols = []
        for m in keep:
            c = 'mk_' + m.split(':')[1]; D[c] = (D.market == m).astype(float); cols.append(c)
        return cols
res = dict(paper_only=True, exp='Exp 17', idea='IDEA-2026-11-29-36', n=int(len(K)), train='<=' + TR_END, test='2026-11-21..27', late='2026-11-24..27', by_sport={})
for sp in ['ALL', 'nba', 'nhl', 'nfl']:
    D0 = (K if sp == 'ALL' else K[K.sport == sp]).copy()
    if sp == 'ALL':
        for s in ['nhl', 'nfl']: D0['sp_' + s] = (D0.sport == s).astype(float)
    base_cols = ['sp_nhl', 'sp_nfl'] if sp == 'ALL' else []
    out = {}
    for b in ['B1_model', 'B2_rung', 'B3_vig', 'B4_side', 'B5_market']:
        D = D0[D0.mdis.notna()].copy() if b == 'B1_model' else D0.copy()
        tr0 = D[D.date <= TR_END]
        cols = block_cols(b, tr0, D)
        tr, te = D[D.date <= TR_END], D[D.date > TR_END]
        if len(tr) < 200 or len(te) < 100 or not cols: out[b] = dict(skipped=True, n_tr=int(len(tr)), n_te=int(len(te))); continue
        def M(df, cs): return np.column_stack([df[c].values for c in cs] + [np.ones(len(df))])
        ytr, yte = tr.hit.values.astype(float), te.hit.values.astype(float)
        offtr, offte = logit(tr.p_dv.values), logit(te.p_dv.values)
        w0 = fit(M(tr, base_cols), ytr, offtr); p0 = sig(offte + M(te, base_cols) @ w0)
        w1 = fit(M(tr, base_cols + cols), ytr, offtr); p1 = sig(offte + M(te, base_cols + cols) @ w1)
        d = llr(p1, yte) - llr(p0, yte); dv = llr(p1, yte) - llr(te.p_dv.values, yte); dask = llr(p1, yte) - llr(te.ask.values, yte)
        late = (te.date >= LATE).values
        flag = (p1 - te.ask.values) >= 0.01
        hm = (yte - te.ask.values) * 100
        out[b] = dict(cols=cols, coef=dict(zip(cols + ['c'], [round(float(x), 4) for x in w1[len(base_cols):]] if not base_cols else [round(float(x), 4) for x in list(w1[len(base_cols):-1]) + [w1[-1]]])),
                      n_tr=int(len(tr)), n_te=int(len(te)), games_te=int(te.gk.nunique()),
                      ll_block_minus_offset=round(float(d.mean()), 5), ci=boot(d, te.gk.values),
                      ll_block_minus_devig=round(float(dv.mean()), 5), ci_devig=boot(dv, te.gk.values),
                      ll_block_minus_ask=round(float(dask.mean()), 5), ci_ask=boot(dask, te.gk.values),
                      late_n=int(late.sum()), late_ll_block_minus_offset=round(float(d[late].mean()), 5) if late.any() else None, late_ci=boot(d[late], te.gk.values[late]) if late.any() else None,
                      flagged_n=int(flag.sum()), flagged_games=int(te.gk[flag].nunique()), flagged_hit_minus_ask_pts=round(float(hm[flag].mean()), 2) if flag.any() else None,
                      flagged_ci=[round(x * 100, 2) for x in boot(hm[flag] / 100, te.gk.values[flag])] if flag.sum() > 5 and te.gk[flag].nunique() >= 3 else None,
                      all_hit_minus_ask_pts=round(float(hm.mean()), 2))
        r = out[b]; ci = r['ci']; lci = r['late_ci']
        r['verdict'] = ('PASS' if ci and ci[1] < 0 and r['flagged_hit_minus_ask_pts'] is not None and r['flagged_hit_minus_ask_pts'] >= 1 and lci and lci[1] < 0
                        else 'KILL' if (lci is None or lci[1] >= 0) else 'NOT SUPPORTED')
    res['by_sport'][sp] = out
json.dump(res, open(os.path.join(SL, 'exp17_idea36_results.json'), 'w'), indent=1)
for sp, o in res['by_sport'].items():
    for b, r in o.items():
        if r.get('skipped'): print(sp, b, 'skipped', r); continue
        print(sp, b, r['verdict'], 'dLL', r['ll_block_minus_offset'], r['ci'], 'late', r['late_ll_block_minus_offset'], r['late_ci'], '| vs devig', r['ll_block_minus_devig'], r['ci_devig'], '| vs ask', r['ll_block_minus_ask'], '| flag n', r['flagged_n'], r['flagged_games'], 'h-a', r['flagged_hit_minus_ask_pts'], r['flagged_ci'], 'coef', r['coef'])
