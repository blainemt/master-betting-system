#!/usr/bin/env python3
"""Exp 47b: split each Exp 47 factor/equation into (i) signal vs actual results and (ii) beats-the-Kalshi-price. PAPER / READ-ONLY, no network.
Same data, legs, split (TRAIN 11-06..11-19, TEST 11-20..11-30 = 10 days, TOO SHORT, exploratory) as exp47. Prereg (declared before computing):
 A(i) shared game factor vs results: (1) within-game residual correlation: mean over same-game leg pairs of (y_i-q_i)(y_j-q_j)/sqrt(q_i(1-q_i)q_j(1-q_j)),
      q = ask, game-cluster bootstrap B=2000 seed 4711, 95% CI, on TRAIN and TEST separately (assumption-light, no copula).
      (2) TEST miss-count log score gain per game, copula(rho_train) minus independence, game bootstrap 95% CI.
 A(ii) vs price: = exp47 bundle LL/Brier of copula vs product of asks (already computed; copied from exp47_results.json).
 B(i) calibration slope vs results: b in logit(p)=a+b*logit(ask), TRAIN game bootstrap B=500 seed 4712 95% CI (b<1 => asks over-extreme);
      b refit on TEST alone (descriptive).  B(ii) vs price: = exp47 TEST Brier/LL of B1/B2 vs raw ask (copied).
"""
import os, json, numpy as np, pandas as pd
import exp47_samegame_copula_calib as X
H = os.path.dirname(os.path.abspath(__file__))
M = X.load(); L = X.legs_A(M); Ltr, Lte = L[L.day <= X.SPLIT], L[L.day > X.SPLIT]; R47 = json.load(open(os.path.join(H, 'exp47_results.json')))
def pair_corr(D, seed=4711):
    per = []
    for gm, g in D.groupby('gm'):
        z = ((g.y - g.a) / np.sqrt(g.a * (1 - g.a))).values; n = len(z)
        if n < 2: continue
        s = (z.sum() ** 2 - (z ** 2).sum()) / 2; per.append((s, n * (n - 1) / 2))
    S = np.array(per); rng = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i, 0].sum() / S[i, 1].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)])
    return dict(mean_pair_corr=round(float(S[:, 0].sum() / S[:, 1].sum()), 4), ci95=[round(float(o[50]), 4), round(float(o[1949]), 4)], n_games=len(S))
OUT = {'A_i_pair_corr_train': pair_corr(Ltr), 'A_i_pair_corr_test': pair_corr(Lte),
       'A_i_pair_corr_test_nba': pair_corr(Lte[Lte.lg == 'nba']), 'A_i_pair_corr_test_nhl': pair_corr(Lte[Lte.lg == 'nhl']),
       'A_i_pair_corr_test_yes_only': pair_corr(Lte[Lte.side == 'yes'])}
rho = R47['A']['rho_train_ask']; gains = []
for gm, g in Lte.groupby('gm'):
    m = int((1 - g.y.values).sum()); fI, fC = X.miss_pmf(g.a.values, 0.0), X.miss_pmf(g.a.values, rho); gains.append(np.log(max(fC[m], 1e-300)) - np.log(max(fI[m], 1e-300)))
gains = np.array(gains); rng = np.random.default_rng(4711); o = np.sort([gains[rng.integers(0, len(gains), len(gains))].mean() for _ in range(2000)])
OUT['A_i_misscount_logscore_gain_test'] = dict(mean=round(float(gains.mean()), 4), ci95=[round(float(o[50]), 4), round(float(o[1949]), 4)], n_games=len(gains))
b = R47['A']['bundles_test']; OUT['A_ii_bundles_vs_ask_product'] = {k: b[k] for k in ('brier_PI_minus_PC', 'll_PI_minus_PC', 'calib_slope_PI', 'calib_slope_PC', 'C_improves_on_I_askmarg')}
S = []
for side in ('yes', 'no'):
    a = M.ask if side == 'yes' else (1 - M.bid).round(4); y = M.yv if side == 'yes' else 1 - M.yv; S.append(M.assign(side=side, a=a, y=y))
S = pd.concat(S); S = S[(S.a >= 0.50) & (S.a <= 0.99)].reset_index(drop=True); tr, te = S[S.day <= X.SPLIT], S[S.day > X.SPLIT]
def fitb(d): return X.fit_logit(np.c_[np.ones(len(d)), X.logit(d.a.values)], d.y.values)
gids = tr.gm.unique(); idx = {g: np.where(tr.gm.values == g)[0] for g in gids}; rng = np.random.default_rng(4712); bs = []
for _ in range(500):
    pick = rng.choice(gids, len(gids)); ii = np.concatenate([idx[g] for g in pick]); bs.append(fitb(tr.iloc[ii]))
bs = np.array(bs); w = fitb(tr); wt = fitb(te)
OUT['B_i_slope_train'] = dict(a=round(float(w[0]), 4), b=round(float(w[1]), 4), b_ci95=[round(float(np.percentile(bs[:, 1], 2.5)), 4), round(float(np.percentile(bs[:, 1], 97.5)), 4)],
                              a_ci95=[round(float(np.percentile(bs[:, 0], 2.5)), 4), round(float(np.percentile(bs[:, 0], 97.5)), 4)])
OUT['B_i_slope_test_descr'] = dict(a=round(float(wt[0]), 4), b=round(float(wt[1]), 4))
Bq = R47['B']; OUT['B_ii_vs_ask'] = {k: Bq[k] for k in ('brier_ask_minus_B1', 'll_ask_minus_B1', 'brier_ask_minus_B2', 'll_ask_minus_B2')}
json.dump(OUT, open(os.path.join(H, 'exp47b_results.json'), 'w'), indent=1); print(json.dumps(OUT, indent=1))
