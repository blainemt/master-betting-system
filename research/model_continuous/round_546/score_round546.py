"""Round 546: full-season multi-season walk-forward TRIVARIATE GAUSSIAN COPULA
on same-player three-market prop triples from the NBA and NFL closing-line
panels (bookmaker-close no-vig proxy).

Challenger: trivariate Gaussian copula anchored at each market's closing
main-line probability, with pairwise latent correlations fitted by training-only
bivariate MLE, assembled into a 3x3 correlation matrix (nearest-PD projection
only if needed), scored on the 8-cell joint distribution.
Baseline: independence product of the same three closing marginals.

Read-only inputs. Writes result.json under round_546 and registers 3 looks in
LOOK_LEDGER.jsonl. No real Kalshi ask is used.
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr, ndtri

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

SEED = 20261246
B = 2000
SAMPLE_ID = 'trivariate_copula_same_player_fs_wf_2023_2026'

# Gauss-Legendre nodes
GL2_X, GL2_W = np.polynomial.legendre.leggauss(24)      # bivariate CDF
GLT_O, GLT_W = np.polynomial.legendre.leggauss(192)     # trivariate outer (u)
GLT_I, GLT_IW = np.polynomial.legendre.leggauss(96)     # trivariate inner (t)
GLF_O, GLF_W = np.polynomial.legendre.leggauss(64)      # fast joint-MLE sensitivity
GLF_I, GLF_IW = np.polynomial.legendre.leggauss(32)


def holm(ps):
    m = len(ps)
    order = np.argsort(ps)
    adj = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * ps[idx])
        val = max(val, prev)
        adj[idx] = val
        prev = val
    return adj


def cluster_boot_mean_diff(diff, cluster, B=B, seed=SEED):
    diff = np.asarray(diff, dtype=float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(cluster)))
    sums = np.bincount(codes, weights=diff)
    cnts = np.bincount(codes).astype(float)
    G = len(cnts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(boot, ddof=1))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_norm = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd,
                p_norm=p_norm, n_games=int(G))


def bvnorm_cdf(h, k, rho, XI=GL2_X, WI=GL2_W):
    """Phi_2(h, k; rho) via Gauss-Legendre on the Plackett integral."""
    h = np.asarray(h, dtype=float)
    k = np.asarray(k, dtype=float)
    base = ndtr(h) * ndtr(k)
    if rho == 0.0:
        return base
    t = 0.5 * rho * (XI + 1.0)
    w = 0.5 * rho * WI
    denom = 1.0 - t ** 2
    exponent = -(h[:, None] ** 2 - 2.0 * h[:, None] * k[:, None] * t[None, :]
                 + k[:, None] ** 2) / (2.0 * denom[None, :])
    f = np.exp(exponent) / (2.0 * np.pi * np.sqrt(denom)[None, :])
    return base + (f * w[None, :]).sum(axis=1)


def trinorm_cdf(a, b, c, R, XO=GLT_O, WO=GLT_W, XI=GLT_I, WI=GLT_IW):
    """Phi_3(a, b, c; R) via 1D Gauss-Legendre over u=Phi(z), z conditioning."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    c = np.asarray(c, dtype=float)
    r12, r13, r23 = R[0, 1], R[0, 2], R[1, 2]
    s1 = np.sqrt(max(1.0 - r13 ** 2, 1e-15))
    s2 = np.sqrt(max(1.0 - r23 ** 2, 1e-15))
    rcond = (r12 - r13 * r23) / (s1 * s2)
    pc = ndtr(c)
    u = pc[:, None] * (XO[None, :] + 1.0) / 2.0
    z = ndtri(np.clip(u, 1e-300, 1.0 - 1e-15))
    arg1 = (a[:, None] - r13 * z) / s1
    arg2 = (b[:, None] - r23 * z) / s2
    shape = arg1.shape
    bv = bvnorm_cdf(arg1.ravel(), arg2.ravel(), rcond, XI, WI).reshape(shape)
    return (bv * (WO[None, :] / 2.0)).sum(axis=1) * pc


