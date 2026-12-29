#!/usr/bin/env python3
"""Strategy Lab Exp 13 (IDEA-2026-11-29-31): market-anchored blend, RESEARCH ONLY (engine/live model untouched; nothing applied).
Universe = Exp 10/11 favourite-side two-sided props with model_p (paper-trial leg_grades, Nov 6-27).
Fit per sport on days <= Nov 20: p = sigmoid(a*logit(devig) + b*logit(model) + c); nested: devig-only (b=0), model-only (a=0).
Newton-Raphson MLE; game-clustered sandwich SE; likelihood-ratio test of b=0. Score on Nov 21-27 vs raw de-vig, raw model,
raw ask (the price we pay). Game-clustered bootstrap CIs on per-row loss differences. Probabilities clipped to [1e-4, 1-1e-4]."""
import json, os, sys, collections
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab'); sys.path.insert(0, SL)
from exp11_idea32_under import load
EPS = 1e-4
clip = lambda p: np.clip(np.asarray(p, float), EPS, 1 - EPS)
logit = lambda p: np.log(clip(p) / (1 - clip(p)))
sig = lambda z: 1 / (1 + np.exp(-z))
def fit(X, y, iters=100):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = sig(X @ w); W = p * (1 - p); H = X.T @ (X * W[:, None]) + 1e-9 * np.eye(X.shape[1]); g = X.T @ (y - p)
        step = np.linalg.solve(H, g); w += step
        if np.max(np.abs(step)) < 1e-10: break
    p = clip(sig(X @ w)); ll = float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return w, ll, H
def cluster_se(X, y, w, H, cl):
    p = sig(X @ w); s = X * (y - p)[:, None]
    df = pd.DataFrame(s); df['c'] = cl; S = df.groupby('c').sum().values
    Hi = np.linalg.inv(H); V = Hi @ (S.T @ S) @ Hi; G = S.shape[0]; k = X.shape[1]
    V *= G / (G - 1) * (len(y) - 1) / (len(y) - k)
    return np.sqrt(np.diag(V))
def ll_row(p, y): p = clip(p); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def br_row(p, y): return (np.asarray(p, float) - y) ** 2
def boot_diff(d, cl, B=2000, seed=13):
    df = pd.DataFrame(dict(d=d, c=cl)).groupby('c')['d'].agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values
    r = np.random.default_rng(seed); out = []
    for _ in range(B):
        i = r.integers(0, len(S), len(S)); out.append(S[i].sum() / N[i].sum())
    out.sort(); return [round(float(out[int(.025 * B)]), 5), round(float(out[int(.975 * B)]), 5)]
def score(T, preds, ref_names=('devig_raw', 'ask_raw', 'model_raw', 'devig_fit')):
    y = T.hit.values; o = {}
    for k, p in preds.items(): o[k] = dict(logloss=round(float(ll_row(p, y).mean()), 5), brier=round(float(br_row(p, y).mean()), 5), hit_minus_p=round(float((y - np.asarray(p)).mean()), 4))
    for ref in ref_names:
        if ref not in preds: continue
        for m in ('blend', 'model_fit'):
            if m not in preds: continue
            dl = ll_row(preds[m], y) - ll_row(preds[ref], y); db = br_row(preds[m], y) - br_row(preds[ref], y)
            o[f'{m}_minus_{ref}'] = dict(logloss=round(float(dl.mean()), 5), ll_ci_game=boot_diff(dl, T.gk.values), brier=round(float(db.mean()), 5), br_ci_game=boot_diff(db, T.gk.values))
    o['n'] = int(len(T)); o['n_games'] = int(T.gk.nunique())
    return o
K, _ = load()
K = K[K.model.notna()].copy(); K['model'] = K.model.astype(float)
res = dict(paper_only=True, exp='Exp 13', idea='IDEA-2026-11-29-31', research_only=True, n=int(len(K)), train='<=2026-11-20', test='2026-11-21..27',
           note='paper-trial asks are the ~11 AM PT build snapshot, not the close; universe limited to asks in [0.05,0.90] by the paper-trial inclusion rule', by_sport={})
