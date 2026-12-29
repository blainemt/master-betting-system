"""MR-55 D1: re-run the served NBA prop pipeline out of sample (monthly expanding folds), save V0 pmf, mean, y, plus P-A variant parameters fit on each fold's training rows in sample.
Writes only to /tmp/mr55 (not committed)."""
import os, sys, json, pickle, time
os.environ['OPENBLAS_NUM_THREADS'] = '4'
ROOT = '/workspace/master-betting'
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT+'/models/v2/market'); sys.path.insert(0, ROOT+'/models/v2/nba')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import modeling
modeling.FIXED['pra'] = [19.5, 29.5, 39.5, 49.5]
from p0 import Core, ResidualCore
from v3_common import score, summary
from v3_runner import market_frame, folds
import varlib as V
art = ROOT+'/models/v2/nba/artifacts/p0'
df = pd.read_pickle(art+'/features.pkl.gz')
MK = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
res = json.load(open(ROOT+'/models/v2/nba/results.json'))
only = sys.argv[1:] or list(MK)
def pmf_from_dist(dist, mu, K):
    mu = np.asarray(mu, float)
    if hasattr(dist, 'res'):   # EmpiricalCount
        # dist.sf(line) = P(Y > floor(line)) = P(Y >= floor(line)+1); P(Y>=j) = sf(line=j-1); j=0 -> line -1 -> 1
        ge = np.column_stack([dist.sf(np.full(len(mu), j-1.0), mu) for j in range(0, K+2)])  # ge[:, j] = P(Y >= j)
        return np.clip(ge[:, :-1] - ge[:, 1:], 0, None)
    return V.nb_pmf_matrix(mu, dist.alpha, K) if dist.alpha else V.nb_pmf_matrix(mu, 0., K)
for mk in only:
    stat = MK[mk]; chosen = res['markets'][mk]['chosen']; saved = pickle.load(open(f'{art}/{mk}.pkl', 'rb'))
    z = market_frame(df, 'nba', mk, stat); K = V.KMAX[stat]
    out = {k: [] for k in ('gid', 'date', 'season', 'y', 'mu', 'mm10', 'ms10', 'fold')}; pmfs = []; foldpar = {}; scored = {}
    for hold in (False, True):
        sc = []
        for name, tr, va in folds(z, 'nba', hold):
            t0 = time.time()
            cls = ResidualCore if chosen.endswith('_empirical') else Core
            m = cls(chosen, saved.cols, saved.chain, True).fit(tr)
            mu_va = m.mean(va); mu_tr = m.mean(tr)
            sc.append(score(va, mu_va, m.dist))
            pm = pmf_from_dist(m.dist, mu_va, K)
            pm_tr_y = None
            # V0 pmf at y (and at 0,1) on training rows, in sample, for P-A variant fits
            ytr = tr['y'].to_numpy(float)
            if hasattr(m.dist, 'res'):
                p0y = np.maximum(m.dist.sf(ytr-1, mu_tr) - m.dist.sf(ytr, mu_tr), 1e-12)
                p00 = np.maximum(1 - m.dist.sf(np.zeros(len(tr)), mu_tr), 1e-12); p01 = np.maximum(m.dist.sf(np.zeros(len(tr)), mu_tr) - m.dist.sf(np.ones(len(tr)), mu_tr), 1e-12)
            else:
                from scipy.stats import nbinom, poisson
                p0y = np.exp(-m.dist.logscore(ytr, mu_tr)); p00 = np.exp(-m.dist.logscore(np.zeros(len(tr)), mu_tr)); p01 = np.exp(-m.dist.logscore(np.ones(len(tr)), mu_tr))
            P = V.fit_all(stat, ytr, mu_tr, p0y, p00, p01, tr['min_mean10'].to_numpy(float), tr['min_std10'].to_numpy(float))
            foldpar[name] = dict(P=P, train_n=int(len(tr)), v0_alpha=getattr(m.dist, 'alpha', None))
            n = len(va)
            out['gid'] += va['gid'].astype(str).tolist(); out['date'] += va['date'].tolist(); out['season'] += va['season'].tolist()
            out['y'] += va['y'].tolist(); out['mu'] += list(map(float, mu_va)); out['mm10'] += va['min_mean10'].tolist(); out['ms10'] += va['min_std10'].tolist(); out['fold'] += [name]*n
            pmfs.append(pm.astype(np.float32))
            print(mk, name, 'hold' if hold else 'cv', len(tr), n, round(time.time()-t0, 1), 's', flush=True)
        comb = {k: np.concatenate([a[k] for a in sc]) for k in sc[0]}
        scored['holdout' if hold else 'cv'] = summary(comb)[0]
    np.savez_compressed(f'/tmp/mr55/d1_{stat}.npz', pmf=np.concatenate(pmfs), **{k: np.array(v) for k, v in out.items()})
    json.dump(dict(foldpar=foldpar, repro=scored, repo_summary={'cv': {k: res['markets'][mk]['families'][chosen]['cv'].get(k) for k in ('logloss', 'brier', 'count_logscore', 'n')}, 'holdout': {k: res['markets'][mk]['families'][chosen]['holdout'].get(k) for k in ('logloss', 'brier', 'count_logscore', 'n')} if res['markets'][mk]['families'][chosen].get('holdout') else None}), open(f'/tmp/mr55/d1_{stat}_meta.json', 'w'), default=float)