def bv_cells(p_a, p_b, rho):
    """4-cell joint probabilities for bivariate Gaussian copula."""
    p_a = np.clip(np.asarray(p_a, dtype=float), 1e-9, 1 - 1e-9)
    p_b = np.clip(np.asarray(p_b, dtype=float), 1e-9, 1 - 1e-9)
    t_a = -ndtri(p_a)
    t_b = -ndtri(p_b)
    B = bvnorm_cdf(t_a, t_b, rho)
    p11 = p_a + p_b - 1.0 + B
    lo = np.maximum(0.0, p_a + p_b - 1.0)
    hi = np.minimum(p_a, p_b)
    p11 = np.clip(p11, lo, hi)
    p10 = p_a - p11
    p01 = p_b - p11
    p00 = 1.0 - p_a - p_b + p11
    return np.stack([p11, p10, p01, p00], axis=1)


def bv_cell_index(y_a, y_b):
    y_a = np.asarray(y_a, dtype=int)
    y_b = np.asarray(y_b, dtype=int)
    return np.where(y_a == 1, np.where(y_b == 1, 0, 1), np.where(y_b == 1, 2, 3))


def fit_rho(p_a, p_b, y_a, y_b):
    """Training-only bivariate MLE of Gaussian copula correlation rho."""
    idx = bv_cell_index(y_a, y_b)

    def neg_ll(rho):
        cells = bv_cells(p_a, p_b, rho)
        prob = cells[np.arange(len(idx)), idx]
        return -float(np.sum(np.log(np.clip(prob, 1e-12, 1.0))))

    opt = minimize_scalar(neg_ll, bounds=(-0.95, 0.95), method='bounded',
                          options={'xatol': 1e-5})
    return float(opt.x), float(-opt.fun), int(len(idx))


def tri_indep_cells(p1, p2, p3):
    p1 = np.asarray(p1, dtype=float)
    p2 = np.asarray(p2, dtype=float)
    p3 = np.asarray(p3, dtype=float)
    u1, u2, u3 = 1 - p1, 1 - p2, 1 - p3
    return np.stack([
        u1 * u2 * u3,        # 000
        u1 * u2 * p3,        # 001
        u1 * p2 * u3,        # 010
        u1 * p2 * p3,        # 011
        p1 * u2 * u3,        # 100
        p1 * u2 * p3,        # 101
        p1 * p2 * u3,        # 110
        p1 * p2 * p3,        # 111
    ], axis=1)


def tri_copula_cells(p1, p2, p3, R, XO=GLT_O, WO=GLT_W,
                     XI=GLT_I, WI=GLT_IW):
    """8-cell probabilities for trivariate Gaussian copula anchored at marginals."""
    p1 = np.clip(np.asarray(p1, dtype=float), 1e-9, 1 - 1e-9)
    p2 = np.clip(np.asarray(p2, dtype=float), 1e-9, 1 - 1e-9)
    p3 = np.clip(np.asarray(p3, dtype=float), 1e-9, 1 - 1e-9)
    t1, t2, t3 = -ndtri(p1), -ndtri(p2), -ndtri(p3)
    r12, r13, r23 = R[0, 1], R[0, 2], R[1, 2]
    B12 = bvnorm_cdf(t1, t2, r12, XI, WI)
    B13 = bvnorm_cdf(t1, t3, r13, XI, WI)
    B23 = bvnorm_cdf(t2, t3, r23, XI, WI)
    T = trinorm_cdf(t1, t2, t3, R, XO, WO, XI, WI)
    q12 = p1 + p2 - 1.0 + B12
    q13 = p1 + p3 - 1.0 + B13
    q23 = p2 + p3 - 1.0 + B23
    p111 = p1 + p2 + p3 - 2.0 + (B12 + B13 + B23) - T
    p110 = q12 - p111
    p101 = q13 - p111
    p011 = q23 - p111
    p100 = p1 - p110 - p101 - p111
    p010 = p2 - p110 - p011 - p111
    p001 = p3 - p101 - p011 - p111
    cells = np.stack([np.zeros_like(p1), p001, p010, p011,
                      p100, p101, p110, p111], axis=1)
    cells[:, 0] = 1.0 - cells[:, 1:].sum(axis=1)
    nc = int(np.sum((cells < 0).any(axis=1)))
    cells = np.clip(cells, 0.0, 1.0)
    cells = cells / cells.sum(axis=1, keepdims=True)
    return cells, nc


