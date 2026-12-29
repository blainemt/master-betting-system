#!/usr/bin/env python3
"""Exp 38: scout-2026-11-30-83 (Nash 2018 noisy-belief FLB; Qiu&Qiu 2026 horizon). PAPER / RESEARCH ONLY, read-only data.
PREREG (written before first run, 2026-11-30 ~14:15 PT):
 Data: research/mass_search/data/k_legs.parquet (one capture per side; NBA/NHL/NFL props+games, Nov 6-28 2026, tts 1-9h).
 Unit: ticker with BOTH sides quoted. p = yes_ask/(yes_ask+no_ask) (de-vig); noise proxy OR = yes_ask+no_ask-1 (overround, spread proxy);
   secondary proxies: quote_age_min, tts_h (horizon).
 Split: TRAIN day <= 2026-11-21, HOLDOUT day >= 2026-11-22 (chronological). Game-cluster bootstrap B=2000.
 M1: logistic y ~ a + b*L + c*L*z(OR) + d*z(OR), L=logit(p). Nash predicts c<0 (more noise -> flatter slope -> stronger FLB).
 M2: per side legs with ask>=0.80 (tail; max ask on disk 0.90): hit - ask - fee(0.07 a(1-a)) by OR tercile (terciles from TRAIN) and by tts bucket (<4h,4-6h,>=6h).
 PASS: holdout c has 95% CI excluding 0 with train sign, AND some holdout >=0.80 cell net of fee has CI>0.
 KILL (scout's): holdout interaction CI includes 0.
"""
import json, os, numpy as np, pandas as pd
from scipy.optimize import minimize
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(SL, '../..'))
K = pd.read_parquet(os.path.join(ROOT, 'research/mass_search/data/k_legs.parquet'))
Y = K[K.side == 'yes'].drop_duplicates('ticker').set_index('ticker'); N = K[K.side == 'no'].drop_duplicates('ticker').set_index('ticker')
T = Y.join(N[['ask']].rename(columns={'ask': 'no_ask'}), how='inner')
T['OR'] = (T.ask + T.no_ask - 1).round(4); T['p'] = T.ask / (T.ask + T.no_ask)
T = T[(T.OR > -0.05) & (T.OR < 0.5)].copy()
eps = 1e-4; T['L'] = np.log(np.clip(T.p, eps, 1-eps) / (1 - np.clip(T.p, eps, 1-eps)))
TR = T[T.day <= '2026-11-21']; HO = T[T.day >= '2026-11-22']
mu, sd = TR.OR.mean(), TR.OR.std()
def fit(D, zcol):
    z = ((D[zcol] - D[zcol+'_mu']) / D[zcol+'_sd']).values if False else D['_z'].values
    X = np.c_[np.ones(len(D)), D.L.values, D.L.values * z, z]; y = D.y.values.astype(float)
    f = lambda w: np.sum(np.logaddexp(0, X @ w) - y * (X @ w)); g = lambda w: X.T @ (1/(1+np.exp(-(X @ w))) - y)
    return minimize(f, np.array([0, 1, 0, 0.]), jac=g, method='BFGS').x
def m1(D, zser, B=400, seed=83):
    D = D.assign(_z=zser.loc[D.index].values); w = fit(D, None); games = D.game.unique(); r = np.random.default_rng(seed); idx = D.groupby('game').indices; bs = []
    for _ in range(B):
        s = np.concatenate([idx[g] for g in r.choice(games, len(games))]); bs.append(fit(D.iloc[s], None))
    bs = np.array(bs); q = lambda j: [round(float(np.percentile(bs[:, j], 2.5)), 4), round(float(np.percentile(bs[:, j], 97.5)), 4)]
    return dict(n=int(len(D)), games=int(len(games)), slope=round(float(w[1]), 4), slope_ci=q(1), inter=round(float(w[2]), 4), inter_ci=q(2))
def boot(v, cl, B=2000, seed=38):
    df = pd.DataFrame(dict(v=v, c=cl)).groupby('c')['v'].agg(['sum', 'count']); S, C = df['sum'].values, df['count'].values
    if len(S) < 3: return None
    r = np.random.default_rng(seed); o = np.sort([S[i].sum()/C[i].sum() for i in (r.integers(0, len(S), len(S)) for _ in range(B))])
    return [round(float(o[int(.025*B)])*100, 2), round(float(o[int(.975*B)])*100, 2)]
res = dict(exp='exp38_scout83', n_tickers=int(len(T)), train_n=int(len(TR)), holdout_n=int(len(HO)), OR_mean=round(float(mu), 4), OR_sd=round(float(sd), 4))
proxies = {'OR': (T.OR - mu)/sd, 'quote_age': (np.log1p(T.quote_age_min) - np.log1p(TR.quote_age_min).mean())/np.log1p(TR.quote_age_min).std(),
           'tts': (T.tts_h - TR.tts_h.mean())/TR.tts_h.std()}
res['M1'] = {k: dict(train=m1(TR, z), holdout=m1(HO, z)) for k, z in proxies.items()}
# M2 per-side tail
S = K.merge(T[['OR']], left_on='ticker', right_index=True)
S = S[S.ask >= 0.80].copy(); S['net'] = S.y - S.ask - 0.07*S.ask*(1-S.ask)
t1, t2 = np.percentile(S[S.day <= '2026-11-21'].OR, [33.33, 66.67]); S['ORt'] = np.where(S.OR <= t1, 'lo', np.where(S.OR <= t2, 'mid', 'hi'))
S['hz'] = pd.cut(S.tts_h, [0, 4, 6, 99], labels=['<4h', '4-6h', '>=6h']).astype(str)
res['M2_terciles'] = [round(float(t1), 4), round(float(t2), 4)]; out = {}
for per, D in [('train', S[S.day <= '2026-11-21']), ('holdout', S[S.day >= '2026-11-22'])]:
    o = {'all': dict(n=int(len(D)), net_pts=round(float(D.net.mean()*100), 2), ci=boot(D.net.values, D.game.values))}
    for col in ['ORt', 'hz', 'league']:
        for lab, g in D.groupby(col): o[f'{col}={lab}'] = dict(n=int(len(g)), games=int(g.game.nunique()), net_pts=round(float(g.net.mean()*100), 2), ci=boot(g.net.values, g.game.values))
    out[per] = o
res['M2'] = out
h = res['M1']['OR']; c_tr, c_ho, ci = h['train']['inter'], h['holdout']['inter'], h['holdout']['inter_ci']
sig_ho = ci[0] > 0 or ci[1] < 0
pos_cell = any(v['ci'] and v['ci'][0] > 0 for v in out['holdout'].values())
res['PASS'] = bool(sig_ho and np.sign(c_tr) == np.sign(c_ho) and pos_cell); res['KILL'] = bool(not sig_ho)
json.dump(res, open(os.path.join(SL, 'exp38_scout83_results.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))
