#!/usr/bin/env python3
"""Strategy Lab Exp 15 (IDEA-2026-11-29-35): NHL de-vig calibration layer. RESEARCH ONLY; the live model is untouched.
Frozen coefficients from exp13_idea31_results.json by_sport.nhl.devig_only_coef (fit on dates <= Nov 20): a = 1.1908, c = -0.1406.
fitted_p = sigmoid(a*logit(p_dv) + c). Universe = Exp 13 NHL (paper-trial two-sided PROP favourites with model_p; train 2,152 / test 1,524).
Test half Nov 21-27: bucket the favourites by fitted_p - raw ask (>= 1 / 2 / 3 pts, the complement, and all), and score hit - raw ask.
Game-clustered and night-clustered bootstrap (2,000 draws). Log loss of fitted_p vs raw de-vig and vs raw ask.
Refit a,c on NHL <= Nov 27 with a cluster sandwich SE, for the forward prereg. NOTE: Nov 21-27 is the same split that produced
a = 1.19, so it is NOT new confirmation of a > 1."""
import json, os, sys
import numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, SL)
from exp11_idea32_under import load
EPS = 1e-4
clip = lambda p: np.clip(np.asarray(p, float), EPS, 1 - EPS)
logit = lambda p: np.log(clip(p) / (1 - clip(p)))
sig = lambda z: 1 / (1 + np.exp(-z))
def boot(v, cl, B=2000, seed=15):
    v = np.asarray(v, float); u, inv = np.unique(np.asarray(cl), return_inverse=True)
    if len(u) < 2: return None
    S = np.bincount(inv, v); N = np.bincount(inv).astype(float); idx = np.random.default_rng(seed).integers(0, len(u), (B, len(u)))
    r = np.sort(S[idx].sum(1) / N[idx].sum(1)); return [round(float(r[int(.025 * B)]), 5), round(float(r[int(.975 * B)]), 5)]
def ll_row(p, y): p = clip(p); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def fit(X, y, cl):
    w = np.zeros(X.shape[1])
    for _ in range(100):
        p = sig(X @ w); H = X.T @ (X * (p * (1 - p))[:, None]); st = np.linalg.solve(H, X.T @ (y - p)); w += st
        if np.max(np.abs(st)) < 1e-10: break
    p = sig(X @ w); s = pd.DataFrame(X * (y - p)[:, None]); s['c'] = cl; S = s.groupby('c').sum().values
    Hi = np.linalg.inv(H); V = Hi @ (S.T @ S) @ Hi; G = S.shape[0]; V *= G / (G - 1) * (len(y) - 1) / (len(y) - X.shape[1])
    return w, np.sqrt(np.diag(V)), G
E13 = json.load(open(os.path.join(SL, 'exp13_idea31_results.json')))['by_sport']['nhl']
A, C = E13['devig_only_coef']['a'], E13['devig_only_coef']['c']
K, _ = load(); K = K[K.model.notna() & (K.sport == 'nhl')].copy()
K['fitted'] = sig(A * logit(K.p_dv.values) + C); K['edge'] = K.fitted - K.ask; K['hs'] = (K.yes_ask + K.no_ask - 1) / 2
tr, te = K[K.date <= '2026-11-20'], K[K.date > '2026-11-20']
res = dict(research_only=True, exp='Exp 15', idea='IDEA-2026-11-29-35', frozen=dict(a=A, c=C, source='exp13_idea31_results.json by_sport.nhl.devig_only_coef (fit <= Nov 20)'),
           n_train=int(len(tr)), n_test=int(len(te)), games_train=int(tr.gk.nunique()), games_test=int(te.gk.nunique()), nights_test=int(te.date.nunique()),
           caveat='Nov 21-27 is the same split that produced a=1.19 in Exp 13 (out of sample for the fit, but it is the evidence the idea came from); not a new confirmation.')
y = te.hit.values.astype(float)
ll = {k: float(ll_row(p, y).mean()) for k, p in (('fitted', te.fitted.values), ('devig_raw', te.p_dv.values), ('ask_raw', te.ask.values))}
res['test_logloss'] = {k: round(v, 5) for k, v in ll.items()}
for ref in ('devig_raw', 'ask_raw'):
    d = ll_row(te.fitted.values, y) - ll_row(te[{'devig_raw': 'p_dv', 'ask_raw': 'ask'}[ref]].values, y)
    res[f'fitted_minus_{ref}'] = dict(logloss=round(float(d.mean()), 5), ci_game=boot(d, te.gk), ci_night=boot(d, te.date))