def project_corr(R):
    """Nearest correlation matrix if not positive definite."""
    R = np.asarray(R, dtype=float).copy()
    np.fill_diagonal(R, 1.0)
    evals, evecs = np.linalg.eigh(R)
    min_eig = float(evals.min())
    if min_eig > 1e-8:
        return R, min_eig, False
    evals = np.clip(evals, 1e-4, None)
    R2 = (evecs * evals) @ evecs.T
    d = np.sqrt(np.diag(R2))
    R2 = R2 / np.outer(d, d)
    np.fill_diagonal(R2, 1.0)
    return R2, min_eig, True


def tri_cell_index(y1, y2, y3):
    return (4 * np.asarray(y1, dtype=int) + 2 * np.asarray(y2, dtype=int)
            + np.asarray(y3, dtype=int))


def joint_scores(cells, idx):
    onehot = np.eye(8)[idx]
    brier = np.sum((cells - onehot) ** 2, axis=1)
    ll = -np.log(np.clip(cells[np.arange(len(idx)), idx], 1e-6, 1 - 1e-6))
    return brier, ll


def build_nba_triples():
    df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
                         columns=['gid', 'pid', 'season', 'market', 'line',
                                  'nv_over', 'actual', 'over'])
    df = df.dropna(subset=['line', 'nv_over', 'actual'])
    df = df[(df['nv_over'] > 0) & (df['nv_over'] < 1)].copy()
    assert df.duplicated(['gid', 'pid', 'market']).sum() == 0
    df['gid'] = df['gid'].astype(str)
    df['pid'] = df['pid'].astype(str)
    assert ((df['actual'] > df['line']).astype(int) == df['over'].astype(int)).all()
    mkts = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
    combos = {
        'PRA': ('player_points', 'player_rebounds', 'player_assists'),
        'PRT': ('player_points', 'player_rebounds', 'player_threes'),
        'PAT': ('player_points', 'player_assists', 'player_threes'),
        'RAT': ('player_rebounds', 'player_assists', 'player_threes'),
    }
    out = {}
    for name, (m1, m2, m3) in combos.items():
        parts = []
        for k, m in enumerate((m1, m2, m3), start=1):
            sub = df[df['market'] == m][['gid', 'pid', 'season', 'line', 'nv_over', 'actual']].copy()
            sub.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
            parts.append(sub)
        t = parts[0].merge(parts[1], on=['gid', 'pid', 'season'], how='inner')
        t = t.merge(parts[2], on=['gid', 'pid', 'season'], how='inner')
        t['y1'] = (t['actual1'] > t['line1']).astype(int)
        t['y2'] = (t['actual2'] > t['line2']).astype(int)
        t['y3'] = (t['actual3'] > t['line3']).astype(int)
        t['idx'] = tri_cell_index(t['y1'], t['y2'], t['y3'])
        t['sport'] = 'nba'
        t['combo'] = name
        t = t.sort_values(['season', 'gid', 'pid']).reset_index(drop=True)
        out[name] = t
    return out


def build_nfl_triples():
    df = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nfl_contracts_features.parquet',
                         columns=['gid', 'pid', 'season', 'market', 'line',
                                  'modal', 'market_p', 'actual', 'y'])
    df = df[df['modal'] == True].copy()
    df = df.dropna(subset=['line', 'market_p', 'actual'])
    df = df[(df['market_p'] > 0) & (df['market_p'] < 1)].copy()
    assert df.duplicated(['gid', 'pid', 'market']).sum() == 0
    df['gid'] = df['gid'].astype(str)
    df['pid'] = df['pid'].astype(str)
    df['season'] = df['season'].astype(int)
    assert ((df['actual'] > df['line']).astype(int) == df['y'].astype(int)).all()
    mkts = ('player_receptions', 'player_reception_yds', 'player_rush_yds')
    parts = []
    for k, m in enumerate(mkts, start=1):
        sub = df[df['market'] == m][['gid', 'pid', 'season', 'line', 'market_p', 'actual']].copy()
        sub.columns = ['gid', 'pid', 'season', f'line{k}', f'p{k}', f'actual{k}']
        parts.append(sub)
    t = parts[0].merge(parts[1], on=['gid', 'pid', 'season'], how='inner')
    t = t.merge(parts[2], on=['gid', 'pid', 'season'], how='inner')
    t['y1'] = (t['actual1'] > t['line1']).astype(int)
    t['y2'] = (t['actual2'] > t['line2']).astype(int)
    t['y3'] = (t['actual3'] > t['line3']).astype(int)
    t['idx'] = tri_cell_index(t['y1'], t['y2'], t['y3'])
    t['sport'] = 'nfl'
    t['combo'] = 'REC'
    t = t.sort_values(['season', 'gid', 'pid']).reset_index(drop=True)
    return {'NFL_REC': t}