allpred = []
for sp in ['ALL'] + sorted(K.sport.unique()):
    D = K if sp == 'ALL' else K[K.sport == sp]
    tr, te = D[D.date <= '2026-11-20'], D[D.date > '2026-11-20']
    if len(tr) < 50 or len(te) < 50: continue
    ytr = tr.hit.values.astype(float)
    def X(df, cols): return np.column_stack([logit(df[c].values) for c in cols] + [np.ones(len(df))])
    wB, llB, HB = fit(X(tr, ['p_dv', 'model']), ytr); seB = cluster_se(X(tr, ['p_dv', 'model']), ytr, wB, HB, tr.gk.values)
    wD, llD, HD = fit(X(tr, ['p_dv']), ytr); seD = cluster_se(X(tr, ['p_dv']), ytr, wD, HD, tr.gk.values)
    wM, llM, HM = fit(X(tr, ['model']), ytr)
    preds = dict(blend=sig(X(te, ['p_dv', 'model']) @ wB), devig_fit=sig(X(te, ['p_dv']) @ wD), model_fit=sig(X(te, ['model']) @ wM),
                 devig_raw=te.p_dv.values, model_raw=te.model.values, ask_raw=te.ask.values)
    r = dict(n_train=int(len(tr)), n_test=int(len(te)), games_train=int(tr.gk.nunique()), games_test=int(te.gk.nunique()),
             blend_coef=dict(a=round(float(wB[0]), 4), b=round(float(wB[1]), 4), c=round(float(wB[2]), 4),
                             se_cluster=dict(a=round(float(seB[0]), 4), b=round(float(seB[1]), 4), c=round(float(seB[2]), 4)),
                             b_ci95=[round(float(wB[1] - 1.96 * seB[1]), 4), round(float(wB[1] + 1.96 * seB[1]), 4)],
                             implied_model_weight_b_over_a_plus_b=round(float(wB[1] / (wB[0] + wB[1])), 4)),
             devig_only_coef=dict(a=round(float(wD[0]), 4), c=round(float(wD[1]), 4), se_cluster_a=round(float(seD[0]), 4)),
             model_only_coef=dict(b=round(float(wM[0]), 4), c=round(float(wM[1]), 4)),
             LR_b0=dict(stat=round(2 * (llB - llD), 3), note='naive LR assumes independent rows; use cluster SE CI for b as the primary test'),
             test_overall=score(te, preds))
    bands = {}
    for bcol, lab in (('p_dv', 'band_on_devig'), ('model', 'band_on_model')):
        for bn, lo, hi in (('.50-.70', .5, .7), ('.70-.80', .7, .8), ('.75+', .75, 1.01)):
            m = (te[bcol].values >= lo) & (te[bcol].values < hi)
            if m.sum() >= 30: bands[f'{lab}|{bn}'] = score(te[m], {k: np.asarray(v)[m] for k, v in preds.items()})
    r['test_bands'] = bands
    # per-night: blend vs raw de-vig log loss
    nights = {}
    for d in sorted(te.date.unique()):
        m = te.date.values == d; y = te.hit.values[m]
        nights[d] = dict(n=int(m.sum()), blend_ll=round(float(ll_row(preds['blend'][m], y).mean()), 5), devig_ll=round(float(ll_row(preds['devig_raw'][m], y).mean()), 5),
                         ask_ll=round(float(ll_row(preds['ask_raw'][m], y).mean()), 5))
    r['test_nights'] = nights; r['nights_blend_beats_devig'] = sum(v['blend_ll'] < v['devig_ll'] for v in nights.values()); r['n_test_nights'] = len(nights)
    res['by_sport'][sp] = r
# Same-model check (NOT scoring): IDEA-28 prereg paper_model_p vs data/predictions/nfl_2026-11-29(.json|_v4.json) quantiles
import csv, re
def _norm(n): return re.sub(r'[^a-z ]', '', n.lower().replace(' jr.', '').replace(' sr.', '').replace(' iii', '').replace(' ii', '')).strip()
_mk = {'KXNFLRECYDS': 'player_reception_yds', 'KXNFLRSHYDS': 'player_rush_yds', 'KXNFLPASSYDS': 'player_pass_yds'}
_F = {k: json.load(open(os.path.join(ROOT, f'data/predictions/nfl_2026-11-29{k}.json'))) for k in ('', '_v4')}
_VP = {k: {_norm(n): v for n, v in V['players'].items()} for k, V in _F.items()}
_rows = [r for r in csv.DictReader(open(os.path.join(ROOT, 'research/ideas/PREREG_NFL_NO_LEGS_2026-11-29_legs.csv'))) if r['paper_model_p']]
chk = dict(n_yard_legs=len(_rows), model_version={k or 'plain': V.get('model_version') for k, V in _F.items()},
           paper_trial_nfl_model_version='nfl-p0-cv-selected (candidates.json.gz model_versions; SEAL src data/predictions/nfl_<date>.json)')
for k in _VP:
    ex = 0
    for r in _rows:
        q = _VP[k][_norm(r['player'])]['markets'][_mk[r['series']]]['quantiles']; L = float(re.sub(r'[^0-9.]', '', r['line'])) - 0.5
        ex += abs(round(1 - sum(1 for v in q if v >= L) / len(q), 3) - float(r['paper_model_p'])) < 0.0015
    chk[f'exact_reproductions_{k or "plain"}'] = ex
chk['quantiles_identical_plain_vs_v4'] = sum(_VP[''][_norm(r['player'])]['markets'][_mk[r['series']]]['quantiles'] == _VP['_v4'][_norm(r['player'])]['markets'][_mk[r['series']]]['quantiles'] for r in _rows)
chk['note'] = 'paper_model_p = 1 - P(X >= line-0.5) from the 99 quantiles; NOT scored (games unsettled).'
res['idea28_same_model_check'] = chk; print(chk)
json.dump(res, open(os.path.join(SL, 'exp13_idea31_results.json'), 'w'), indent=1, default=float)
for sp, r in res['by_sport'].items():
    t = r['test_overall']
    print(sp, r['n_train'], r['n_test'], r['games_test'], 'coef', r['blend_coef'], 'dv-only', r['devig_only_coef'], 'LR', r['LR_b0']['stat'])
    for k in ('blend', 'devig_fit', 'model_fit', 'devig_raw', 'model_raw', 'ask_raw'): print('   ', k, t[k])
    for k in ('blend_minus_devig_raw', 'blend_minus_ask_raw', 'blend_minus_model_raw', 'blend_minus_devig_fit', 'model_fit_minus_devig_raw'): print('   ', k, t.get(k))
    print('    nights blend<devig', r['nights_blend_beats_devig'], '/', r['n_test_nights'])
    for b, v in r['test_bands'].items(): print('    ', b, 'n', v['n'], 'blend hmp', v['blend']['hit_minus_p'], 'dv hmp', v['devig_raw']['hit_minus_p'], 'B-dv ll', v['blend_minus_devig_raw']['logloss'], v['blend_minus_devig_raw']['ll_ci_game'], 'B-ask ll', v['blend_minus_ask_raw']['logloss'], v['blend_minus_ask_raw']['ll_ci_game'])