e13 = E13['test_overall']
res['exp13_consistency'] = dict(exp13_devig_fit_ll=e13['devig_fit']['logloss'], exp15_fitted_ll=res['test_logloss']['fitted'],
                                exp13_devig_raw_ll=e13['devig_raw']['logloss'], exp13_ask_raw_ll=e13['ask_raw']['logloss'],
                                match_within_1e4=bool(abs(e13['devig_fit']['logloss'] - res['test_logloss']['fitted']) < 1e-4 and abs(e13['devig_raw']['logloss'] - res['test_logloss']['devig_raw']) < 1e-4 and abs(e13['ask_raw']['logloss'] - res['test_logloss']['ask_raw']) < 1e-4))
res['test_edge_distribution_pts'] = dict(min=round(float(te.edge.min() * 100), 2), p25=round(float(te.edge.quantile(.25) * 100), 2), median=round(float(te.edge.median() * 100), 2),
                                         p75=round(float(te.edge.quantile(.75) * 100), 2), p95=round(float(te.edge.quantile(.95) * 100), 2), max=round(float(te.edge.max() * 100), 2))
def bucket(Y, name):
    if len(Y) == 0: return dict(n=0)
    d = Y.hit - Y.ask
    return dict(n=int(len(Y)), n_games=int(Y.gk.nunique()), n_nights=int(Y.date.nunique()), hit=round(float(Y.hit.mean()), 4), mean_ask=round(float(Y.ask.mean()), 4),
                mean_fitted=round(float(Y.fitted.mean()), 4), mean_p_dv=round(float(Y.p_dv.mean()), 4),
                hit_minus_ask=round(float(d.mean()), 4), ci_game=boot(d, Y.gk) if len(Y) > 2 else None, ci_night=boot(d, Y.date) if len(Y) > 2 else None,
                mean_half_spread=round(float(Y.hs.mean()), 4))
for half, Z in (('test_11-21_27', te), ('train_le_11-20_in_sample', tr)):
    res[f'buckets_{half}'] = {'all_favs': bucket(Z, 'all'), 'edge_ge_1pt': bucket(Z[Z.edge >= .01], ''), 'edge_ge_2pt': bucket(Z[Z.edge >= .02], ''),
                              'edge_ge_3pt': bucket(Z[Z.edge >= .03], ''), 'edge_lt_1pt_complement': bucket(Z[Z.edge < .01], ''), 'edge_gt_0': bucket(Z[Z.edge > 0], '')}
X = np.column_stack([logit(K.p_dv.values), np.ones(len(K))]); w, se, G = fit(X, K.hit.values.astype(float), K.gk.values)
res['refit_le_11-27'] = dict(n=int(len(K)), games=int(G), nights=int(K.date.nunique()), a=round(float(w[0]), 4), c=round(float(w[1]), 4), se_cluster_a=round(float(se[0]), 4), se_cluster_c=round(float(se[1]), 4),
                             a_ci95=[round(float(w[0] - 1.96 * se[0]), 4), round(float(w[0] + 1.96 * se[0]), 4)], z_a_vs_1=round(float((w[0] - 1) / se[0]), 3),
                             a_ci_excludes_1=bool(w[0] - 1.96 * se[0] > 1))
Xt = np.column_stack([logit(tr.p_dv.values), np.ones(len(tr))]); w2, se2, G2 = fit(Xt, tr.hit.values.astype(float), tr.gk.values)
res['refit_le_11-20_check'] = dict(a=round(float(w2[0]), 4), c=round(float(w2[1]), 4), se_cluster_a=round(float(se2[0]), 4), a_ci95=[round(float(w2[0] - 1.96 * se2[0]), 4), round(float(w2[0] + 1.96 * se2[0]), 4)])
fr = sig(w[0] * logit(K.p_dv.values) + w[1]) - K.ask.values
res['refit_bucket_counts_le_11-27_in_sample_counts_only'] = {lab: dict(n=int((fr >= t).sum()), per_night=round(float((fr >= t).sum() / K.date.nunique()), 1)) for lab, t in (('ge_1pt', .01), ('ge_2pt', .02), ('ge_3pt', .03))}
res['frozen_bucket_counts_all_nights'] = {lab: dict(n=int((K.edge >= t).sum()), per_night=round(float((K.edge >= t).sum() / K.date.nunique()), 1)) for lab, t in (('ge_1pt', .01), ('ge_2pt', .02), ('ge_3pt', .03))}
res['note_edge_gt_0'] = 'edge_gt_0 bucket is NOT in the spec; added as a descriptive row; do not treat as a test'
json.dump(res, open(os.path.join(SL, 'exp15_idea35_results.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))