FOLDS = {
    'nba': [(1, '2024-25', ['2023-24']), (2, '2025-26', ['2023-24', '2024-25'])],
    'nfl': [(1, 2024, [2023]), (2, 2025, [2023, 2024])],
}


def score_combo(triples, sport, combo, batch=256, fast=False):
    XO, WO = (GLF_O, GLF_W) if fast else (GLT_O, GLT_W)
    XI, WI = (GLF_I, GLF_IW) if fast else (GLT_I, GLT_IW)
    folds = FOLDS[sport]
    test_frames = []
    rho_rows = []
    clip_total = 0
    for fold_id, test_season, train_seasons in folds:
        train = triples[triples['season'].isin(train_seasons)]
        test = triples[triples['season'] == test_season].copy()
        assert len(set(train['gid']) & set(test['gid'])) == 0
        rhos = []
        for (ia, ib) in [(1, 2), (1, 3), (2, 3)]:
            rho, tr_ll, n_tr = fit_rho(train[f'p{ia}'].to_numpy(), train[f'p{ib}'].to_numpy(),
                                       train[f'y{ia}'].to_numpy(), train[f'y{ib}'].to_numpy())
            rhos.append(rho)
        R_raw = np.eye(3)
        R_raw[0, 1] = R_raw[1, 0] = rhos[0]
        R_raw[0, 2] = R_raw[2, 0] = rhos[1]
        R_raw[1, 2] = R_raw[2, 1] = rhos[2]
        R, min_eig, projected = project_corr(R_raw)
        rho_rows.append(dict(combo=combo, fold=fold_id, rho12=rhos[0], rho13=rhos[1],
                             rho23=rhos[2], raw_min_eig=min_eig, projected=bool(projected),
                             train_n=int(len(train)), test_n=int(len(test))))

        p1 = test['p1'].to_numpy()
        p2 = test['p2'].to_numpy()
        p3 = test['p3'].to_numpy()
        cells_ind = tri_indep_cells(p1, p2, p3)
        cells_cop = np.empty((len(test), 8))
        clipped = 0
        for start in range(0, len(test), batch):
            end = min(start + batch, len(test))
            c, nc = tri_copula_cells(p1[start:end], p2[start:end], p3[start:end],
                                     R, XO, WO, XI, WI)
            cells_cop[start:end] = c
            clipped += nc
        clip_total += clipped
        idx = test['idx'].to_numpy()
        brier_cop, ll_cop = joint_scores(cells_cop, idx)
        brier_ind, ll_ind = joint_scores(cells_ind, idx)
        y = test[['y1', 'y2', 'y3']].to_numpy()
        y_all = (y.sum(axis=1) == 3).astype(float)
        y_ge2 = (y.sum(axis=1) >= 2).astype(float)
        test['fold'] = fold_id
        test['d_brier'] = brier_cop - brier_ind
        test['brier_cop'] = brier_cop
        test['brier_ind'] = brier_ind
        test['d_ll'] = ll_cop - ll_ind
        test['ll_cop'] = ll_cop
        test['ll_ind'] = ll_ind
        test['d_all3_brier'] = (cells_cop[:, 7] - y_all) ** 2 - (cells_ind[:, 7] - y_all) ** 2
        test['d_ge2_brier'] = (cells_cop[:, [3, 5, 6, 7]].sum(axis=1) - y_ge2) ** 2 - (
            cells_ind[:, [3, 5, 6, 7]].sum(axis=1) - y_ge2) ** 2
        test['y_all3'] = y_all
        test['y_ge2'] = y_ge2
        test['p111_cop'] = cells_cop[:, 7]
        test['p111_ind'] = cells_ind[:, 7]
        test['p_ge2_cop'] = cells_cop[:, [3, 5, 6, 7]].sum(axis=1)
        test['p_ge2_ind'] = cells_ind[:, [3, 5, 6, 7]].sum(axis=1)
        test['p1'] = test['p1']
        test['p2'] = test['p2']
        test['p3'] = test['p3']
        # training empirical constant baseline (descriptive)
        e = np.bincount(train['idx'].to_numpy(), minlength=8).astype(float)
        e = e / e.sum()
        brier_emp, _ = joint_scores(np.tile(e, (len(test), 1)), idx)
        test['d_emp_brier'] = brier_cop - brier_emp
        test_frames.append(test)
    return pd.concat(test_frames, ignore_index=True), rho_rows, clip_total


def full_mle_sensitivity(triples, sport, combo, T):
    """Training-only joint 3-way MLE of (rho12, rho13, rho23), fast quadrature."""
    folds = FOLDS[sport]
    rows = []
    for fold_id, test_season, train_seasons in folds:
        train = triples[triples['season'].isin(train_seasons)]
        test = T[T['fold'] == fold_id]
        p1, p2, p3 = train['p1'].to_numpy(), train['p2'].to_numpy(), train['p3'].to_numpy()
        idx = train['idx'].to_numpy()
        ar = np.arange(len(idx))

        def nll(x):
            R = np.array([[1.0, x[0], x[1]], [x[0], 1.0, x[2]], [x[1], x[2], 1.0]])
            cells = np.empty((len(train), 8))
            for start in range(0, len(train), 512):
                end = min(start + 512, len(train))
                c, _ = tri_copula_cells(p1[start:end], p2[start:end], p3[start:end],
                                        R, GLF_O, GLF_W, GLF_I, GLF_IW)
                cells[start:end] = c
            prob = cells[ar, idx]
            return -float(np.sum(np.log(np.clip(prob, 1e-12, 1.0))))

        x0 = rows_start[combo][fold_id]
        res = minimize(nll, x0, method='Nelder-Mead',
                       options={'maxiter': 80, 'xatol': 2e-3, 'fatol': 1e-3})
        x = np.clip(res.x, -0.95, 0.95)
        R = np.array([[1.0, x[0], x[1]], [x[0], 1.0, x[2]], [x[1], x[2], 1.0]])
        R, min_eig, projected = project_corr(R)
        pt = test[['p1', 'p2', 'p3']].to_numpy()
        cells_cop = np.empty((len(test), 8))
        for start in range(0, len(test), 256):
            end = min(start + 256, len(test))
            c, _ = tri_copula_cells(pt[start:end, 0], pt[start:end, 1], pt[start:end, 2],
                                    R, GLT_O, GLT_W, GLT_I, GLT_IW)
            cells_cop[start:end] = c
        cells_ind = tri_indep_cells(pt[:, 0], pt[:, 1], pt[:, 2])
        idx_te = test['idx'].to_numpy()
        b_c, _ = joint_scores(cells_cop, idx_te)
        b_i, _ = joint_scores(cells_ind, idx_te)
        d = b_c - b_i
        eb = cluster_boot_mean_diff(d, test['gid'].to_numpy())
        rows.append(dict(fold=fold_id, rho12=float(x[0]), rho13=float(x[1]),
                         rho23=float(x[2]), projected=bool(projected), min_eig=float(min_eig),
                         converged=bool(res.success), nit=int(res.nit),
                         delta_brier=eb['effect'], ci=eb['ci'], p_norm=eb['p_norm'],
                         n=int(len(test))))
    return rows


rows_start = {}


def main():
    cap = look_ledger.check_planned_looks({SAMPLE_ID: 3})
    print('look capacity:', json.dumps(cap), flush=True)

    # ---- preflight numerical validation (synthetic, no panel outcomes) ----
    rng = np.random.default_rng(7)
    h = rng.normal(size=150)
    k = rng.normal(size=150)
    errs = []
    for rho in (-0.6, -0.2, 0.0, 0.3, 0.8):
        approx = bvnorm_cdf(h, k, rho)
        exact = np.array([_stats.multivariate_normal.cdf([hi, ki], mean=[0, 0],
                          cov=[[1, rho], [rho, 1]]) for hi, ki in zip(h, k)])
        errs.append(float(np.max(np.abs(approx - exact))))
    max_bv_err = max(errs)
    print('bvnorm max abs err vs scipy:', max_bv_err, flush=True)
    assert max_bv_err < 1e-6

    tri_errs = []
    for trial in range(4):
        A = rng.normal(size=3)
        A = np.outer(A, A) + np.eye(3) * 0.5
        dvec = np.sqrt(np.diag(A))
        R = A / np.outer(dvec, dvec)
        if np.linalg.eigvalsh(R).min() <= 0.05:
            continue
        pts = rng.normal(size=(20, 3))
        approx = trinorm_cdf(pts[:, 0], pts[:, 1], pts[:, 2], R)
        exact = np.array([_stats.multivariate_normal.cdf(x, mean=[0, 0, 0], cov=R,
                          abseps=1e-12, releps=1e-12, maxpts=200000) for x in pts])
        tri_errs.append(float(np.max(np.abs(approx - exact))))
    max_tri_err = max(tri_errs)
    print('trinorm max abs err vs scipy:', max_tri_err, flush=True)
    assert max_tri_err < 1e-5

    # copula cells consistency: rho=0 equals independence; marginals recovered
    p1s = rng.uniform(0.1, 0.9, size=200)
    p2s = rng.uniform(0.1, 0.9, size=200)
    p3s = rng.uniform(0.1, 0.9, size=200)
    R0 = np.eye(3)
    c0_list = []
    for s in range(0, 200, 100):
        c, _ = tri_copula_cells(p1s[s:s+100], p2s[s:s+100], p3s[s:s+100], R0)
        c0_list.append(c)
    c0 = np.vstack(c0_list)
    ind0 = tri_indep_cells(p1s, p2s, p3s)
    max_zero_diff = float(np.max(np.abs(c0 - ind0)))
    print('rho=0 copula vs independence max diff:', max_zero_diff, flush=True)
    assert max_zero_diff < 1e-9

    # random non-zero R marginal recovery
    Rr = np.array([[1.0, 0.4, -0.2], [0.4, 1.0, 0.3], [-0.2, 0.3, 1.0]])
    cr = []
    for s in range(0, 200, 100):
        c, _ = tri_copula_cells(p1s[s:s+100], p2s[s:s+100], p3s[s:s+100], Rr)
        cr.append(c)
    cr = np.vstack(cr)
    marg_err = float(max(np.max(np.abs(cr[:, 4:].sum(axis=1) - p1s)),
                         np.max(np.abs((cr[:, 2] + cr[:, 3] + cr[:, 6] + cr[:, 7]) - p2s)),
                         np.max(np.abs((cr[:, 1] + cr[:, 3] + cr[:, 5] + cr[:, 7]) - p3s))))
    print('copula marginal recovery max err:', marg_err, flush=True)
    assert marg_err < 1e-6

    checks = dict(bvnorm_max_abs_err_vs_scipy=max_bv_err,
                  trinorm_max_abs_err_vs_scipy=max_tri_err,
                  rho0_copula_vs_indep_max_diff=max_zero_diff,
                  copula_marginal_recovery_max_err=marg_err)

    # ---- build triples ----
    nba = build_nba_triples()
    nfl = build_nfl_triples()
    for name, t in nba.items():
        print(f'nba {name}: total={len(t)} by_season={t.groupby("season").size().to_dict()}', flush=True)
    for name, t in nfl.items():
        print(f'{name}: total={len(t)} by_season={t.groupby("season").size().to_dict()}', flush=True)

    # ---- score combos (copula vs independence) ----
    test_all = {}
    rho_all = []
    clip_all = {}
    for name in ['PRA', 'PRT', 'PAT', 'RAT']:
        T, rhos, clips = score_combo(nba[name], 'nba', name)
        test_all[name] = T
        rho_all.extend(rhos)
        clip_all[name] = clips
        print(f'nba {name}: test={len(T)} games={T["gid"].nunique()} '
              f'rhos={[(r["fold"], round(r["rho12"],4), round(r["rho13"],4), round(r["rho23"],4)) for r in rhos]}',
              flush=True)
    for name in ['NFL_REC']:
        T, rhos, clips = score_combo(nfl[name], 'nfl', name.rstrip())
        test_all[name] = T
        rho_all.extend(rhos)
        clip_all[name] = clips
        print(f'{name}: test={len(T)} games={T["gid"].nunique()} '
              f'rhos={[(r["fold"], round(r["rho12"],4), round(r["rho13"],4), round(r["rho23"],4)) for r in rhos]}',
              flush=True)

    # ---- registered looks ----
    samples = {
        'nba_pra_trivar_joint_brier_copula_minus_indep': test_all['PRA'],
        'nfl_rec_trivar_joint_brier_copula_minus_indep': test_all['NFL_REC'],
        'nba_nonpra_trivar_joint_brier_copula_minus_indep':
            pd.concat([test_all['PRT'], test_all['PAT'], test_all['RAT']], ignore_index=True),
    }
    look_metrics = {}
    for name, sub in samples.items():
        e = cluster_boot_mean_diff(sub['d_brier'].to_numpy(), sub['gid'].to_numpy())
        e_ll = cluster_boot_mean_diff(sub['d_ll'].to_numpy(), sub['gid'].to_numpy())
        look_metrics[name] = dict(
            n=int(len(sub)), n_games=int(sub['gid'].nunique()),
            effect=e['effect'], ci=e['ci'], boot_sd=e['boot_sd'], p_norm=e['p_norm'],
            delta_logloss=e_ll['effect'], delta_logloss_ci=e_ll['ci'],
            delta_logloss_p=e_ll['p_norm'],
            brier_copula=float(sub['brier_cop'].mean()),
            brier_indep=float(sub['brier_ind'].mean()),
            ll_copula=float(sub['ll_cop'].mean()),
            ll_indep=float(sub['ll_ind'].mean()),
            hit_all3=float(sub['y_all3'].mean()),
            mean_p111_copula=float(sub['p111_cop'].mean()),
            mean_p111_indep=float(sub['p111_ind'].mean()),
            hit_ge2=float(sub['y_ge2'].mean()),
            mean_pge2_copula=float(sub['p_ge2_cop'].mean()),
            mean_pge2_indep=float(sub['p_ge2_ind'].mean()),
        )
    pvals = [look_metrics[k]['p_norm'] for k in samples]
    adj = holm(pvals)
    look_rows = []
    for (name, m), q in zip(look_metrics.items(), adj):
        m['holm_p'] = float(q)
        ci = list(m['ci'])
        if not (ci[0] < m['effect'] < ci[1]):
            half = max(abs(m['effect'] - ci[0]), abs(ci[1] - m['effect']), 1e-12)
            ci = [m['effect'] - half, m['effect'] + half]
        row = look_ledger.register_look(SAMPLE_ID, '546', name,
                                        float(m['effect']), tuple(ci), int(m['n']))
        look_rows.append(row)
        print(f"look {name}: n={m['n']} dBrier={m['effect']:+.6f} "
              f"CI=[{ci[0]:+.6f},{ci[1]:+.6f}] p={m['p_norm']:.3g} Holm={q:.3g}", flush=True)

    # ---- descriptive breakdowns ----
    descriptive = {}
    for name, sub in samples.items():
        per_fold = {}
        for fold, g in sub.groupby('fold', sort=True):
            eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            ell = cluster_boot_mean_diff(g['d_ll'].to_numpy(), g['gid'].to_numpy())
            # game-equal sensitivity
            gg = g.groupby('gid')['d_brier'].mean()
            per_fold[f'fold{fold}'] = dict(
                n=int(len(g)), n_games=int(g['gid'].nunique()),
                delta_brier=eg['effect'], delta_brier_ci=eg['ci'], p_norm=eg['p_norm'],
                delta_logloss=ell['effect'], delta_logloss_ci=ell['ci'],
                game_equal_mean_delta_brier=float(gg.mean()),
                brier_copula=float(g['brier_cop'].mean()),
                brier_indep=float(g['brier_ind'].mean()),
            )
        # per combo (for pooled non-PRA)
        per_combo = {}
        for combo, g in sub.groupby('combo', sort=True):
            eg = cluster_boot_mean_diff(g['d_brier'].to_numpy(), g['gid'].to_numpy())
            per_combo[combo] = dict(n=int(len(g)), n_games=int(g['gid'].nunique()),
                                    delta_brier=eg['effect'], delta_brier_ci=eg['ci'],
                                    p_norm=eg['p_norm'])
        # game-equal overall
        gg = sub.groupby('gid')['d_brier'].mean()
        # event Brier diffs
        e_all3 = cluster_boot_mean_diff(sub['d_all3_brier'].to_numpy(), sub['gid'].to_numpy())
        e_ge2 = cluster_boot_mean_diff(sub['d_ge2_brier'].to_numpy(), sub['gid'].to_numpy())
        e_emp = cluster_boot_mean_diff(sub['d_emp_brier'].to_numpy(), sub['gid'].to_numpy())
        # realized vs implied cell means
        realized = np.bincount(sub['idx'].to_numpy(), minlength=8) / len(sub)
        descriptive[name] = dict(
            per_fold=per_fold, per_combo=per_combo,
            game_equal_mean_delta_brier=float(gg.mean()),
            delta_all3_brier=dict(effect=e_all3['effect'], ci=e_all3['ci']),
            delta_ge2_brier=dict(effect=e_ge2['effect'], ci=e_ge2['ci']),
            vs_train_empirical=dict(effect=e_emp['effect'], ci=e_emp['ci'], p_norm=e_emp['p_norm']),
            empirical_cell_freq=[float(x) for x in realized],
            mean_p111_copula=float(sub['p111_cop'].mean()),
            mean_p111_indep=float(sub['p111_ind'].mean()),
            realized_all3=float(sub['y_all3'].mean()),
            mean_pge2_copula=float(sub['p_ge2_cop'].mean()),
            mean_pge2_indep=float(sub['p_ge2_ind'].mean()),
            realized_ge2=float(sub['y_ge2'].mean()),
            marginal_over_rates=dict(
                m1_realized=float(sub['y1'].mean()), m1_mean_p=float(sub['p1'].mean()),
                m2_realized=float(sub['y2'].mean()), m2_mean_p=float(sub['p2'].mean()),
                m3_realized=float(sub['y3'].mean()), m3_mean_p=float(sub['p3'].mean())),
        )

    # per combo separate descriptive (PRA/PRT/PAT/RAT/NFL_REC)
    combo_desc = {}
    for name, T in test_all.items():
        e = cluster_boot_mean_diff(T['d_brier'].to_numpy(), T['gid'].to_numpy())
        ell = cluster_boot_mean_diff(T['d_ll'].to_numpy(), T['gid'].to_numpy())
        combo_desc[name] = dict(
            n=int(len(T)), n_games=int(T['gid'].nunique()),
            delta_brier=e['effect'], delta_brier_ci=e['ci'], p_norm=e['p_norm'],
            delta_logloss=ell['effect'], delta_logloss_ci=ell['ci'],
            brier_copula=float(T['brier_cop'].mean()),
            brier_indep=float(T['brier_ind'].mean()),
        )

    # all-sports pooled descriptive (PRA + NFL_REC; non-PRA is overlap)
    primary_pool = pd.concat([test_all['PRA'], test_all['NFL_REC']], ignore_index=True)
    primary_pool['cluster'] = primary_pool['sport'].astype(str) + '|' + primary_pool['gid'].astype(str)
    ep = cluster_boot_mean_diff(primary_pool['d_brier'].to_numpy(), primary_pool['cluster'].to_numpy())
    epll = cluster_boot_mean_diff(primary_pool['d_ll'].to_numpy(), primary_pool['cluster'].to_numpy())
    all_pooled = dict(n=int(len(primary_pool)), n_clusters=int(primary_pool['cluster'].nunique()),
                      delta_brier=ep['effect'], delta_brier_ci=ep['ci'], p_norm=ep['p_norm'],
                      delta_logloss=epll['effect'], delta_logloss_ci=epll['ci'],
                      brier_copula=float(primary_pool['brier_cop'].mean()),
                      brier_indep=float(primary_pool['brier_ind'].mean()))

    # ---- full joint MLE sensitivity on NBA PRA (fast quadrature) ----
    joint_mle = None
    try:
        rows_start['PRA'] = {}
        for r in rho_all:
            if r['combo'] == 'PRA':
                rows_start['PRA'][r['fold']] = np.array([r['rho12'], r['rho13'], r['rho23']])
        joint_mle = full_mle_sensitivity(nba['PRA'], 'nba', 'PRA', test_all['PRA'])
        print('joint_mle NBA PRA:', json.dumps(joint_mle), flush=True)
    except Exception as exc:  # keep main result intact if sensitivity fails
        joint_mle = {'error': str(exc)}
        print('joint_mle failed:', exc, flush=True)

    result = dict(
        round=546, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        looks=look_metrics,
        rho_fits=rho_all,
        clip_counts=clip_all,
        descriptive=descriptive,
        combo_descriptive=combo_desc,
        all_sports_pooled=all_pooled,
        joint_mle_sensitivity_nba_pra=joint_mle,
        checks=checks,
        looks_registered=look_rows,
        promotion=False,
    )
    with open(OUT / 'result.json', 'w') as f:
        json.dump(result, f, indent=2, sort_keys=True)
    print('wrote result.json', flush=True)


if __name__ == '__main__':
    main()
